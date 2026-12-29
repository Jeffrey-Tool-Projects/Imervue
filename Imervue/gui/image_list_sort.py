"""Sort list rows, collecting missing file metadata off the GUI thread."""

from __future__ import annotations

from dataclasses import dataclass
from math import inf
from operator import gt, lt
from pathlib import Path
from threading import Event

from PySide6.QtCore import QModelIndex, Qt, Slot

from Imervue.gui.image_list_rows import _RowMeta
from Imervue.gui.image_list_sort_worker import _SortValues, _SortWorker
from Imervue.gui.image_list_values import _rating_for, logger
from Imervue.system.natural_sort import natural_key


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


def _uncached_paths(rows: list[_RowMeta], key) -> tuple[str, ...]:
    """Collect each file once, reusing facts from an already loaded occurrence."""
    missing = dict.fromkeys(
        row.path for row in rows if row.missing is not True and key(row) is None
    )
    if not missing or len(missing) == len(rows):
        return tuple(missing)
    known = {row.path: row for row in rows if row.path in missing and key(row) is not None}
    if known:
        for row in rows:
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
        def _color_key(r):
            from Imervue.user_settings.color_labels import get_color_label, COLORS

            c = get_color_label(r.path)
            if c is None:
                return (1, "")  # Unlabelled sorts after labelled
            try:
                return (0, COLORS.index(c))
            except ValueError:
                return (1, c)

        key_funcs = {
            self.COL_NAME: lambda r: natural_key(Path(r.path).name),
            self.COL_RES: lambda r: r.width * r.height if r.width and r.height else None,
            self.COL_SIZE: lambda r: r.size_kb,
            self.COL_TYPE: lambda r: Path(r.path).suffix.lower(),
            self.COL_MTIME: lambda r: r.mtime,
            self.COL_THUMB: lambda r: natural_key(Path(r.path).name),
            self.COL_LABEL: _color_key,
            self.COL_RATING: lambda r: _rating_for(r.path),
        }
        return key_funcs.get(column, key_funcs[self.COL_NAME])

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

    def _start_metadata_sort(self) -> None:
        pending = self._metadata_sort
        if pending.paused or pending.rows is None:
            return
        column, _ = self._sort_state
        paths = _uncached_paths(pending.rows, self._sort_key(column))
        if not paths:
            self._order_metadata_rows(pending.rows)
            return
        if pending.worker is not None:
            return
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
            self._order_metadata_rows(pending.rows)
            if self._rows:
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

    def _apply_layout(self, rows) -> None:
        if all(a is b for a, b in zip(self._rows, rows, strict=True)):
            return
        self.layoutAboutToBeChanged.emit()
        old_indexes = self.persistentIndexList()
        rows_before = self._rows
        self._rows = rows
        # Remap persistent indexes (selection / current) to their rows' new
        # positions — without this the layoutChanged contract leaves them mapped
        # to the old rows, so after a header sort the selection points at the
        # wrong image. Rows keep their identity, so track by object id.
        new_row_of = {id(r): i for i, r in enumerate(self._rows)}
        from_indexes, to_indexes = [], []
        for idx in old_indexes:
            if not idx.isValid() or not 0 <= idx.row() < len(rows_before):
                continue
            from_indexes.append(idx)
            to_indexes.append(self.index(new_row_of[id(rows_before[idx.row()])], idx.column()))
        self.changePersistentIndexList(from_indexes, to_indexes)
        self.layoutChanged.emit()
