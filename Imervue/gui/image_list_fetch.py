"""Track lazy reads, stale results, and bounded retries."""

from __future__ import annotations
from collections import OrderedDict
from collections.abc import Iterator
from threading import Event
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
from Imervue.gui.image_list_worker import _Read, _ThumbWorker, _ThumbWorkerSignals
from Imervue.gui.image_list_values import _MAX_THUMB_RETRIES, logger


class _PendingRead(QObject):
    """One GUI-thread receiver per read, even if a path is removed and restored."""

    def __init__(self, model, path: str, demand: _Read = _Read.PREVIEW):
        super().__init__()
        self._model = ref(model)
        self.path = path
        self.signals: _ThumbWorkerSignals | None = None
        self.cancelled: Event | None = None
        self.indices: dict[int, QPersistentModelIndex] = {}
        self.demand = demand
        if demand == _Read.STAT:
            self._defer_presence()

    def cancel(self) -> None:
        if self.cancelled is not None:
            self.cancelled.set()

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
        if model is not None and self.demand == _Read.STAT and self.path not in model._in_flight:
            model._start_read(self)

    def rows(self, model) -> Iterator[_RowMeta]:
        """Yield the requested occurrences still in the model after a layout change."""
        return (model._rows[i.row()] for i in self.indices.values() if i.isValid())

    def needs_stat(self, model) -> bool:
        # A sort or explicit query may have supplied the answer while we waited.
        if model._busy_column in (model.COL_SIZE, model.COL_MTIME):
            # These sorts also stat the file. Recheck when the sort ends or is cancelled.
            model.headerDataChanged.connect(
                self._defer_presence, Qt.ConnectionType.SingleShotConnection
            )
            return False
        if any(model._needs_stat(row) for row in self.rows(model)):
            return True
        model._reads.pop(self.path)
        return False

    @Slot(str, QImage, int, int, float, float, bool)
    def _receive_thumbnail(self, path, img, w, h, size_kb, mtime, ok) -> None:
        # A queued sender may already have been destroyed and its address reused.
        model = self._model()
        if model is None or not isValid(model) or self.path != path:
            return
        if model._reads.get(path) is self:
            model._on_fetched(path, img, w, h, size_kb, mtime, ok)
        else:
            model._queue.active.discard(self)
        if isValid(model):
            model._pump_reads()


