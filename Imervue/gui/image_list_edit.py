"""Apply list edit shortcuts while retaining selection after rebuilds."""

from __future__ import annotations
from PySide6.QtCore import QEvent, QItemSelectionModel, QModelIndex, QPersistentModelIndex, Qt

from Imervue.gpu_image_view.review_advance import advance_enabled, mark_applied
from Imervue.gui.image_list_values import LIST_MARK_ACTIONS


class ImageListEditMixin:
    """Apply list edit shortcuts while retaining selection after rebuilds."""

    _marking = False

    def _selected_paths_and_anchor(self) -> tuple[list[str], int]:
        """Read the selection once, keeping the first selected row for Delete."""
        selection = self.selectionModel()
        spans = selection.selection()
        if all(span.width() == self._model.COL_COUNT for span in spans):
            # Select All is a single range. Avoid building a Qt index for each row.
            rows = [
                row for span in sorted(spans, key=lambda span: span.top())
                for row in range(span.top(), span.bottom() + 1)
            ]
        else:
            # Several partial ranges can together cover one complete row.
            rows = sorted(index.row() for index in selection.selectedRows())
        paths = [path for row in rows if (path := self._model.path_at(row))]
        return paths, rows[0] if rows else -1

    def event(self, event: QEvent) -> bool:
        """Catch repeated Tab edits before QTableView rebuilds the press without its repeat flag."""
        if (event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
                and event.isAutoRepeat() and self._main_window is not None):
            from Imervue.gpu_image_view.key_input_handler import (
                consume_edit_repeat,
                shortcut_action,
            )
            if consume_edit_repeat(event, shortcut_action(event)):
                return True
        return super().event(event)

    def _handle_edit_key(self, event) -> bool:
        """Delete, Undo, ratings, favourite, cull flags and colours act on the list as on the wall.

        Delete removes the selected rows (undoable, sent to the Recycle Bin
        later) and puts the cursor on the row that takes their place.
        """
        from Imervue.gpu_image_view.key_input_handler import consume_edit_repeat, shortcut_action

        window = self._main_window
        if window is None:
            return False
        if event.key() == Qt.Key.Key_Escape and not event.modifiers():
            window.escape_from_list()
            event.accept()
            return True
        action = shortcut_action(event)
        if consume_edit_repeat(event, action):
            return True
        if action == "undo":
            window.undo_from_list()
        elif action == "delete" or action in LIST_MARK_ACTIONS:
            paths, row = self._selected_paths_and_anchor()
            if not paths:
                return False
            if action == "delete":
                window.delete_list_selection(paths)
                if self._model.rowCount():
                    self._select_row_at(self._model.index(min(row, self._model.rowCount() - 1), 0))
            else:
                self._mark_rows(action, paths, row)
        else:
            return False
        event.accept()
        return True

    def _mark_rows(self, action: str, paths: list[str], row: int, *, keyboard: bool = True) -> None:
        """Resolve keyboard advance in the old order before moving any marked rows."""
        current = self.currentIndex()
        marked = QPersistentModelIndex(self._model.index(row, 0))
        following = None
        if keyboard and len(paths) == 1 and current.row() == row and advance_enabled(action):
            following = QPersistentModelIndex(self._next_visible_index())
        nested = self._marking
        self._marking = True
        try:
            self._main_window.mark_list_selection(action, paths)
            if (following is not None and following.isValid() and following.row() > current.row()
                    and self.currentIndex() == current and self.selected_paths() == paths
                    and mark_applied(action, paths[0]) and self._next_visible_index() == following):
                self._select_row_at(QModelIndex(following))
        finally:
            self._marking = nested
        # During a nested command the outer edit may still be out of order.
        source = marked.row() if len(paths) == 1 and not nested else None
        if self._model.reorder_marked(action, source):
            self.scrollTo(self.currentIndex())

    def _next_visible_index(self) -> QModelIndex:
        return self.moveCursor(self.CursorAction.MoveDown, Qt.KeyboardModifier.NoModifier)

    def _select_row_at(self, index: QModelIndex) -> None:
        flags = QItemSelectionModel.SelectionFlag
        self.selectionModel().setCurrentIndex(index, flags.ClearAndSelect | flags.Rows)
        self.scrollTo(index)
