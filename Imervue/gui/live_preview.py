"""A small live preview for the apply-and-save effect dialogs.

The effects (Velvia, Emboss, Kaleidoscope, Tone Equalizer …) showed only
sliders: the result was seen after Apply & Save wrote a copy. :class:`LivePreview`
shows the photo at up to :data:`MAX_EDGE` pixels with the dialog's current
settings, re-rendered on the thread pool a moment after a control changes.
The dialog hands in ``transform()``, the same ``RGBA -> RGBA`` function its
Apply runs, so the preview cannot drift from the saved result.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QComboBox,
    QDial,
    QLabel,
    QSlider,
    QWidget,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.ui_scale import scaled_px

logger = logging.getLogger("Imervue.live_preview")

MAX_EDGE = 360
DELAY_MS = 180


def downscaled(array: np.ndarray, max_edge: int = MAX_EDGE) -> np.ndarray:
    """*array* shrunk so its longer side is at most *max_edge* (never enlarged)."""
    h, w = array.shape[:2]
    if max(h, w) <= max_edge:
        return np.ascontiguousarray(array)
    from PIL import Image
    scale = max_edge / max(h, w)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return np.asarray(Image.fromarray(array).resize(size, Image.Resampling.LANCZOS))


def to_qimage(array: np.ndarray) -> QImage:
    """An owned RGBA8888 QImage of an HxWx3/4 uint8 *array*."""
    rgba = array if array.shape[2] == 4 else np.dstack(
        [array, np.full(array.shape[:2], 255, dtype=np.uint8)])
    rgba = np.ascontiguousarray(rgba.astype(np.uint8))
    h, w = rgba.shape[:2]
    return QImage(rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


class _Signals(QObject):
    loaded = Signal(object)              # the downscaled source, or None
    rendered = Signal(int, object)       # generation, QImage or None


class _LoadJob(QRunnable):
    def __init__(self, path: str, signals: _Signals):
        super().__init__()
        self._path, self._signals = path, signals

    def run(self) -> None:
        source = None
        try:
            from Imervue.gui._apply_save import load_rgba
            source = downscaled(load_rgba(self._path))
        except Exception:  # noqa: BLE001 - worker boundary: always report back
            logger.exception("Preview source of %s could not be read", self._path)
        try:
            self._signals.loaded.emit(source)
        except RuntimeError:
            logger.debug("Preview source arrived after its dialog closed")


class _RenderJob(QRunnable):
    def __init__(self, generation: int, source: np.ndarray, transform, signals: _Signals):
        super().__init__()
        self._args = (generation, source, transform)
        self._signals = signals

    def run(self) -> None:
        generation, source, transform = self._args
        image = None
        try:
            image = to_qimage(transform(source.copy()))
        except Exception:  # noqa: BLE001 - worker boundary: always report back
            logger.exception("Preview render failed")
        try:
            self._signals.rendered.emit(generation, image)
        except RuntimeError:
            logger.debug("Preview finished after its dialog closed")


class LivePreview(QLabel):
    """The photo with the dialog's current settings, kept up to date as they change."""

    def __init__(self, path: str, transform: Callable[[], Callable[[np.ndarray], np.ndarray]],
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._transform = transform
        self._source: np.ndarray | None = None
        self._generation = 0
        self._pending = False
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(scaled_px(160))
        self.setText(language_wrapper.language_word_dict.get("live_preview_loading", "Preview…"))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DELAY_MS)
        self._timer.timeout.connect(self.render_now)
        self._signals = _Signals(self)
        self._signals.loaded.connect(self._on_loaded)
        self._signals.rendered.connect(self._on_rendered)
        QThreadPool.globalInstance().start(_LoadJob(path, self._signals))

    @property
    def generation(self) -> int:
        """Counts the renders asked for; an older one arriving late is dropped."""
        return self._generation

    def watch(self, dialog: QWidget) -> int:
        """Re-render when any slider, spin box, list or check box of *dialog* changes."""
        hooked = 0
        for widget in dialog.findChildren(QWidget):
            signal = _change_signal(widget)
            if signal is not None:
                signal.connect(self.schedule)
                hooked += 1
        self.schedule()
        return hooked

    def schedule(self, *_args) -> None:
        """Render a moment from now, so dragging a slider renders once it rests."""
        self._timer.start()

    def render_now(self) -> None:
        if self._source is None:
            self._pending = True
            return
        try:
            transform = self._transform()
        except (TypeError, ValueError):
            logger.exception("Preview settings are not usable")
            return
        self._generation += 1
        QThreadPool.globalInstance().start(
            _RenderJob(self._generation, self._source, transform, self._signals))

    def _on_loaded(self, source) -> None:
        if source is None:
            self.setText(language_wrapper.language_word_dict.get(
                "live_preview_unavailable", "No preview"))
            return
        self._source = source
        if self._pending:
            self._pending = False
            self.render_now()

    def _on_rendered(self, generation: int, image) -> None:
        if generation != self._generation:
            return
        if not isinstance(image, QImage) or image.isNull():
            self.setText(language_wrapper.language_word_dict.get(
                "live_preview_unavailable", "No preview"))
            return
        self.setPixmap(QPixmap.fromImage(image))


def _change_signal(widget: QWidget):
    """The signal a control emits when its value changes, or ``None``."""
    if isinstance(widget, (QSlider, QDial)):     # not the scroll bars inside a list
        return widget.valueChanged
    if isinstance(widget, QAbstractSpinBox) and hasattr(widget, "valueChanged"):
        return widget.valueChanged
    if isinstance(widget, QComboBox):
        return widget.currentIndexChanged
    if isinstance(widget, QAbstractButton) and widget.isCheckable():
        return widget.toggled
    return None