class _ReadQueue:
    """Keep cancelled receivers until the shared pool returns their slots."""

    def __init__(self):
        self.requests: dict[str, _PendingRead] = {}
        self.waiting: OrderedDict[str, _PendingRead] = OrderedDict()
        # A reset can leave two submitted jobs for a path. Only one is still wanted.
        self.active: set[_PendingRead] = set()
        self.in_flight: set[str] = set()
        self.retry: dict[str, int] = {}
        self.stale: set[str] = set()
        self.paused = False
        self.limit: int | None = None
        # None keeps full previews for standalone models and visible preview columns.
        self.details: tuple[int, ...] | None = None

    def forget(self, path: str) -> None:
        """Drop demand now. A submitted job still holds its slot until delivery."""
        self.waiting.pop(path, None)
        self.in_flight.discard(path)
        self.retry.pop(path, None)
        self.stale.discard(path)
        if (request := self.requests.pop(path, None)) is not None:
            request.cancel()
            request.indices.clear()

    def clear(self) -> None:
        """Cancel every read on reset or hide without blocking the GUI."""
        for request in self.requests.values():
            request.cancel()
            request.indices.clear()
        self.requests.clear()
        self.waiting.clear()
        self.in_flight.clear()
        self.retry.clear()
        self.stale.clear()

    def close(self) -> None:
        """Release all receivers when the model is destroyed."""
        self.clear()
        self.active.clear()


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
                self._reads[row.path].cancel()
                # A visible duplicate may already have a cached answer of its own.
                if not self._defer_presence:
                    continue
            self._row_changed(i, refetch=True)
        if changed and self._sort_state and self._sort_state[0] in self._METADATA_COLUMNS:
            self._sort_rows(self._rows, *self._sort_state)

    def _row_changed(self, i: int, *, refetch: bool = False, preview: bool = True) -> None:
        roles = [Qt.ItemDataRole.DecorationRole] if preview else []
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
        if row.fetched or self._queue.paused:
            return
        if index is None:
            # A caller outside data() can supply just the row object.
            found = self._row_index(row.path, row)
            if found is None:
                return
            index = self.index(found[0], self.COL_THUMB)
        demand = _Read.STAT if presence_only else _Read.PREVIEW
        if not presence_only and index.column() != self.COL_THUMB:
            demand = self._visible_read(row)
            if demand is None:
                return
        request = self._reads.get(row.path)
        if request is None:
            request = _PendingRead(self, row.path, demand)
            self._reads[row.path] = request
        # Only requested occurrences need a position. Qt also tracks them through sorts.
        if id(row) not in request.indices:
            request.indices[id(row)] = QPersistentModelIndex(index)
        if demand == _Read.STAT:
            return
        if demand > request.demand:
            self._change_read(request, demand)
        if row.path not in self._in_flight and row.path not in self._queue.waiting:
            self._start_read(request)

    def _needs_stat(self, row: _RowMeta) -> bool:
        columns = self._queue.details or ()
        return not row.stat_failed and row.missing is not True and (
            row.missing is None or (self.COL_SIZE in columns and row.size_kb is None)
            or (self.COL_MTIME in columns and row.mtime is None)
        )

    def _visible_read(self, row: _RowMeta) -> _Read | None:
        if row.fetched:
            return None
        columns = self._queue.details
        if columns is None:
            return _Read.PREVIEW
        if (self.COL_RES in columns and self._busy_column != self.COL_RES
                and not (row.width and row.height) and not row.dimensions_failed
                and not row.stat_failed and row.missing is not True):
            return _Read.DIMENSIONS
        return _Read.STAT if self._needs_stat(row) else None

    def _change_read(self, request: _PendingRead, demand: _Read) -> None:
        request.demand = demand
        if request.path in self._in_flight:
            # Let the current worker drain before submitting its replacement.
            self._stale.add(request.path)
            request.cancel()

    def _start_read(self, request: _PendingRead) -> None:
        self._queue.waiting[request.path] = request
        self._pump_reads()

    def _pump_reads(self) -> None:
        queue = self._queue
        if not queue.waiting:
            return
        # Standalone models serve explicit requests without a viewport.
        limit = queue.limit
        if limit is not None and hasattr(self._pool, "maxThreadCount"):
            limit = min(limit, max(1, self._pool.maxThreadCount()))
        while queue.waiting and (limit is None or len(queue.active) < limit):
            path, request = queue.waiting.popitem(last=False)
            if request.demand == _Read.DIMENSIONS and not any(
                    self._visible_read(row) == _Read.DIMENSIONS for row in request.rows(self)):
                request.demand = _Read.STAT
            if request.demand == _Read.STAT and not request.needs_stat(self):
                continue
            self._in_flight.add(path)
            queue.active.add(request)
            skip_stat = request.demand == _Read.DIMENSIONS and (
                self._busy_column in (self.COL_SIZE, self.COL_MTIME)
                or not any(self._needs_stat(row) for row in request.rows(self))
            )
            worker = _ThumbWorker(path, demand=request.demand, skip_stat=skip_stat)
            request.signals = worker.signals
            request.cancelled = worker.cancelled
            worker.signals.done.connect(request._receive_thumbnail)
            try:
                self._pool.start(worker)
            except RuntimeError:
                queue.active.discard(request)
                queue.forget(path)
                worker.signals.deleteLater()
                logger.exception("Could not start list read for %s", path)

    def _keep_visible_reads(self, visible: range | set[int], columns: tuple[int, ...]) -> None:
        """Retain an outstanding path when another occurrence comes into view."""
        preview = self.COL_THUMB in columns
        previous = self._queue.details
        self._queue.details = None if preview else columns
        self._previews.set_visible((self._rows[i] for i in visible) if preview else ())
        if not self._reads:
            return

        lost = {}
        for path, request in tuple(self._reads.items()):
            if request.demand == _Read.PREVIEW and previous is not None:
                # An explicit decoration request can come from outside the viewport.
                continue
            for key, index in tuple(request.indices.items()):
                i = index.row()
                if i not in visible or self._visible_read(self._rows[i]) is None:
                    del request.indices[key]
            if not request.indices:
                lost[path] = request
            elif not preview:
                demand = max(self._visible_read(row) for row in request.rows(self))
                if demand < request.demand:
                    self._change_read(request, demand)
        if not lost:
            return
        for i in visible:
            row = self._rows[i]
            if (request := lost.get(row.path)) is not None and (demand := self._visible_read(row)):
                request.indices[id(row)] = QPersistentModelIndex(self.index(i, self.COL_THUMB))
                if demand < request.demand:
                    self._change_read(request, demand)
                del lost[row.path]
        for path in lost:
            self._queue.forget(path)

    def _forget_rows(self, rows: list[_RowMeta]) -> None:
        for row in rows:
            self._previews.discard(row)
            path = row.path
            request = self._reads.get(path)
            if request is not None:
                request.indices.pop(id(row), None)
                if request.indices:
                    continue
            self._queue.forget(path)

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
        self._queue.active.discard(request)
        self._queue.waiting.pop(path, None)
        self._in_flight.discard(path)
        preview = request.demand == _Read.PREVIEW
        if path in self._stale or (preview and not ok and self._bump_retry(path)):
            # Discard stale reads without charging the transient failure budget.
            self._stale.discard(path)
            self._start_read(request)
            return
        self._reads.pop(path)
        self._retry.pop(path, None)
        missing = request.signals.missing if request.signals is not None else None
        state = self._sort_state
        key = None
        if self._busy_column is None and state and state[0] in self._METADATA_COLUMNS:
            key = self._sort_key(state[0])
        pm = self._pixmap_from_image(img) if preview else None
        signature = None
        if request.signals is not None and ok and not img.isNull():
            signature = request.signals.source_signature
        reorder = False
        for index in request.indices.values():
            if not index.isValid():
                continue
            row = self._rows[index.row()]
            previous = key(row) if key else None
            self._apply_row_meta(row, pm, w, h, size_kb, mtime, ok, missing=missing,
                                 signature=signature)
            if request.signals is not None and request.signals.stat_checked:
                row.stat_failed = missing is None
            if request.demand == _Read.DIMENSIONS:
                row.dimensions_failed = not (w and h)
            if key and key(row) != previous:
                reorder = True
        for index in request.indices.values():
            if index.isValid():
                self._row_changed(index.row(), preview=preview)
        # A synchronous observer can reset the list or issue a new sort.
        if reorder and self._sort_state is state and isValid(self):
            self._order_metadata_rows(self._rows)
