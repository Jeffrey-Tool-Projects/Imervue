"""The stage of the introduction film: the real window, a pointer, a camera and captions.

Used by ``make_intro.py``. The window is Imervue's own main window. It is never shown on the
desktop; every frame is a grab of it, with the pointer, the caption and the pressed keys drawn
on top. Mouse and key events go to the widgets as if a person had sent them.
"""
from __future__ import annotations

import math
import subprocess
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QHoverEvent, QImage, QKeyEvent, QMouseEvent, QPainter,
    QPainterPath, QPen, QPolygonF,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

WIDTH, HEIGHT, BAND = 1920, 1080, 120
"""The film, and the caption's strip at its foot."""
WINDOW = (1280, 640)
"""The window's own size; it fills the film above the strip."""
SCALE = WIDTH / WINDOW[0]
INK, PAPER, SOFT, ACCENT = "#10141b", "#f6f8fa", "#aab6c2", "#4cb4e7"
_POINTER = ((0, 0), (0, 19), (4.6, 15), (7.6, 22), (10.6, 20.7), (7.7, 14), (14, 14))
Point = tuple[float, float]


def ease(share: float) -> float:
    """0 to 1 with a soft start and end."""
    share = min(1.0, max(0.0, share))
    return share * share * (3.0 - 2.0 * share)


class HiddenWindows(QObject):
    """Keeps every window of the program off the desktop."""

    def eventFilter(self, target, event):  # noqa: N802 - Qt API
        """Mark a window as hidden before Qt shows it."""
        if (event.type() == QEvent.Type.Polish and isinstance(target, QWidget)
                and target.isWindow()):
            target.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            target.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        return False


@dataclass
class Camera:
    """What part of the window is seen; it follows its target softly."""
    x: float = WINDOW[0] / 2
    y: float = WINDOW[1] / 2
    zoom: float = 1.0
    target: tuple[float, float, float] = (WINDOW[0] / 2, WINDOW[1] / 2, 1.0)
    speed: tuple[float, float, float] = (0.0, 0.0, 0.0)
    pace: float = 3.4

    def step(self, seconds: float) -> None:
        """Move towards the target like a damped spring, which never overshoots."""
        now = (self.x, self.y, self.zoom)
        speed = []
        for place, wanted, moving in zip(now, self.target, self.speed, strict=True):
            speed.append(moving + seconds * (self.pace ** 2 * (wanted - place)
                                             - 2 * self.pace * moving))
        self.speed = tuple(speed)
        self.x, self.y, self.zoom = (a + b * seconds for a, b in zip(now, speed, strict=True))

    def seen(self) -> QRectF:
        """The part of the window in the picture, in the window's own coordinates."""
        zoom = max(1.0, self.zoom)
        w, h = WINDOW[0] / zoom, WINDOW[1] / zoom
        x = min(max(self.x - w / 2, 0.0), WINDOW[0] - w)
        y = min(max(self.y - h / 2, 0.0), WINDOW[1] - h)
        return QRectF(x, y, w, h)


