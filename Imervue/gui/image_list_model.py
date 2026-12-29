"""Qt table identity, reset operations, and image-path access."""

from __future__ import annotations
from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QThreadPool,
)

from Imervue.gui.image_list_fetch import ImageListFetchMixin, _ReadQueue
from Imervue.gui.image_list_rows import ImageListRowsMixin, _PreviewCache, _RowMeta
from Imervue.gui.image_list_display import ImageListDisplayMixin
from Imervue.gui.image_list_cells import ImageListCellsMixin
from Imervue.gui.image_list_sort import ImageListSortMixin, _MetadataSort
from Imervue.gui.image_list_sync import ImageListSyncMixin

_MAX_REMOVE_RUNS = 16


def _runs(rows: list[int]) -> list[tuple[int, int]]:
    """Ascending *rows* grouped into ``(first, last)`` runs of consecutive numbers."""
    runs: list[tuple[int, int]] = []
    for row in rows:
        if runs and row == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], row)
        else:
            runs.append((row, row))
    return runs


class ImageListModel(
    ImageListFetchMixin,
    ImageListRowsMixin,
    ImageListDisplayMixin,
    ImageListCellsMixin,
    ImageListSortMixin,
    ImageListSyncMixin,
    QAbstractTableModel,
):
    """Table model over a list of image paths.

    Metadata (thumbnail / dimensions / size / mtime) is loaded lazily via
    a thread pool; rows that haven't been fetched yet render with
    placeholder values and re-emit ``dataChanged`` when loading completes.
    """

    COL_THUMB = 0
    COL_LABEL = 1
    COL_RATING = 2
    COL_NAME = 3
    COL_RES = 4
    COL_SIZE = 5
    COL_TYPE = 6
    COL_MTIME = 7
    COL_COUNT = 8
    _METADATA_COLUMNS = (COL_RES, COL_SIZE, COL_MTIME)

    def __init__(self, paths: list[str] | None = None, metadata_index=None, *,
                 defer_presence: bool = False):
        super().__init__()
        self._metadata_index = metadata_index
        self._defer_presence = defer_presence
        self._source_paths = list(paths or ())
        self._sort_state = None
        self._metadata_sort = _MetadataSort()
        self.destroyed.connect(lambda *_args, sort=self._metadata_sort: sort.close())
        self._rows: list[_RowMeta] = [self._row_for_path(p) for p in self._source_paths]
        self._previews = _PreviewCache()
        self.destroyed.connect(lambda *_args, previews=self._previews: previews.clear())
        self._pool = QThreadPool.globalInstance()
        self._queue = _ReadQueue()
        self._reads = self._queue.requests
        # Drop the receivers even when Python keeps the deleted model wrapper alive.
        self.destroyed.connect(lambda *_args, queue=self._queue: queue.close())
        self._in_flight = self._queue.in_flight
        # path -> transient fetch-failure retry count (see _MAX_THUMB_RETRIES)
        self._retry = self._queue.retry
        # In-flight reads that began before the file changed on disk (see refetch)
        self._stale = self._queue.stale

    # --- QAbstractItemModel API ---
    def rowCount(self, parent: QModelIndex | None = None) -> int:
        if parent is None:
            parent = QModelIndex()
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex | None = None) -> int:
        if parent is None:
            parent = QModelIndex()
        return 0 if parent.isValid() else self.COL_COUNT

    # --- Public helpers ---
    def set_paths(self, paths: list[str], metadata_index=None) -> None:
        """Reload all rows and forget outstanding thumbnail reads."""
        if metadata_index is not None:
            self._metadata_index = metadata_index
        self.beginResetModel()
        self.sort(-1)
        self._queue.clear()
        self._previews.clear()
        self._source_paths = list(paths)
        self._rows = [self._row_for_path(p) for p in self._source_paths]
        self.endResetModel()

    def remove_paths(self, paths) -> None:
        """Remove matching rows in place, keeping the other rows and their loaded data."""
        doomed = set(paths)
        rows = [row for row, meta in enumerate(self._rows) if meta.path in doomed]
        self._source_paths = [p for p in self._source_paths if p not in doomed]
        self._remove_rows(rows)
        if rows and self._busy_column is not None:
            self._sort_rows(self._rows, *self._sort_state)

    def _remove_rows(self, rows: list[int]) -> None:
        runs = _runs(rows)
        if len(runs) > _MAX_REMOVE_RUNS:
            # Thousands of scattered deletes would shift the same rows over and over.
            doomed = set(rows)
            kept = [row for i, row in enumerate(self._rows) if i not in doomed]
            self._apply_layout(kept + [self._rows[i] for i in rows])
            runs = [(len(kept), len(self._rows) - 1)]
        for first, last in reversed(runs):
            self.beginRemoveRows(QModelIndex(), first, last)
            self._forget_rows(self._rows[first:last + 1])
            del self._rows[first:last + 1]
            self.endRemoveRows()

    def path_at(self, row: int) -> str | None:
        if 0 <= row < len(self._rows):
            return self._rows[row].path
        return None

    def index_for_path(self, path: str, current: QModelIndex) -> QModelIndex:
        """Find a photo in display order, keeping the current column and duplicate occurrence."""
        if self.path_at(current.row()) == path:
            return current
        found = self._row_index(path)
        if found is None:
            return QModelIndex()
        column = current.column() if current.isValid() else self.COL_NAME
        return self.index(found[0], column)

    def is_missing_at(self, row: int) -> bool:
        if 0 <= row < len(self._rows):
            return self._rows[row].is_missing()
        return False

    # --- Lazy loading ---
