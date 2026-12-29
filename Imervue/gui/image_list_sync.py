"""Reconcile the viewer's path order with the table's independently sorted rows."""
from __future__ import annotations

from collections import defaultdict
from itertools import pairwise
from operator import gt, lt

from PySide6.QtCore import QModelIndex, Qt

from Imervue.gui.image_list_rows import _RowMeta


def _gap(previous: list[str], paths: list[str]) -> int | None:
    """Locate a single stretch of added paths in an otherwise unchanged list."""
    extra = len(paths) - len(previous)
    if extra <= 0:
        return None
    first = next((i for i, path in enumerate(previous) if path != paths[i]), len(previous))
    return first if previous[first:] == paths[first + extra:] else None


def _available_rows(rows: list[_RowMeta]) -> dict[str, list[_RowMeta]]:
    """Keep distinct occurrences in display order when popping from each list."""
    available = defaultdict(list)
    for row in reversed(rows):
        available[row.path].append(row)
    return available


def _sorted_slot(rows, path: str, key, descending: bool) -> int | None:
    """Find a unique key's sorted position, leaving ties to the stable batch sort."""
    value = key(_RowMeta(path))
    start, end = 0, len(rows)
    while start < end:
        middle = (start + end) // 2
        candidate = key(rows[middle])
        if value == candidate:
            return None
        if (candidate < value) != descending:
            start = middle + 1
        else:
            end = middle
    return start


class ImageListSyncMixin:
    """Update a visible table without invalidating the surviving rows."""

    def sync_paths(self, paths: list[str], metadata_index, column: int,
                   order: Qt.SortOrder) -> None:
        """Match each occurrence of a path to its existing row and preserve its lazy reads."""
        state = (column, order) if column >= 0 else None
        if metadata_index is not self._metadata_index:
            self._metadata_index = metadata_index
            self.set_paths(paths)
            self.sort(column, order)
            return

        same_sort = self._sort_state == state
        static = column in (-1, self.COL_NAME, self.COL_THUMB, self.COL_TYPE)
        if same_sort and paths == self._source_paths:
            if not static and column not in self._METADATA_COLUMNS:
                values = map(self._sort_key(column), self._rows)
                out_of_order = lt if order == Qt.SortOrder.DescendingOrder else gt
                if any(out_of_order(a, b) for a, b in pairwise(values)):
                    self.sort(column, order)
            return
        if same_sort and static and self._insert_gap(paths, column, order):
            return
        if same_sort and self._busy_column is not None and self._append_pending(paths):
            return

        self._reconcile(paths, column, order)

    def _append_pending(self, paths: list[str]) -> bool:
        first = len(self._source_paths)
        if len(paths) <= first or paths[:first] != self._source_paths:
            return False
        pending = self._metadata_sort
        if pending.rows is self._rows:
            # A header click starts from display order. Restore source order for
            # ties once, then keep appending without rebuilding the prefix.
            if [row.path for row in self._rows] == self._source_paths:
                pending.rows = self._rows.copy()
            else:
                available = _available_rows(self._rows)
                pending.rows = [available[path].pop() for path in self._source_paths]
        tail = paths[first:]
        added = [self._row_for_path(path) for path in tail]
        pending.rows.extend(added)
        self._source_paths.extend(tail)
        self._insert_rows(first, added)
        return True

    def _insert_gap(self, paths, column, order) -> bool:
        count = len(paths) - len(self._source_paths)
        if column >= 0 and count != 1:
            return False
        first = _gap(self._source_paths, paths)
        if first is None:
            return False
        position = first
        if column >= 0:
            position = _sorted_slot(self._rows, paths[first], self._sort_key(column),
                                    order == Qt.SortOrder.DescendingOrder)
            if position is None:
                return False
        added = [self._row_for_path(p) for p in paths[first:first + count]]
        self._source_paths = paths.copy()
        self._insert_rows(position, added)
        return True

    def _insert_rows(self, position: int, added: list[_RowMeta]) -> None:
        self.beginInsertRows(QModelIndex(), position, position + len(added) - 1)
        self._rows[position:position] = added
        self.endInsertRows()

    def _reconcile(self, paths, column, order) -> None:
        available = _available_rows(self._rows)
        if available and paths and available.keys().isdisjoint(paths):
            self.set_paths(paths)
            self.sort(column, order)
            return

        rows, added = [], []
        for path in paths:
            existing = available.get(path)
            if existing:
                rows.append(existing.pop())
            else:
                row = self._row_for_path(path)
                added.append(row)
                rows.append(row)
        self._source_paths = paths.copy()
        dropped = {id(row) for group in available.values() for row in group}
        if dropped:
            self._remove_rows([i for i, row in enumerate(self._rows) if id(row) in dropped])
        # Interleaved inserts would repeatedly shift the tail of the same large list.
        if added:
            self._insert_rows(len(self._rows), added)
        self._sort_rows(rows, column, order)