class Encoder:
    """Hands pictures to ffmpeg, which writes an H.264 film every browser plays."""

    def __init__(self, ffmpeg: str, path: Path, fps: int, *, draft: bool = False) -> None:
        self._process = subprocess.Popen(
            [ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
             "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
             "-preset", "veryfast" if draft else "slow", "-crf", "32" if draft else "29",
             "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE)

    def add(self, image: QImage) -> None:
        """Append one picture."""
        self._process.stdin.write(image.constBits())

    def close(self) -> None:
        """Finish the file; an ``OSError`` when ffmpeg failed."""
        self._process.stdin.close()
        if self._process.wait() != 0:
            raise OSError("ffmpeg could not write the film")


class Stage:
    """Everything a scene uses to act and to be seen."""

    def __init__(self, app: QApplication, window: QWidget, encoder: Encoder, *,
                 fps: int, font: str) -> None:
        self.app, self.window, self.encoder = app, window, encoder
        self.fps, self.font = fps, font
        self.camera = Camera()
        self.pointer: Point = (WINDOW[0] * 0.62, WINDOW[1] * 0.72)
        self.pointer_shown = False
        self.frames = 0
        self.stills: dict[str, QImage] = {}
        self._dialogs: list[tuple[QWidget, QPoint]] = []
        self._over: QWidget | None = None       # what the pointer was over
        self._pressed_at = -1e9
        self._caption = ("", "")
        self._before = ("", "")
        self._caption_at = -1e9
        self._keys: tuple[str, ...] = ()
        self._keys_at = -1e9
        self._last: QImage | None = None

    # ---- time ------------------------------------------------------------------------------
    @property
    def now(self) -> float:
        """Seconds of film so far."""
        return self.frames / self.fps

    def work(self, seconds: float) -> None:
        """Let the program run without filming."""
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            self._events()
            time.sleep(0.004)

    def _events(self) -> None:
        """What an event loop does; ``processEvents`` alone leaves deleted widgets on show."""
        self.app.processEvents()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for(self, ready: Callable[[], bool], seconds: float = 30.0) -> None:
        """Run the program, not filmed, until *ready*; a ``TimeoutError`` when it never is."""
        until = time.monotonic() + seconds
        while not ready():
            if time.monotonic() > until:
                raise TimeoutError("the program did not get ready")
            self.work(0.05)

    def hold(self, seconds: float, *, still: bool = False,
             during: Callable[[float], None] | None = None) -> None:
        """Film for *seconds*; *during* is called before each picture with the share done (up to 1),
        ``still`` reuses the last grab."""
        count = max(1, round(seconds * self.fps))
        for index in range(count):
            if during is not None:
                during((index + 1) / count)
            self.shoot(grab=not still or self._last is None)

    # ---- acting ----------------------------------------------------------------------------
    def say(self, title: str, line: str = "") -> None:
        """Change the caption."""
        self._before, self._caption = self._caption, (title, line)
        self._caption_at = self.now

    def look(self, at: Point | QWidget | None = None, zoom: float = 1.0) -> None:
        """Turn the camera to a point or a widget; without one, back to the whole window."""
        if isinstance(at, QWidget):
            at = self.place(at)
        x, y = at or (WINDOW[0] / 2, WINDOW[1] / 2)
        self.camera.target = (x, y, zoom)

    def place(self, widget: QWidget, x: float = 0.5, y: float = 0.5) -> Point:
        """A point of *widget*, by its shares, in the window's coordinates."""
        inside = QPoint(round(widget.width() * x), round(widget.height() * y))
        point = widget.mapToGlobal(inside) - self.window.mapToGlobal(QPoint(0, 0))
        return (point.x(), point.y())

    def go(self, to: Point | QWidget, seconds: float = 0.7) -> None:
        """Move the pointer there on a slightly bent path."""
        if isinstance(to, QWidget):
            to = self.place(to)
        self.pointer_shown = True
        (x0, y0), (x1, y1) = self.pointer, to
        bend = 0.08 * math.dist((x0, y0), (x1, y1))

        def move(share: float) -> None:
            t = ease(share)
            self.pointer = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - bend * math.sin(math.pi * t))
            self._mouse(QEvent.Type.MouseMove, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton)

        self.hold(seconds, during=move)

    def click(self, *, double: bool = False, pause: float = 0.35) -> None:
        """Click where the pointer is."""
        self._pressed_at = self.now
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        self._mouse(QEvent.Type.MouseButtonPress, left, left)
        self._mouse(QEvent.Type.MouseButtonRelease, left, none)
        if double:
            self._mouse(QEvent.Type.MouseButtonDblClick, left, left)
            self._mouse(QEvent.Type.MouseButtonRelease, left, none)
        self.hold(pause)

    def drag(self, points: Iterable[Point], seconds: float, target: QWidget | None = None) -> None:
        """Press at the first point, pass through the others, let go at the last."""
        path = list(points)
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        self.pointer, self.pointer_shown = path[0], True
        target = target or self._under()
        self._pressed_at = self.now
        self._mouse(QEvent.Type.MouseButtonPress, left, left, target)
        done = 0

        def move(share: float) -> None:
            nonlocal done
            upto = max(done + 1, round(share * (len(path) - 1)))
            for point in path[done + 1:upto + 1]:
                self.pointer = point
                self._mouse(QEvent.Type.MouseMove, none, left, target)
            done = min(upto, len(path) - 1)
            self._pressed_at = self.now

        self.hold(seconds, during=move)
        self._mouse(QEvent.Type.MouseButtonRelease, left, none, target)

    def slide(self, slider: QWidget, value: int, seconds: float) -> None:
        """Take a slider's handle to *value* with the pointer on it."""
        first = slider.value()
        span = slider.maximum() - slider.minimum()

        def spot(at: float) -> Point:
            return self.place(slider, 0.03 + 0.94 * (at - slider.minimum()) / span)

        self.go(spot(first), 0.45)

        def move(share: float) -> None:
            at = first + (value - first) * ease(share)
            slider.setValue(round(at))
            self.pointer = spot(at)
            self._pressed_at = self.now

        self.hold(seconds, during=move)

    def press(self, widget: QWidget, key: Qt.Key, *names: str,
              modifier=Qt.KeyboardModifier.NoModifier, pause: float = 0.6) -> None:
        """Press a key in *widget* and show *names* as key caps."""
        self.show_keys(*names)
        QTest.keyClick(widget, key, modifier)
        self.hold(pause)

    def show_keys(self, *names: str) -> None:
        """Show key caps in the caption's strip for a moment."""
        self._keys, self._keys_at = names, self.now

    def type(self, field: QWidget, text: str, each: float = 0.07) -> None:
        """Write *text* into *field*, letter by letter."""
        for letter in text:
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                self.app.sendEvent(field, QKeyEvent(    # QTest aborts on anything but ASCII
                    kind, 0, Qt.KeyboardModifier.NoModifier, letter))
            self.hold(each)

    def open(self, dialog: QWidget, top: int) -> None:
        """Show a dialog in the middle of the window, *top* pixels down."""
        dialog.show()
        self._dialogs.append((dialog, QPoint((WINDOW[0] - dialog.width()) // 2, top)))

    def _under(self) -> QWidget:
        point = QPoint(round(self.pointer[0]), round(self.pointer[1]))
        return self.window.childAt(point) or self.window

    def _mouse(self, kind: QEvent.Type, button, held, target: QWidget | None = None) -> None:
        target = target or self._under()
        place = QPointF(*self.pointer)
        world = QPointF(self.window.mapToGlobal(QPoint(0, 0))) + place
        self._leave(target, world)
        event = QMouseEvent(kind, QPointF(target.mapFromGlobal(world.toPoint())), world,
                            button, held, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(target, event)

    def _leave(self, target: QWidget, world: QPointF) -> None:
        """Tell the widget the pointer was over that it is gone, or a tab stays lit."""
        before, self._over = self._over, target
        if before in (None, target) or not isValid(before):
            return
        self.app.sendEvent(before, QEvent(QEvent.Type.Leave))
        self.app.sendEvent(before, QHoverEvent(QEvent.Type.HoverLeave, QPointF(-1, -1), world,
                                               QPointF(-1, -1)))

    # ---- picture ---------------------------------------------------------------------------
    def grab(self) -> QImage:
        """The window as it looks now, with what is painted over the picture and its dialogs."""
        from Imervue.gui.toast import ToastCard
        self._events()
        pixmap = self.window.grab()
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        viewer = self.window.viewer
        if viewer.isVisible():          # painted after OpenGL, so a grab leaves it out
            painter.save()
            painter.translate(viewer.mapTo(self.window, QPoint(0, 0)))
            viewer._overlay.paint(painter)   # noqa: SLF001
            painter.restore()
        for toast in self.window.findChildren(ToastCard):
            if toast.isVisible():       # the overlay above has just covered it
                painter.drawPixmap(toast.mapTo(self.window, QPoint(0, 0)), toast.grab())
        self._dialogs = [(dialog, at) for dialog, at in self._dialogs
                         if isValid(dialog) and dialog.isVisible()]
        for dialog, at in self._dialogs:
            painter.fillRect(QRectF(at.x() - 1, at.y() - 1, dialog.width() + 2,
                                    dialog.height() + 2), QColor(0, 0, 0, 150))
            painter.drawPixmap(at, dialog.grab())
        painter.end()
        return pixmap.toImage()

    def shoot(self, *, grab: bool = True) -> None:
        """Film one picture."""
        self.camera.step(1 / self.fps)
        if grab:
            self._last = self.grab()
        image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
        painter = self.painter(image)
        self.draw_window(painter)
        self.draw_strip(painter)
        painter.end()
        self.add(image)

    def add(self, image: QImage) -> None:
        """Append a finished picture to the film."""
        self.encoder.add(image)
        self.frames += 1

    @staticmethod
    def painter(image: QImage) -> QPainter:
        """A painter with smooth edges, pictures and letters."""
        painter = QPainter(image)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform
                               | QPainter.RenderHint.TextAntialiasing)
        return painter

    def draw_window(self, painter: QPainter) -> None:
        """The part of the window the camera sees, and the pointer."""
        seen = self.camera.seen()
        ratio = self._last.devicePixelRatio()
        source = QRectF(seen.x() * ratio, seen.y() * ratio,
                        seen.width() * ratio, seen.height() * ratio)
        painter.save()
        painter.setClipRect(0, 0, WIDTH, HEIGHT - BAND)
        painter.drawImage(QRectF(0, 0, WIDTH, HEIGHT - BAND), self._last, source)
        if self.pointer_shown:
            scale = WIDTH / seen.width()
            painter.translate((self.pointer[0] - seen.x()) * scale,
                              (self.pointer[1] - seen.y()) * scale)
            self._draw_pointer(painter)
        painter.restore()

    def _draw_pointer(self, painter: QPainter) -> None:
        since = (self.now - self._pressed_at) / 0.4
        if 0 <= since < 1:
            ring = QColor(ACCENT)
            ring.setAlphaF(0.75 * (1 - since))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ring, 4))
            painter.drawEllipse(QPointF(0, 0), 8 + 26 * ease(since), 8 + 26 * ease(since))
        painter.scale(1.7, 1.7)
        painter.setPen(QPen(QColor("#101418"), 1.4))
        painter.setBrush(QColor("white"))
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in _POINTER]))

    def draw_strip(self, painter: QPainter) -> None:
        """The caption, and the keys just pressed."""
        top = HEIGHT - BAND
        painter.fillRect(0, top, WIDTH, BAND, QColor(INK))
        painter.fillRect(0, top, WIDTH, 2, QColor("#26303b"))
        turned = ease((self.now - self._caption_at) / 0.45)
        for (title, line), shown, shift in ((self._before, 1 - turned, -10 * turned),
                                            (self._caption, turned, 14 * (1 - turned))):
            if not title or shown <= 0:
                continue
            painter.setOpacity(shown)
            width = self.write(painter, title, 56 + shift, top + BAND / 2, 40, bold=True)
            self.write(painter, line, 56 + shift + width + 30, top + BAND / 2 + 3, 27, colour=SOFT)
        painter.setOpacity(1.0)
        since = self.now - self._keys_at
        if self._keys and since < 1.5:
            painter.setOpacity(ease((1.5 - since) / 0.35))
            self._draw_keys(painter, top + BAND / 2, sunk=since < 0.16)
            painter.setOpacity(1.0)

    def write(self, painter: QPainter, text: str, x: float, y: float, size: float, *,
              bold: bool = False, colour: str = PAPER) -> float:
        """Write *text* from *x*, centred on *y*; return its width."""
        font = QFont(self.font)
        font.setPixelSize(round(size))
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(colour))
        metrics = QFontMetricsF(font)
        painter.drawText(QPointF(x, y + (metrics.ascent() - metrics.descent()) / 2), text)
        return metrics.horizontalAdvance(text)

    def _draw_keys(self, painter: QPainter, y: float, *, sunk: bool) -> None:
        font = QFont("Segoe UI")
        font.setPixelSize(30)
        font.setWeight(QFont.Weight.DemiBold)
        metrics = QFontMetricsF(font)
        x = float(WIDTH - 56)
        for name in reversed(self._keys):
            wide = max(60.0, metrics.horizontalAdvance(name) + 40)
            x -= wide
            box = QRectF(x, y - 30 + (3 if sunk else 0), wide, 56)
            foot = QPainterPath()
            foot.addRoundedRect(QRectF(x, y - 26, wide, 58), 10, 10)
            painter.fillPath(foot, QColor("#7f8b97"))
            cap = QPainterPath()
            cap.addRoundedRect(box, 10, 10)
            painter.fillPath(cap, QColor(ACCENT if sunk else PAPER))
            painter.setFont(font)
            painter.setPen(QColor(INK))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
            x -= 14

    # ---- stills ----------------------------------------------------------------------------
    def keep(self, name: str) -> None:
        """Keep the window as it looks now as a picture for the documentation."""
        self.stills[name] = self.grab()
