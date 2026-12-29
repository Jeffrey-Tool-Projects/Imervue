"""The scenes of the introduction film; ``make_intro.py`` plays them on ``intro_stage.py``."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QWheelEvent

from intro_stage import HEIGHT, INK, PAPER, SOFT, WIDTH, WINDOW, Stage, ease
from make_intro import Words, curve, ring

_LAKE, _DUNES, _RED, _MIST, _ALPEN, _STORM = 0, 2, 4, 5, 11, 13
_INK, _PETALS = (38, 26, 38), ((255, 196, 210), (252, 224, 232), (240, 148, 176))
Point = tuple[float, float]


class Film:
    """Plays the scenes in order on a :class:`Stage`."""

    def __init__(self, stage: Stage, words: Words, photos: list[Path], clip: Path,
                 repository: str) -> None:
        self.stage, self.words, self.photos = stage, words, photos
        self.clip, self.repository = clip, repository
        self.window = stage.window
        self.viewer = self.window.viewer
        self.starts: dict[str, float] = {}      # when each scene began, in seconds
        self.scenes: dict[str, Callable[[], None]] = {
            "opening": self.opening, "browse": self.browse, "rate": self.rate,
            "find": self.find, "develop": self.develop, "paint": self.paint,
            "cut": self.cut, "closing": self.closing}

    def play(self, only: tuple[str, ...] = ()) -> None:
        """Play every scene, or *only* those named."""
        stage = self.stage
        stage.work(2.0)
        stage.wait_for(self._wall_is_full)
        self.window.video_edit_workspace.load(str(self.clip))
        for name, scene in self.scenes.items():
            if not only or name in only:
                self.starts[name] = stage.now
                scene()

    # ---- helpers ---------------------------------------------------------------------------
    def _wall_is_full(self) -> bool:
        """Whether the wall shows its thumbnails; the hidden window is drawn only by a grab."""
        self.stage.grab()
        shown = [rect[4] for rect in self.viewer.tile_rects]
        return len(shown) >= 6 and all(path in self.viewer.tile_cache for path in shown)

    def picture(self, index: int) -> QImage:
        """One of the sample pictures."""
        return QImage(str(self.photos[index]))

    def tile(self, index: int) -> tuple[Point, QRectF]:
        """The middle and the frame of a thumbnail, in the window's coordinates."""
        name = self.photos[index].name
        x0, y0, x1, y1 = next(r[:4] for r in self.viewer.tile_rects if Path(r[4]).name == name)
        corner = self.viewer.mapTo(self.window, QPoint(0, 0))
        frame = QRectF(x0 + corner.x(), y0 + corner.y(), x1 - x0, y1 - y0)
        return (frame.center().x(), frame.center().y()), frame

    def tab(self, page) -> None:
        """Go to a page of the main tabs with the pointer."""
        tabs = self.window._main_tabs       # noqa: SLF001
        bar = self.window._workspace_tab_bar    # noqa: SLF001
        index = next(i for i in range(tabs.count()) if tabs.widget(i) is page
                     or tabs.widget(i).isAncestorOf(page))
        middle = bar.tabRect(index).center()
        self.stage.go(self.stage.place(bar, middle.x() / bar.width(), middle.y() / bar.height()))
        self.stage.click()
        if tabs.currentIndex() != index:
            tabs.setCurrentIndex(index)

    def wheel(self, turns: int, seconds: float) -> None:
        """Turn the wheel over the viewer, a notch at a time."""
        stage, viewer = self.stage, self.viewer
        done = 0

        def turn(share: float) -> None:
            nonlocal done
            while done < round(share * abs(turns)):
                done += 1
                world = QPointF(self.window.mapToGlobal(QPoint(0, 0))) + QPointF(*stage.pointer)
                event = QWheelEvent(
                    QPointF(viewer.mapFromGlobal(world.toPoint())), world, QPoint(0, 0),
                    QPoint(0, 120 if turns > 0 else -120), Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
                stage.app.sendEvent(viewer, event)

        stage.hold(seconds, during=turn)

    # ---- opening and closing ---------------------------------------------------------------
    def opening(self) -> None:
        """A picture fills the film, then takes its place among the others on the wall."""
        stage, photo = self.stage, self.picture(_LAKE)
        stage._last = stage.grab()      # noqa: SLF001
        _, frame = self.tile(_LAKE)
        scale = WIDTH / WINDOW[0]
        small = QRectF(frame.x() * scale, frame.y() * scale,
                       frame.width() * scale, frame.height() * scale)
        tall = WIDTH * photo.height() / photo.width()
        full = QRectF(0, (HEIGHT - tall) * 0.55, WIDTH, tall)
        stage.say(*self.words.open)
        still, shrink = 2.6, 1.3
        for index in range(round((still + shrink) * stage.fps)):
            t = index / stage.fps
            share = ease((t - still) / shrink)
            grown = 1 + 0.035 * (1 - ease(min(1, t / still)))
            image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
            painter = stage.painter(image)
            painter.fillRect(0, 0, WIDTH, HEIGHT, QColor(INK))
            painter.setOpacity(share)
            stage.draw_window(painter)
            stage.draw_strip(painter)
            painter.setOpacity(1.0)
            box = QRectF(*(a + (b - a) * share for a, b in zip(
                full.getRect(), small.getRect(), strict=True)))
            painter.translate(box.center())
            painter.scale(grown, grown)
            painter.translate(-box.center())
            painter.drawImage(box, photo)
            painter.resetTransform()
            self._title(painter, self.words.lead, 1 - ease((t - still) / 0.4))
            painter.end()
            stage.add(image)

    def _title(self, painter, line: str, shown: float, name: str = "Imervue") -> None:
        if shown <= 0:
            return
        shade = QLinearGradient(0, HEIGHT * 0.5, 0, HEIGHT)
        shade.setColorAt(0, QColor(8, 10, 20, 0))
        shade.setColorAt(1, QColor(8, 10, 20, 210))
        painter.setOpacity(shown)
        painter.fillRect(0, 0, WIDTH, HEIGHT, shade)
        self.stage.write(painter, name, 110, HEIGHT - 260, 150, bold=True)
        self.stage.write(painter, line, 118, HEIGHT - 128, 48)
        painter.setOpacity(1.0)

    def closing(self) -> None:
        """The last picture, and where to get the program."""
        stage, photo = self.stage, self.picture(_RED)
        before = stage._last or stage.grab()    # noqa: SLF001
        stage._last = before    # noqa: SLF001
        tall = WIDTH * photo.height() / photo.width()
        seconds = 4.6
        for index in range(round(seconds * stage.fps)):
            t = index / stage.fps
            image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
            painter = stage.painter(image)
            stage.draw_window(painter)
            stage.draw_strip(painter)
            painter.setOpacity(ease(t / 0.8))
            grown = 1.05 - 0.05 * ease(t / seconds)
            painter.drawImage(QRectF(WIDTH * (1 - grown) / 2, (HEIGHT - tall * grown) * 0.6,
                                     WIDTH * grown, tall * grown), photo)
            self._title(painter, self.words.closing, ease((t - 0.5) / 0.7))
            painter.setOpacity(ease((t - 1.2) / 0.7))
            for row, (text, colour) in enumerate((("pip install Imervue", PAPER),
                                                  (self.repository, PAPER),
                                                  (self.words.systems, SOFT))):
                self._right(painter, text, HEIGHT - 252 + 62 * row, colour)
            painter.end()
            stage.add(image)

    def _right(self, painter, text: str, y: float, colour: str) -> None:
        shown = painter.opacity()
        painter.setOpacity(0.0)
        width = self.stage.write(painter, text, 0, y, 36)
        painter.setOpacity(shown)
        self.stage.write(painter, text, WIDTH - 110 - width, y, 36, colour=colour)

    # ---- the four tabs ---------------------------------------------------------------------
    def browse(self) -> None:
        """Scroll the wall, open a picture and look at it closely."""
        stage = self.stage
        stage.say(*self.words.open)
        stage.go(stage.place(self.viewer, 0.985, 0.55), 0.8)     # no thumbnail there to preview
        self.wheel(-9, 2.2)
        stage.hold(0.3)
        self.wheel(9, 1.2)
        middle, _ = self.tile(_LAKE)
        stage.go(middle, 0.7)
        stage.say(*self.words.look)
        stage.click(pause=0.5)
        stage.wait_for(lambda: self.viewer.deep_zoom is not None)
        stage.hold(1.4)
        stage.keep("deepzoom")
        stage.go(stage.place(self.viewer, 0.62, 0.52), 0.6)
        self.wheel(15, 2.0)
        stage.hold(1.2)
        self.wheel(-15, 0.9)
        stage.press(self.viewer, Qt.Key.Key_Escape, "Esc", pause=0.8)

    def rate(self) -> None:
        """Stars, picks and rejects from the keyboard."""
        stage, viewer = self.stage, self.viewer
        stage.say(*self.words.rate)
        stage.pointer_shown = False
        stage.look(stage.place(viewer, 0.5, 0.42), 1.42)
        stage.hold(0.8)
        for stars, flag in (("4", "P"), ("5", "P"), ("1", "X"), ("5", "P"), ("3", None),
                            ("5", None)):
            stage.press(viewer, Qt.Key.Key_Right, "→", pause=0.4)
            stage.press(viewer, getattr(Qt.Key, f"Key_{stars}"), stars, pause=0.4)
            if flag == "P":
                stage.press(viewer, Qt.Key.Key_P, "P", pause=0.4)
            elif flag:
                stage.press(viewer, Qt.Key.Key_X, "Shift", "X",
                            modifier=Qt.KeyboardModifier.ShiftModifier, pause=0.5)
        stage.look()
        stage.hold(0.9)
        self._label_some()
        stage.work(4.0)     # until the notices are gone
        stage.keep("browse")

    def _label_some(self) -> None:
        from Imervue.user_settings.color_labels import set_color_label
        for index, colour in ((1, "green"), (2, "red"), (4, "blue")):
            set_color_label(str(self.photos[index]), colour)
        self.viewer.update()

    def find(self) -> None:
        """The command palette filters the wall by stars."""
        from Imervue.gui.command_palette import CommandPaletteDialog
        stage = self.stage
        stage.say(*self.words.find)
        stage.pointer_shown = False
        stage.show_keys("Ctrl", "Shift", "P")
        palette = CommandPaletteDialog(self.window)
        stage.open(palette, 70)
        stage.look((WINDOW[0] / 2, 260), 1.25)
        stage.hold(0.8)
        field, rows = palette._input, palette._list     # noqa: SLF001
        stage.type(field, self.words.query, 0.09)
        stage.hold(0.4)
        wanted = next(i for i in range(rows.count()) if rows.item(i).text().count("★") == 5)
        while rows.currentRow() < wanted:
            stage.press(field, Qt.Key.Key_Down, "↓", pause=0.22)
        stage.keep("palette")
        stage.hold(0.4)
        stage.press(field, Qt.Key.Key_Return, "Enter", pause=0.2)
        palette.close()
        stage.look()
        stage.hold(1.8)
        stage.keep("filter")
        self.window.set_filter_condition("rating", "")
        stage.work(0.8)

    def develop(self) -> None:
        """Bring a dull morning to life, and compare."""
        stage, window = self.stage, self.window
        window.open_and_focus_viewer(str(self.photos[_MIST]))
        stage.work(1.5)
        stage.say(*self.words.develop)
        panel = window.modify_panel
        self.tab(window._modify_window)     # noqa: SLF001
        stage.work(1.5)
        stage.hold(0.5)
        stage.look((WINDOW[0] * 0.72, WINDOW[1] * 0.5), 1.18)
        stage.slide(panel._exposure, 8, 0.7)       # noqa: SLF001
        stage.slide(panel._contrast, 15, 0.8)       # noqa: SLF001
        stage.slide(panel._saturation, 40, 0.8)     # noqa: SLF001
        if not panel._advanced_toggle.isChecked():      # noqa: SLF001
            stage.go(panel._advanced_toggle, 0.4)       # noqa: SLF001
            panel._advanced_toggle.setChecked(True)     # noqa: SLF001
            stage.click(pause=0.4)
            panel._advanced_toggle.setChecked(True)     # noqa: SLF001
        warm = panel._adv_sliders["temperature"]        # noqa: SLF001
        stage.slide(warm, 18, 0.9)
        stage.hold(0.6)
        stage.look()
        stage.hold(0.5)
        stage.work(1.0)
        stage.keep("modify")
        stage.say(*self.words.compare)
        for shown, seconds in ((True, 1.2), (False, 1.0), (True, 0.8), (False, 1.2)):
            if shown:
                stage.show_keys("\\")
            panel._hold_to_compare(shown)       # noqa: SLF001
            stage.hold(seconds)

    def cut(self) -> None:
        """Mark two parts of a clip and export them."""
        from Imervue.video_edit import workspace
        stage, page = self.stage, self.window.video_edit_workspace
        stage.wait_for(lambda: page.probe is not None)
        stage.say(*self.words.cut)
        self.tab(page)
        stage.work(1.2)
        for start, end in ((0.06, 0.27), (0.42, 0.80)):
            for share, seconds, steps in ((start, 0.6, (("I", page.mark_in),)),
                                          (end, 1.0, (("O", page.mark_out),
                                                      ("A", page.add_in_out_segment)))):
                self._seek(page, share, seconds)
                for key, step in steps:     # what its shortcut calls: a hidden window gets none
                    stage.show_keys(key)
                    step()
                    stage.hold(0.4)
        stage.look()
        stage.hold(0.6)
        stage.keep("video")
        stage.say(*self.words.export)
        stage.go(page._export_button, 0.7)      # noqa: SLF001
        answer = (str(self.clip.with_name("Evening walk - cut.mp4")), "")
        workspace.QFileDialog.getSaveFileName = lambda *_args: answer   # instead of asking
        stage.click(pause=0.0)
        stage.hold(2.8)
        stage.wait_for(lambda: not page.export_running)
        stage.hold(1.2)

    def _seek(self, page, share: float, seconds: float) -> None:
        line = page._timeline       # noqa: SLF001
        first = self.stage.pointer
        target = self.stage.place(line, share, 0.5)
        if abs(first[1] - target[1]) > 20:
            self.stage.go(target, 0.5)
            first = target
        points = [(first[0] + (target[0] - first[0]) * k / 30, target[1]) for k in range(31)]
        self.stage.drag(points, seconds, line)

    # ---- paint -----------------------------------------------------------------------------
    def paint(self) -> None:
        """A blossoming branch over the lake, on a layer of its own."""
        stage, page = self.stage, self.window.paint_workspace
        page.load_image(np.array(Image.open(self.photos[_LAKE]).convert("RGBA")),
                        source_path=str(self.photos[_LAKE]))
        page.canvas().document().add_layer()
        stage.say(*self.words.paint)
        self.window._paint_menu_hint_shown = True       # noqa: SLF001  # a toast over the canvas
        self.tab(page)
        stage.work(2.0)
        state = page.state()
        page.canvas().reset_view()
        stage.work(0.5)
        page.timelapse()._record.trigger()      # noqa: SLF001
        state.set_tool("brush")
        stage.look(self._on_canvas((1500, 640)), 1.3)
        self._branch(state)
        self._blossoms(state)
        stage.look()
        stage.hold(1.2)
        stage.keep("paint")
        self._lapse(page)

    def _on_canvas(self, point: Point) -> Point:
        canvas = self.window.paint_workspace.canvas()
        corner = canvas.mapTo(self.window, QPoint(0, 0))
        return (corner.x() + canvas._pan_x + point[0] * canvas._zoom,     # noqa: SLF001
                corner.y() + canvas._pan_y + point[1] * canvas._zoom)     # noqa: SLF001

    def _stroke(self, points: list[Point], seconds: float) -> None:
        canvas = self.window.paint_workspace.canvas()
        self.stage.drag([self._on_canvas(p) for p in points], seconds, canvas)

    def _branch(self, state) -> None:
        state.set_foreground(_INK, commit=True)
        for size, seconds, points in (
                (46, 1.5, [(2390, 210), (2080, 330), (1730, 372), (1330, 318), (960, 420)]),
                (20, 0.6, [(1890, 356), (1760, 520), (1700, 690)]),
                (17, 0.5, [(1560, 350), (1440, 230), (1330, 120)]),
                (15, 0.5, [(1230, 340), (1130, 480), (1090, 620)]),
                (20, 0.4, [(2230, 280), (2130, 170), (2080, 60)])):
            state.set_brush(kind="pen", size=size, opacity=1.0, density=1.0, hardness=0.9,
                            taper_start=0, taper_end=min(500, 11 * size), scatter=0.0,
                            color_jitter=0.0, blend_mode="normal")
            self._stroke(curve(points), seconds)

    def _blossoms(self, state) -> None:
        places = [(1080, 380), (980, 425), (1096, 618), (1140, 470), (1335, 122), (1400, 196),
                  (1700, 688), (1755, 540), (1480, 300), (1620, 366), (1860, 350), (2084, 66),
                  (2150, 196), (1960, 352), (1240, 330), (1720, 610)]
        for number, middle in enumerate(places):
            state.set_brush(size=44, opacity=0.92, hardness=0.75, taper_start=0, taper_end=34,
                            color_jitter=0.12)
            state.set_foreground(_PETALS[number % 3], commit=True)
            for outer in ring(middle, 40, 5, number * 0.7):
                near = tuple(m + (o - m) * 0.35 for m, o in zip(middle, outer, strict=True))
                self._quick([near, outer])
            state.set_foreground((222, 164, 70), commit=True)
            state.set_brush(size=15, taper_end=0)
            self._quick([middle, (middle[0] + 1, middle[1] + 1)])
            self.stage.hold(0.13)

    def _quick(self, points: list[Point]) -> None:
        """A short stroke between two pictures of the film."""
        from PySide6.QtCore import QEvent
        stage, canvas = self.stage, self.window.paint_workspace.canvas()
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        path = [self._on_canvas(p) for p in points]
        for index in range(7):
            share = index / 6
            stage.pointer = tuple(a + (b - a) * share for a, b in zip(*path, strict=True))
            kind = QEvent.Type.MouseButtonPress if index == 0 else QEvent.Type.MouseMove
            stage._mouse(kind, left if index == 0 else none, left, canvas)      # noqa: SLF001
        stage._mouse(QEvent.Type.MouseButtonRelease, left, none, canvas)        # noqa: SLF001

    def _lapse(self, page) -> None:
        from Imervue.paint.timelapse_dialog import TimelapseDialog
        from Imervue.paint.timelapse_preview import TimelapsePreviewDialog
        from Imervue.paint.timelapse_video import TimelapseSettings
        stage = self.stage
        stage.say(*self.words.lapse)
        page.timelapse().stop(ask=False)
        for card in page.toast.visible_cards():
            card.dismiss()
        store = page.timelapse().store
        dialog = TimelapseDialog(store, TimelapseSettings(), self.window)
        stage.open(dialog, 130)
        stage.pointer_shown = False
        stage.look((WINDOW[0] / 2, 130 + dialog.height() / 2), 1.25)
        stage.hold(2.6)
        stage.keep("timelapse")
        settings = dialog.settings()
        dialog.close()
        dialog.deleteLater()
        preview = TimelapsePreviewDialog(store, settings, self.window)
        stage.open(preview, 140)
        stage.wait_for(preview._play.isEnabled)
        preview._play.click()
        preview._seek.setValue(round(settings.drawing_frames * 0.8))
        stage.keep("timelapse_preview")
        preview.close()
        preview.deleteLater()
        page.timelapse().drop()
        stage.look()
        stage.pointer_shown = True
