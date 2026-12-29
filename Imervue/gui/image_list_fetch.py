"""Track lazy reads, stale results, and bounded retries."""

from __future__ import annotations
from weakref import ref
from PySide6.QtCore import (
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    Slot,
)
from PySide6.QtGui import QImage
from shiboken6 import isValid

from Imervue.gui.image_list_rows import _RowMeta
from Imervue.gui.image_list_worker import _ThumbWorker, _ThumbWorkerSignals
from Imervue.gui.image_list_values import _MAX_THUMB_RETRIES


class _PendingRead(QObject):
    """One GUI-thread receiver per read, even if a path is removed and restored."""

    def __init__(self, model, signals: _ThumbWorkerSignals, row: _RowMeta, index: QModelIndex):
        super().__init__()
        self._model = ref(model)
        self.signals = signals
        self.row = row
        self.index = QPersistentModelIndex(index)
        signals.done.connect(self._receive_thumbnail)

    @Slot(str, QImage, int, int, float, float, bool)
    def _receive_thumbnail(self, path, img, w, h, size_kb, mtime, ok) -> None:
        # A queued sender may already have been destroyed and its address reused.
        model = self._model()
        if model is not None and isValid(model) and model._reads.get(path) is self:
            model._on_fetched(path, img, w, h, size_kb, mtime, ok)


class ImageListFetchMixin:
    """Track lazy reads, stale results, and bounded retries."""

    def refetch(self, paths) -> None:
        """Read *paths* again: another program rewrote, removed or restored them.

        Each row keeps its old thumbnail until the new read lands, and is read
        again only once it is on screen. A read already under way may have
        seen the old file, so its result is dropped and the row read afresh.
        """
        wanted = set(paths)
        changed = False
        for i, row in enumerate(self._rows):
            if row.path not in wanted:
                continue
            changed = True
            row.invalidate()
            self._retry.pop(row.path, None)
            if row.path in self._in_flight:
                self._stale.add(row.path)
                continue
            row.fetched = False
            self.dataChanged.emit(
                self.index(i, self.COL_THUMB),
                self.index(i, self.COL_THUMB),
                [Qt.ItemDataRole.DecorationRole],
            )
        if changed and self._sort_state and self._sort_state[0] in self._METADATA_COLUMNS:
            self._sort_rows(self._rows, *self._sort_state)

    def _ensure_fetched(self, row: _RowMeta, index: QModelIndex | None = None) -> None:
        if row.fetched or row.path in self._in_flight:
            return
        if index is None:
            # A caller outside data() can supply just the row object.
            found = self._row_index(row.path, row)
            if found is None:
                return
            index = self.index(found[0], self.COL_THUMB)
        self._in_flight.add(row.path)
        worker = _ThumbWorker(row.path)
        # Only active reads need a position. Qt tracks inserts/removals, and
        # _apply_layout remaps these alongside the selection on a header sort.
        self._reads[row.path] = _PendingRead(self, worker.signals, row, index)
        self._pool.start(worker)

    def _forget_rows(self, rows: list[_RowMeta]) -> None:
        for row in rows:
            path = row.path
            request = self._reads.get(path)
            if request is not None and request.row is not row:
                continue
            self._reads.pop(path, None)
            self._in_flight.discard(path)
            self._retry.pop(path, None)
            self._stale.discard(path)

    def _row_index(self, path: str, target: _RowMeta | None = None) -> tuple[int, _RowMeta] | None:
        for i, row in enumerate(self._rows):
            if row.path == path and (target is None or target is row):
                return i, row
        return None

    def _bump_retry(self, path: str) -> bool:
        """Increment *path*'s retry counter; True while still under the cap."""
        count = self._retry.get(path, 0)
        if count >= _MAX_THUMB_RETRIES:
            return False
        self._retry[path] = count + 1
        return True

    def _on_fetched(
        self, path: str, img: QImage, w: int, h: int, size_kb: float, mtime: float, ok: bool
    ) -> None:
        request = self._reads.pop(path, None)
        self._in_flight.discard(path)
        if request is None:
            # Direct delivery without a worker retains the first matching row.
            found = self._row_index(path)
            if found is None:
                return
            i, row = found
        else:
            i, row = request.index.row(), request.row
            if not 0 <= i < len(self._rows) or self._rows[i] is not row:
                return
        if path in self._stale or (not ok and self._bump_retry(path)):
            # Discard stale reads without charging the transient failure budget.
            self._stale.discard(path)
            self._ensure_fetched(row, self.index(i, self.COL_THUMB))
            return
        self._retry.pop(path, None)
        missing = request.signals.missing if request else None
        state = self._sort_state
        key = None
        if self._busy_column is None and state and state[0] in self._METADATA_COLUMNS:
            key = self._sort_key(state[0])
            previous = key(row)
        self._apply_row_meta(row, self._pixmap_from_image(img), w, h, size_kb, mtime, ok,
                             missing=missing)
        self.dataChanged.emit(
            self.index(i, 0),
            self.index(i, self.COL_COUNT - 1),
            [Qt.ItemDataRole.DecorationRole, Qt.ItemDataRole.DisplayRole],
        )
        # A synchronous observer can reset the list or issue a new sort.
        if key is not None and key(row) != previous and self._sort_state is state and isValid(self):
            self._order_metadata_rows(self._rows)
