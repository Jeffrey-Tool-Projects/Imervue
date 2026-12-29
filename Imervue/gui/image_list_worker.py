"""Read file attributes, dimensions or detached thumbnails away from the GUI thread."""

from __future__ import annotations
import os
from enum import IntEnum
from pathlib import Path
from threading import Event
from PIL import Image
from PySide6.QtCore import (
    QRunnable,
    Signal,
    QObject,
)
from PySide6.QtGui import QImage
from Imervue.gpu_image_view.tile_loader_offline import FileSignature, file_signature
from Imervue.image.shown import as_shown_8bit
from Imervue.image.dimensions import image_dimensions
from Imervue.image.formats import RAW_EXTENSIONS, ensure_pillow_opener
from Imervue.image.orientation import QUARTER_TURN_CODES, exif_orientation
from Imervue.image.read_errors import IMAGE_READ_ERRORS

from Imervue.gui.image_list_values import _THUMB_SIZE, logger


class _Read(IntEnum):
    STAT = 1
    DIMENSIONS = 2
    PREVIEW = 3


class _ThumbWorkerSignals(QObject):
    # path, img, w, h, size_kb, mtime, ok. Carries a QImage (safe to build on a
    # worker thread) — NOT a QPixmap, which is a QPaintDevice and undefined to
    # create off the GUI thread. The receiving slot converts it. ``ok`` means a
    # thumbnail was decoded. Metadata reads can supply dimensions without pixels.
    done = Signal(str, QImage, int, int, float, float, bool)
    # Each runnable owns one signal object. Preserve its stat result even when
    # decoding failed, so the receiving thread needn't repeat the filesystem I/O.
    missing: bool | None = None
    stat_checked: bool = False
    source_signature: FileSignature | None = None


class _ThumbWorker(QRunnable):
    """Fetch file stat + a scaled thumbnail off the UI thread."""

    def __init__(self, path: str, *, presence_only: bool = False,
                 demand: _Read = _Read.PREVIEW, skip_stat: bool = False):
        super().__init__()
        self.path = path
        self.demand = _Read.STAT if presence_only else demand
        self.skip_stat = skip_stat
        self.cancelled = Event()
        self.signals = _ThumbWorkerSignals()

    @property
    def presence_only(self) -> bool:
        return self.demand == _Read.STAT

    def run(self) -> None:
        """Send the result and schedule signal cleanup on the owning GUI thread."""
        try:
            if self.cancelled.is_set():
                # The abandoned request still occupies a slot until the GUI hears back.
                self.signals.done.emit(self.path, QImage(), 0, 0, 0., 0., False)
            else:
                self._fetch()
        finally:
            # A reset can drop the receiver while the pool still owns this runnable.
            self.signals.deleteLater()

    def _fetch(self) -> None:
        size_kb = mtime = 0.0
        try:
            if not self.skip_stat:
                self.signals.stat_checked = True
                stat = os.stat(self.path)
                self.signals.missing = False
                size_kb = stat.st_size / 1024
                mtime = stat.st_mtime
                if self.demand == _Read.PREVIEW:
                    self.signals.source_signature = file_signature(self.path, stat)
            if self.demand != _Read.PREVIEW or self.cancelled.is_set():
                w = h = 0
                if self.demand == _Read.DIMENSIONS and not self.cancelled.is_set():
                    w, h = image_dimensions(self.path) or (0, 0)
                self.signals.done.emit(self.path, QImage(), w, h, size_kb, mtime, False)
                return
            ext = Path(self.path).suffix.lower()
            ensure_pillow_opener(ext)
            with Image.open(self.path) as src:
                w, h = src.size
                code = exif_orientation(src)
                src.thumbnail((_THUMB_SIZE, _THUMB_SIZE), Image.Resampling.LANCZOS)
                im = as_shown_8bit(src, code)
            if ext in RAW_EXTENSIONS:
                # Pillow sees the preview. Keep its size if libraw cannot read the file.
                w, h = image_dimensions(self.path) or (w, h)
            elif code in QUARTER_TURN_CODES:
                w, h = h, w
            data = im.tobytes("raw", "RGBA")
            qimg = QImage(data, im.width, im.height, QImage.Format.Format_RGBA8888)
            # .copy() detaches from the soon-freed `data` buffer; the GUI
            # thread turns this QImage into a QPixmap in _on_fetched.
            img = qimg.copy()
        # Any failure must still emit so the model clears the in-flight marker
        # and can retry rather than leaving the row stuck forever. A null QImage
        # tells the slot to build the placeholder pixmap on the GUI thread.
        except IMAGE_READ_ERRORS as exc:  # missing or unreadable file: expected
            if isinstance(exc, (FileNotFoundError, NotADirectoryError)):
                self.signals.missing = True
            self.signals.done.emit(self.path, QImage(), 0, 0, size_kb, mtime, False)
            return
        except Exception:  # noqa: BLE001 - worker boundary logs the bug and still emits
            logger.exception("Thumbnail worker failed for %s", self.path)
            self.signals.done.emit(self.path, QImage(), 0, 0, size_kb, mtime, False)
            return

        self.signals.done.emit(self.path, img, w, h, size_kb, mtime, True)
