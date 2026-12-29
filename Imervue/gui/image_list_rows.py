"""Cached image metadata and GUI-thread thumbnail conversion."""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from PySide6.QtGui import QGuiApplication, QIcon, QImage, QPixmap

from Imervue.gui.image_list_sort_worker import _SortValues
from Imervue.gui.image_list_values import _THUMB_SIZE


@dataclass(slots=True)
class _RowMeta:
    path: str
    missing: bool | None = None
    size_kb: float | None = None
    width: int | None = None
    height: int | None = None
    mtime: float | None = None
    icon: QIcon | None = None
    fetched: bool = False
    stat_failed: bool = False

    def invalidate(self) -> None:
        """Forget the file's previous metadata but keep its thumbnail until repainted."""
        self.missing = self.width = self.height = self.size_kb = self.mtime = None
        self.stat_failed = False

    def merge_values(self, values: _SortValues | _RowMeta) -> None:
        """Fill gaps left by the index and any thumbnail received during the scan."""
        if self.missing is None:
            self.missing = values.missing
        if values.width and values.height and not (self.width and self.height):
            self.width, self.height = values.width, values.height
        if self.size_kb is None:
            self.size_kb = values.size_kb
        if self.mtime is None:
            self.mtime = values.mtime

    def is_missing(self) -> bool:
        """Probe a cold row only when a caller needs its presence immediately."""
        if self.missing is None:
            self.missing = not Path(self.path).exists()
        return self.missing


class ImageListRowsMixin:
    """Initialize and update cached row values."""

    def _row_for_path(self, path: str) -> _RowMeta:
        row = _RowMeta(path)
        if self._metadata_index is None:
            return row
        meta = self._metadata_index.peek(path)
        if meta is None:
            return row
        # The index only caches successful stats. A later refetch invalidates this.
        row.missing = False
        row.size_kb = meta.size / 1024
        row.width = meta.width
        row.height = meta.height
        row.mtime = meta.mtime_ns / 1_000_000_000
        return row

    @staticmethod
    def _pixmap_from_image(img: QImage) -> QPixmap:
        """Build the thumbnail QPixmap on the GUI thread (QPixmap is a
        QPaintDevice, so it must not be created on the worker thread). A null
        image — the worker's failure marker — yields a plain placeholder."""
        if img.isNull():
            pm = QPixmap(_THUMB_SIZE, _THUMB_SIZE)
            pm.fill(QGuiApplication.palette().mid().color())
            return pm
        return QPixmap.fromImage(img)

    @staticmethod
    def _apply_row_meta(
        row: _RowMeta, pm: QPixmap | None, w: int, h: int, size_kb: float, mtime: float, ok: bool,
        *, missing: bool | None = None,
    ) -> None:
        if missing is True:
            row.invalidate()
        if ok or missing is False:
            row.size_kb = size_kb
            row.mtime = mtime
        if ok:
            row.width = w
            row.height = h
        if ok or missing is not None:
            row.missing = False if ok else missing
        if pm is None:
            # An inconclusive stat stays unknown until a refresh or an explicit check.
            row.stat_failed = missing is None
            return
        row.icon = QIcon(pm)
        row.fetched = True
