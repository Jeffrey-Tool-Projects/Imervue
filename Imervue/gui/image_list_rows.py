"""Cached image metadata and GUI-thread thumbnail conversion."""

from __future__ import annotations
from collections import OrderedDict
from collections.abc import Iterable, Set
from dataclasses import dataclass
from pathlib import Path
from PySide6.QtGui import QGuiApplication, QIcon, QImage, QPixmap

from Imervue.gpu_image_view.shown_file_watch import displayed_signature
from Imervue.gpu_image_view.tile_loader_offline import FileSignature, same_file_signature
from Imervue.gui.image_list_sort_worker import _SortValues
from Imervue.gui.image_list_values import _THUMB_SIZE

_PREVIEW_LIMIT = 512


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
    dimensions_failed: bool = False

    def invalidate(self) -> None:
        """Forget the file's previous metadata but keep its thumbnail until repainted."""
        self.missing = self.width = self.height = self.size_kb = self.mtime = None
        self.stat_failed = self.dimensions_failed = False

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


_Preview = tuple[_RowMeta, FileSignature | None]


class _PreviewCache:
    """Keep displayed rows pinned and evict the least recently used offscreen pixels."""

    def __init__(self):
        self._recent: OrderedDict[int, _Preview] = OrderedDict()
        self._pinned: OrderedDict[int, _Preview] = OrderedDict()
        self._visible: set[int] = set()
        self._placeholder: QIcon | None = None

    def set_visible(self, rows: Iterable[_RowMeta] = ()) -> None:
        """Protect the current viewport, even if it exceeds the usual budget."""
        visible = {id(row) for row in rows}
        if visible == self._visible:
            return
        for key in tuple(self._pinned):
            if key not in visible:
                self._recent[key] = self._pinned.pop(key)
        for key in visible:
            if key in self._recent:
                self._pinned[key] = self._recent.pop(key)
        self._visible = visible
        self._trim()

    def store(self, row: _RowMeta, pm: QPixmap, ok: bool, signature: FileSignature | None) -> None:
        """Remember a completed read, sharing one placeholder for terminal failures."""
        if not ok and self._placeholder is None:
            self._placeholder = QIcon(pm)
        row.icon = QIcon(pm) if ok else self._placeholder
        row.fetched = True
        self._touch(row, replace=True, signature=signature if ok else None)

    def _touch(self, row: _RowMeta, *, replace: bool = False,
               signature: FileSignature | None = None) -> None:
        key = id(row)
        cache = self._pinned if key in self._visible else self._recent
        if replace:
            cache[key] = row, signature
        cache.move_to_end(key)
        self._trim()

    def preview(self, row: _RowMeta) -> QIcon | None:
        """Refresh recency on decoration access, including an old icon during refetch."""
        if row.fetched and row.icon is None:
            row.icon = self._placeholder
            self._touch(row, replace=True)
        elif row.icon is not None:
            self._touch(row)
        return row.icon

    def signatures(self, paths: Set[str]) -> dict[str, FileSignature | None]:
        """Return versions of cached icons, with None for conflicting occurrences."""
        versions: dict[str, FileSignature | None] = {}
        for cache in (self._pinned, self._recent):
            for row, signature in cache.values():
                if signature is None or row.path not in paths:
                    continue
                previous = versions.setdefault(row.path, signature)
                if previous is signature or previous is None:
                    continue
                if same_file_signature(previous, signature):
                    versions[row.path] = displayed_signature(signature, previous)
                else:
                    versions[row.path] = None
        return versions

    def _trim(self) -> None:
        while self._recent and len(self._recent) + len(self._pinned) > _PREVIEW_LIMIT:
            _, (row, _) = self._recent.popitem(last=False)
            # A terminal failure stays fetched until refetch explicitly permits retries.
            if row.icon is not self._placeholder:
                row.fetched = False
            row.icon = None

    def discard(self, row: _RowMeta) -> None:
        """Release an occurrence independently of any duplicates."""
        key = id(row)
        self._visible.discard(key)
        self._pinned.pop(key, None)
        self._recent.pop(key, None)
        row.icon = None

    def clear(self) -> None:
        """Release icons even if the deleted model's Python wrapper survives."""
        for cache in (self._recent, self._pinned):
            for row, _ in cache.values():
                row.icon = None
            cache.clear()
        self._visible.clear()
        self._placeholder = None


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

    def _apply_row_meta(
        self, row: _RowMeta, pm: QPixmap | None, w: int, h: int, size_kb: float,
        mtime: float, ok: bool, *, missing: bool | None = None,
        signature: FileSignature | None = None,
    ) -> None:
        if missing is True:
            row.invalidate()
        if ok or missing is False:
            row.size_kb = size_kb
            row.mtime = mtime
        if ok or (w and h):
            row.width = w
            row.height = h
        if ok or missing is not None:
            row.missing = False if ok else missing
        if pm is not None:
            self._previews.store(row, pm, ok, signature)
