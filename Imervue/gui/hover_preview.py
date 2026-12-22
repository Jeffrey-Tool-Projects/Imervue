"""
縮圖懸停預覽彈窗
Hover preview popup — a frameless tooltip-like window that shows a larger
view of whichever thumbnail the cursor is resting on.

Triggered by the viewer / list-view when the cursor stays on a tile for the
delay set in Preferences (``HOVER_DELAY_MS`` by default; the preview can be
turned off there). Cancel conditions: mouse leaves, moves to a different
tile, or the user clicks.

The file is decoded on a worker thread: decoding a large photo on the GUI
thread froze the wall for as long as it took, every time the cursor rested.
"""
from __future__ import annotations

import logging
import os
from collections import OrderedDict
from pathlib import Path

from PIL import Image

from Imervue.image.shown import as_shown_8bit
from Imervue.image.dimensions import image_dimensions
from Imervue.image.formats import ensure_pillow_opener
from Imervue.image.read_errors import IMAGE_READ_ERRORS
from Imervue.system.ui_scale import scaled_px
from PySide6.QtCore import QObject, QPoint, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QPixmap, QImage, QGuiApplication, QFont
from PySide6.QtWidgets import QLabel, QWidget, QVBoxLayout

HOVER_DELAY_MS = 500
PREVIEW_MAX_EDGE = 512
HOVER_ENABLED_KEY = "hover_preview_enabled"
HOVER_DELAY_KEY = "hover_preview_delay_ms"
HOVER_DELAY_RANGE = (100, 3000)
_CACHE_SIZE = 16

_logger = logging.getLogger("Imervue.hover_preview")


def hover_preview_settings() -> tuple[bool, int]:
    """Whether the preview is on, and its delay in ms (defaults for malformed settings)."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    enabled = user_setting_dict.get(HOVER_ENABLED_KEY)
    delay = user_setting_dict.get(HOVER_DELAY_KEY)
    if (not isinstance(delay, int) or isinstance(delay, bool)
            or not HOVER_DELAY_RANGE[0] <= delay <= HOVER_DELAY_RANGE[1]):
        delay = HOVER_DELAY_MS
    return (enabled if isinstance(enabled, bool) else True), delay


class HoverPreviewPopup(QWidget):
    """Frameless top-level that shows a scaled preview + filename caption."""

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet(
            "HoverPreviewPopup {"
            " background-color: palette(base); border: 1px solid palette(mid);"
            "}"
            "QLabel { color: palette(text); }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)

        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setMinimumSize(64, 64)
        layout.addWidget(self._image_label)

        self._caption = QLabel("")
        font = QFont("Segoe UI")
        font.setPixelSize(scaled_px(11))
        self._caption.setFont(font)
        self._caption.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self._caption.setWordWrap(False)
        layout.addWidget(self._caption)

    def show_for(self, path: str, anchor_global: QPoint) -> None:
        """Load ``path``, build the caption, and position near ``anchor_global``.

        The popup dodges the cursor so the user can keep browsing — it
        appears on the right of the anchor, or the left if that would
        cross the screen edge.
        """
        pm = _load_preview(path)
        if pm is None:
            self.hide()
            return
        self.show_pixmap(path, pm, image_dimensions(path), anchor_global)

    def show_pixmap(self, path: str, pm: QPixmap, dims: tuple[int, int] | None,
                    anchor_global: QPoint) -> None:
        """Show an already decoded preview of *path* near ``anchor_global``."""
        self._image_label.setPixmap(pm)
        self._image_label.setFixedSize(pm.size())

        caption = self._build_caption(path, dims or (pm.width(), pm.height()))
        self._caption.setText(caption)
        self.adjustSize()

        self.move(_clamp_to_screen(anchor_global + QPoint(20, 20), self.size()))
        self.show()
        self.raise_()

    def _build_caption(self, path: str, dims: tuple[int, int]) -> str:
        """``name · W×H · size``; *dims* is the image's own size, not the scaled preview's."""
        name = Path(path).name
        try:
            stat = os.stat(path)
            size = stat.st_size
        except OSError:
            size = 0
        if size >= 1024 * 1024:
            size_str = f"{size / (1024 * 1024):.1f} MB"
        elif size > 0:
            size_str = f"{size / 1024:.0f} KB"
        else:
            size_str = "—"
        return f"{name}   \u00B7   {dims[0]}\u00D7{dims[1]}   \u00B7   {size_str}"


def _load_preview(path: str, max_edge: int = PREVIEW_MAX_EDGE) -> QPixmap | None:
    """Load a file and downscale to ``max_edge`` on the long side, as a pixmap (GUI thread)."""
    image = load_preview_image(path, max_edge)
    return None if image is None else QPixmap.fromImage(image)


def load_preview_image(path: str, max_edge: int = PREVIEW_MAX_EDGE) -> QImage | None:
    """Load a file and downscale to ``max_edge`` on the long side; safe off the GUI thread.

    Falls back to whatever PIL can open; returns None on failure so the
    popup stays hidden rather than showing a broken preview. The preview is
    turned upright by the file's EXIF orientation, as the viewer shows it.
    """
    ensure_pillow_opener(Path(path).suffix)
    try:
        with Image.open(path) as src:
            im = as_shown_8bit(src)
            w, h = im.size
            long_edge = max(w, h)
            if long_edge > max_edge:
                scale = max_edge / long_edge
                im = im.resize(
                    (int(w * scale), int(h * scale)),
                    Image.Resampling.LANCZOS,
                )
            data = im.tobytes("raw", "RGBA")
            return QImage(
                data, im.width, im.height, QImage.Format.Format_RGBA8888
            ).copy()
    except IMAGE_READ_ERRORS:
        return None


class _DecodeSignals(QObject):
    """Carries a finished decode back to the GUI thread: (token, path, (image, dims) or None)."""

    done = Signal(int, str, object)


class _DecodeJob(QRunnable):
    """Decode one preview on the thread pool and report it, whatever happens."""

    def __init__(self, token: int, path: str, signals: _DecodeSignals) -> None:
        super().__init__()
        self._token = token
        self._path = path
        self._signals = signals

    def run(self) -> None:
        """Decode, then emit ``done``; an unexpected error is logged and reported as no preview."""
        result = None
        try:
            image = load_preview_image(self._path)
            if image is not None:
                result = (image, image_dimensions(self._path))
        except Exception:  # noqa: BLE001 - worker boundary: always report back
            _logger.exception("Hover preview of %s failed", self._path)
        try:
            self._signals.done.emit(self._token, self._path, result)
        except RuntimeError:
            # The controller (and its signals object) went away with the window.
            _logger.debug("Hover preview finished after its controller was deleted")


def _file_stamp(path: str) -> float | None:
    """The file's modification time, so an edited file is decoded again."""
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def _clamp_to_screen(pos: QPoint, size: QSize) -> QPoint:
    """Keep the popup fully on-screen — flip to other side if it overflows."""
    screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
    if screen is None:
        return pos
    avail = screen.availableGeometry()
    x, y = pos.x(), pos.y()
    if x + size.width() > avail.right():
        x = avail.right() - size.width()
    if y + size.height() > avail.bottom():
        y = avail.bottom() - size.height()
    x = max(x, avail.left())
    y = max(y, avail.top())
    return QPoint(x, y)


