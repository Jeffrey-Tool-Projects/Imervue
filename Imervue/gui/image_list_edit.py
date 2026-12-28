"""Apply list edit shortcuts while retaining selection after rebuilds."""

from __future__ import annotations
from PySide6.QtCore import QEvent, QItemSelectionModel, Qt

from Imervue.gui.image_list_values import LIST_MARK_ACTIONS


class ImageListEditMixin:
    """Apply list edit shortcuts while retaining selection after rebuilds."""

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
        if action in LIST_MARK_ACTIONS and self.selected_paths():
            window.mark_list_selection(action, self.selected_paths())
        elif action == "undo":
            window.undo_from_list()
        elif action == "delete" and self.selected_paths():
            row = min(index.row() for index in self.selectionModel().selectedRows())
            window.delete_list_selection(self.selected_paths())
            if self._model.rowCount():
                target = self._model.index(min(row, self._model.rowCount() - 1), 0)
                flags = QItemSelectionModel.SelectionFlag
                self.selectionModel().setCurrentIndex(target, flags.ClearAndSelect | flags.Rows)
        else:
            return False
        event.accept()
        return True
