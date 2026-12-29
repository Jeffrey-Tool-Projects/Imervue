"""Sort list rows, collecting missing file metadata off the GUI thread."""

from __future__ import annotations

from dataclasses import dataclass
from math import inf
from operator import gt, lt
from os import altsep, sep
from pathlib import Path
from threading import Event

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt, Slot

from Imervue.gui.image_list_rows import _RowMeta
from Imervue.gui.image_list_sort_worker import _SortValues, _SortWorker
from Imervue.gui.image_list_values import _rating_for, _ratings, logger
from Imervue.system.natural_sort import natural_key
from Imervue.user_settings.color_labels import COLORS, _store as _color_store

_LAYOUT_SIGNAL = ("QList<QPersistentModelIndex>", QAbstractItemModel.LayoutChangeHint)
_VERTICAL_SORT = QAbstractItemModel.LayoutChangeHint.VerticalSortHint


def _file_name(path: str) -> str:
    """Use Path for drive-relative paths, UNC roots and directory components."""
    normalized = path.replace(altsep, sep) if altsep else path
    name = normalized.rpartition(sep)[2]
    if not name or name == "." or (altsep and (":" in name or normalized.startswith(sep * 2))):
        return Path(path).name
    return name


def _file_type(row: _RowMeta) -> str:
    name = _file_name(row.path)
    # Path's treatment of leading and trailing dots varies by Python version.
    if name.startswith(".") or name.endswith("."):
        return Path(row.path).suffix.lower()
    dot = name.rfind(".")
    return name[dot:].lower() if dot >= 0 else ""


def _color_rank(color: str | None) -> tuple[int, int | str]:
    if color is None:
        return (1, "")
    try:
        return (0, COLORS.index(color))
    except ValueError:
        return (1, color)


def _marked_position(rows: list[_RowMeta], source: int, key, descending: bool) -> int:
    """Search the ordered rows excluding source. Earlier ties stay ahead of it."""
    value = key(rows[source])
    before = gt if descending else lt
    low, high = 0, len(rows) - 1
    while low < high:
        middle = (low + high) // 2
        index = middle if middle < source else middle + 1
        other = key(rows[index])
        if before(other, value) or (other == value and index < source):
            low = middle + 1
        else:
            high = middle
    return low


def _uncached_paths(rows: list[_RowMeta], key, completed: int = 0) -> tuple[str, ...]:
    """Collect each file once, reusing facts from an already loaded occurrence."""
    batch = rows[completed:] if completed else rows
    missing = dict.fromkeys(
        row.path for row in batch if row.missing is not True and key(row) is None
    )
    if not missing or len(missing) == len(rows):
        return tuple(missing)
    # A completed occurrence also settles an unreadable file for this scan.
    known = {row.path: row for i, row in enumerate(rows)
             if row.path in missing and (i < completed or key(row) is not None)}
    if known:
        for row in batch:
            if (source := known.get(row.path)) is not None:
                row.merge_values(source)
                missing.pop(row.path, None)
    return tuple(missing)


@dataclass(slots=True)
class _MetadataSort:
    """Only the GUI owns rows. Keep one worker alive until its queued result arrives."""

    rows: list[_RowMeta] | None = None
    worker: _SortWorker | None = None
    paused: bool = False
    batch_end: int = 0

    def cancel(self) -> None:
        """Let the worker drain without waiting for a blocked file read."""
        if self.worker is not None:
            self.worker.cancelled.set()

    def close(self) -> None:
        """Release references even if the deleted model's Python wrapper survives."""
        self.cancel()
        self.worker = self.rows = None


