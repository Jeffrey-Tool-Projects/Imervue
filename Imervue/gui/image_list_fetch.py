"""Track lazy reads, stale results, and bounded retries."""

from __future__ import annotations
from weakref import ref
from PySide6.QtCore import (
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QTimer,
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

    def __init__(self, model, path: str, *, presence_only: bool = False):
        super().__init__()
        self._model = ref(model)
        self.path = path
        self.signals: _ThumbWorkerSignals | None = None
        self.indices: dict[int, QPersistentModelIndex] = {}
        self.presence_only = presence_only
        if presence_only:
            self._defer_presence()

    @Slot()
    def _defer_presence(self) -> None:
        # A decoration or metadata role later in this paint can supply the same stat.
        QTimer.singleShot(0, self, self._check_presence)

    def _live_model(self):
        model = self._model()
        if model is not None and isValid(model) and model._reads.get(self.path) is self:
            return model
        return None

    def _check_presence(self) -> None:
        model = self._live_model()
        if model is None or not self.presence_only:
            return
        if model._busy_column in (model.COL_SIZE, model.COL_MTIME):
            # These sorts also stat the file. Recheck when the sort ends or is cancelled.
            model.headerDataChanged.connect(
                self._defer_presence, Qt.ConnectionType.SingleShotConnection
            )
        elif any(i.isValid() and model._rows[i.row()].missing is None
                 for i in self.indices.values()):
            model._start_read(self)
        else:
            model._reads.pop(self.path)

    @Slot(str, QImage, int, int, float, float, bool)
    def _receive_thumbnail(self, path, img, w, h, size_kb, mtime, ok) -> None:
        # A queued sender may already have been destroyed and its address reused.
        if (model := self._live_model()) is not None and self.path == path:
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
            row.fetched = False
            self._retry.pop(row.path, None)
            if row.path in self._in_flight:
                self._stale.add(row.path)
                # A visible duplicate may already have a cached answer of its own.
                if not self._defer_presence:
                    continue
            self._row_changed(i, refetch=True)
        if changed and self._sort_state and self._sort_state[0] in self._METADATA_COLUMNS:
            self._sort_rows(self._rows, *self._sort_state)

    def _row_changed(self, i: int, *, refetch: bool = False, presence_only: bool = False) -> None:
        roles = [] if presence_only else [Qt.ItemDataRole.DecorationRole]
        last = self.COL_COUNT - 1
        if self._defer_presence:
            roles.extend((Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.BackgroundRole,
                          Qt.ItemDataRole.ToolTipRole))
        elif refetch:
            last = self.COL_THUMB
        else:
            roles.append(Qt.ItemDataRole.DisplayRole)
        self.dataChanged.emit(self.index(i, 0), self.index(i, last), roles)

    def _ensure_fetched(self, row: _RowMeta, index: QModelIndex | None = None, *,
                        presence_only: bool = False) -> None:
        if row.fetched:
            return
        if index is None:
            # A caller outside data() can supply just the row object.
            found = self._row_index(row.path, row)
            if found is None:
                return
            index = self.index(found[0], self.COL_THUMB)
        request = self._reads.get(row.path)
        if request is None:
            request = _PendingRead(self, row.path, presence_only=presence_only)
            self._reads[row.path] = request
        # Only requested occurrences need a position. Qt also tracks them through sorts.
        if id(row) not in request.indices:
            request.indices[id(row)] = QPersistentModelIndex(index)
        if presence_only:
            return
        if request.presence_only:
            request.presence_only = False
            if row.path in self._in_flight:
                # A column became visible while a stat-only read was already running.
                self._stale.add(row.path)
        if row.path not in self._in_flight:
            self._start_read(request)

    def _start_read(self, request: _PendingRead) -> None:
        self._in_flight.add(request.path)
        worker = _ThumbWorker(request.path, presence_only=request.presence_only)
        request.signals = worker.signals
        worker.signals.done.connect(request._receive_thumbnail)
        self._pool.start(worker)

    def _forget_rows(self, rows: list[_RowMeta]) -> None:
        for row in rows:
            path = row.path
            request = self._reads.get(path)
            if request is not None:
                request.indices.pop(id(row), None)
                if request.indices:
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
        request = self._reads.get(path)
        if request is None:
            # Direct delivery without a worker retains the first matching row.
            found = self._row_index(path)
            if found is None:
                return
            i, row = found
            request = self._reads[path] = _PendingRead(self, path)
            request.indices[id(row)] = QPersistentModelIndex(self.index(i, 0))
        if path in self._stale or (not request.presence_only and not ok and self._bump_retry(path)):
            # Discard stale reads without charging the transient failure budget.
            self._stale.discard(path)
            self._start_read(request)
            return
        self._reads.pop(path)
        self._in_flight.discard(path)
        self._retry.pop(path, None)
        missing = request.signals.missing if request.signals is not None else None
        state = self._sort_state
        key = None
        if self._busy_column is None and state and state[0] in self._METADATA_COLUMNS:
            key = self._sort_key(state[0])
        pm = None if request.presence_only else self._pixmap_from_image(img)
        reorder = False
        for index in request.indices.values():
            if not index.isValid():
                continue
            row = self._rows[index.row()]
            previous = key(row) if key else None
            self._apply_row_meta(row, pm, w, h, size_kb, mtime, ok, missing=missing)
            if key and key(row) != previous:
                reorder = True
        for index in request.indices.values():
            if index.isValid():
                self._row_changed(index.row(), presence_only=request.presence_only)
        # A synchronous observer can reset the list or issue a new sort.
        if reorder and self._sort_state is state and isValid(self):
            self._order_metadata_rows(self._rows)