class HoverPreviewController:
    """Orchestrates the delay timer + popup for a single host widget.

    One controller per host (the tile grid viewer owns one). Calling
    ``arm(path, pos)`` schedules a show after the delay; ``disarm()``
    cancels/hides. ``move(path, pos)`` is cheap and used while the cursor
    is still inside the same widget.
    """

    def __init__(self):
        self._popup = HoverPreviewPopup()
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timer)
        self._pending_path: str | None = None
        self._pending_pos: QPoint | None = None
        self._current_path: str | None = None
        self._token = 0
        self._signals = _DecodeSignals()
        self._signals.done.connect(self._on_decoded)
        self._cache: OrderedDict[str, tuple[float | None, QImage, tuple[int, int] | None]] = (
            OrderedDict())

    def arm(self, path: str, global_pos: QPoint) -> None:
        """Schedule a preview if ``path`` differs from the one already showing."""
        enabled, delay_ms = hover_preview_settings()
        if not enabled:
            self.disarm()
            return
        if path == self._current_path and self._popup.isVisible():
            # Same tile already showing — just track cursor for later moves
            self._pending_pos = global_pos
            return
        if path == self._pending_path and self._timer.isActive():
            self._pending_pos = global_pos  # keep latest anchor
            return
        self._pending_path = path
        self._pending_pos = global_pos
        self._timer.start(delay_ms)
        self._current_path = None
        self._token += 1

    def disarm(self) -> None:
        """Cancel pending timer and hide any visible popup."""
        self._timer.stop()
        self._token += 1          # a decode still running is no longer wanted
        self._pending_path = None
        self._pending_pos = None
        self._current_path = None
        if self._popup.isVisible():
            self._popup.hide()

    def _on_timer(self) -> None:
        if not self._pending_path or self._pending_pos is None:
            return
        path = self._pending_path
        cached = self._cache.get(path)
        if cached is not None and cached[0] == _file_stamp(path):
            self._cache.move_to_end(path)
            self._show(path, cached[1], cached[2])
            return
        QThreadPool.globalInstance().start(_DecodeJob(self._token, path, self._signals))

    def _on_decoded(self, token: int, path: str, result) -> None:
        """A decode finished; show it if the cursor is still resting on that tile."""
        if result is None:
            return
        image, dims = result
        self._cache[path] = (_file_stamp(path), image, dims)
        self._cache.move_to_end(path)
        while len(self._cache) > _CACHE_SIZE:
            self._cache.popitem(last=False)
        if token == self._token and path == self._pending_path:
            self._show(path, image, dims)

    def _show(self, path: str, image: QImage, dims: tuple[int, int] | None) -> None:
        if self._pending_pos is None:
            return
        self._current_path = path
        self._popup.show_pixmap(path, QPixmap.fromImage(image), dims, self._pending_pos)