class ImageListSortMixin:
    """Sort cached rows and preserve persistent selection identity."""

    def _sort_key(self, column: int):
        if column == self.COL_LABEL:
            labels = None

            def label_key(row):
                nonlocal labels
                if not row.path:
                    return _color_rank(None)
                if labels is None:
                    labels = _color_store()
                return _color_rank(labels.get(row.path))

            return label_key
        if column == self.COL_RATING:
            ratings = _ratings()
            return lambda r: _rating_for(r.path, ratings)

        if column == self.COL_RES:
            return lambda r: r.width * r.height if r.width and r.height else None
        if column == self.COL_SIZE:
            return lambda r: r.size_kb
        if column == self.COL_TYPE:
            return _file_type
        if column == self.COL_MTIME:
            return lambda r: r.mtime
        return lambda r: natural_key(_file_name(r.path))

    @property
    def _busy_column(self) -> int | None:
        return self._sort_state[0] if self._metadata_sort.rows is not None else None

    def _update_sort_header(self, previous: int | None) -> None:
        current = self._busy_column
        if current != previous:
            for column in (previous, current):
                if column is not None:
                    self.headerDataChanged.emit(Qt.Orientation.Horizontal, column, column)

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        """Order all rows using the latest direction, even while collecting sort keys."""
        if column == self._busy_column:
            self._sort_state = column, order
            return
        self._sort_rows(self._rows, column, order)

    def reorder_marked(self, action: str, row: int | None) -> bool:
        """Restore rating or label order for one row, or all rows for a batch."""
        if self._sort_state is None or row == -1:
            return False
        column, order = self._sort_state
        if not ((column == self.COL_RATING and action.startswith("rate_"))
                or (column == self.COL_LABEL and action.startswith("label_"))):
            return False
        if row is None or self._source_paths.count(self._rows[row].path) > 1:
            self.sort(column, order)
            return True
        destination = _marked_position(self._rows, row, self._sort_key(column),
                                       order == Qt.SortOrder.DescendingOrder)
        if destination == row:
            return False
        root = QModelIndex()
        # Qt takes the insertion boundary in the old order, before removing the row.
        boundary = destination + 1 if destination > row else destination
        if not self.beginMoveRows(root, row, row, root, boundary):
            return False
        self._rows.insert(destination, self._rows.pop(row))
        self.endMoveRows()
        return True

    def _sort_rows(self, rows: list[_RowMeta], column: int, order: Qt.SortOrder) -> None:
        previous = self._busy_column
        pending = self._metadata_sort
        pending.cancel()
        pending.rows = None
        self._sort_state = (column, order) if column >= 0 else None
        if column in self._METADATA_COLUMNS:
            pending.rows = rows
            self._start_metadata_sort()
        elif column >= 0:
            self._apply_layout(sorted(rows, key=self._sort_key(column),
                                      reverse=order == Qt.SortOrder.DescendingOrder))
        elif rows is not self._rows:
            self._apply_layout(rows)
        self._update_sort_header(previous)

    def _start_metadata_sort(self, completed: int = 0) -> None:
        pending = self._metadata_sort
        if pending.paused or pending.rows is None:
            return
        column, _ = self._sort_state
        paths = _uncached_paths(pending.rows, self._sort_key(column), completed)
        if not paths:
            self._order_metadata_rows(pending.rows)
            return
        if pending.worker is not None:
            return
        pending.batch_end = len(pending.rows)
        worker = pending.worker = _SortWorker(paths, resolution=column == self.COL_RES)
        worker.signals.done.connect(self._on_sort_values)
        try:
            self._pool.start(worker)
        except RuntimeError:
            pending.close()
            worker.signals.deleteLater()
            logger.exception("Could not start list metadata sort")

    @Slot(object, object)
    def _on_sort_values(self, token: Event, values: tuple[_SortValues, ...]) -> None:
        pending = self._metadata_sort
        if pending.worker is None or token is not pending.worker.cancelled:
            return
        pending.worker = None
        previous = self._busy_column
        if token.is_set():
            self._start_metadata_sort()
        elif pending.rows is not None:
            by_path = {value.path: value for value in values}
            for row in pending.rows:
                if (value := by_path.get(row.path)) is not None:
                    row.merge_values(value)
                    # The next paint must not repeat an unsuccessful scan.
                    if previous == self.COL_RES:
                        row.dimensions_failed = not (row.width and row.height)
                    else:
                        row.stat_failed = row.size_kb is None and row.missing is not True
            if pending.batch_end < len(pending.rows):
                self._start_metadata_sort(pending.batch_end)
            else:
                self._order_metadata_rows(pending.rows)
            if pending.rows is None and self._rows:
                last = self.index(len(self._rows) - 1, self.COL_COUNT - 1)
                self.dataChanged.emit(self.index(0, 0), last)
        self._update_sort_header(previous)

    def _order_metadata_rows(self, rows: list[_RowMeta]) -> None:
        column, order = self._sort_state
        key = self._sort_key(column)
        direction = -1 if order == Qt.SortOrder.DescendingOrder else 1

        def numeric(row):
            value = key(row)
            return inf if value is None else direction * value

        self._metadata_sort.rows = None
        self._apply_layout(sorted(rows, key=numeric))

    def _pause_metadata_sort(self, paused: bool) -> None:
        pending = self._metadata_sort
        if paused == pending.paused:
            return
        pending.paused = paused
        if paused:
            pending.cancel()
        elif pending.rows is not None:
            previous = self._busy_column
            self._start_metadata_sort()
            self._update_sort_header(previous)

    def _apply_layout(self, rows: list[_RowMeta]) -> None:
        if all(a is b for a, b in zip(self._rows, rows, strict=True)):
            return
        # Qt can track a selected span by row when the columns stay fixed.
        self.layoutAboutToBeChanged[_LAYOUT_SIGNAL].emit([], _VERTICAL_SORT)
        old_indexes = self.persistentIndexList()
        rows_before = self._rows
        self._rows = rows
        if old_indexes:
            # Duplicate paths have distinct row objects. This permutation preserves
            # all columns, so the remapped positions are already valid table cells.
            new_row_of = {id(r): i for i, r in enumerate(rows)}
            from_indexes, to_indexes = [], []
            for idx in old_indexes:
                row = idx.row()
                if not idx.isValid() or not 0 <= row < len(rows_before):
                    continue
                target = new_row_of[id(rows_before[row])]
                if target != row:
                    from_indexes.append(idx)
                    to_indexes.append(self.createIndex(target, idx.column()))
            self.changePersistentIndexList(from_indexes, to_indexes)
        self.layoutChanged[_LAYOUT_SIGNAL].emit([], _VERTICAL_SORT)
