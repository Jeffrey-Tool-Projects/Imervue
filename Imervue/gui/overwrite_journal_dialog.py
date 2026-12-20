"""File > Restore Overwritten Files…: put back a photo Imervue wrote over.

Lists the copies :mod:`Imervue.system.overwrite_journal` kept before each
in-place write — newest first, with the time, the file, what changed it and
its folder — and restores, shows or forgets the selected one. A restore keeps
the current file first, so it can be undone from the same list.
"""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from Imervue.gui.muted_text import hint_style
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system import overwrite_journal

# English names of what wrote over the file, by journal operation.
_OPERATION_NAMES = {
    overwrite_journal.OP_EDIT: "Edit saved over the original",
    overwrite_journal.OP_METADATA: "Metadata changed",
    overwrite_journal.OP_STRIP: "Metadata stripped",
    overwrite_journal.OP_ROTATE: "Rotated",
    overwrite_journal.OP_RESTORE: "Before a restore",
}


def operation_name(operation: str) -> str:
    """The translated name of a journal operation; the key itself when unknown."""
    lang = language_wrapper.language_word_dict
    return lang.get(f"journal_op_{operation}", _OPERATION_NAMES.get(operation, operation))


def entry_row(entry: overwrite_journal.JournalEntry) -> list[str]:
    """The list's columns for *entry*: when, file, change, folder."""
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(entry.time))
    path = Path(entry.path)
    return [when, path.name, operation_name(entry.operation), str(path.parent)]


class OverwriteJournalDialog(QDialog):
    """The kept copies, and Restore / Show in Folder / Forget for the selected one."""

    restored = Signal(str)   # the photo's path, once its copy is back in place

    def __init__(self, parent=None):
        super().__init__(parent)
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("journal_title", "Restore Overwritten Files"))
        self.resize(760, 420)
        layout = QVBoxLayout(self)
        hint = QLabel(lang.get(
            "journal_hint",
            "Imervue keeps a copy of a photo before it writes over it. Restore puts the "
            "copy back; the photo as it is now is kept, so a restore can be undone too."))
        hint.setWordWrap(True)
        hint.setStyleSheet(hint_style())
        layout.addWidget(hint)
        self._list = QTreeWidget()
        self._list.setHeaderLabels([
            lang.get("journal_col_when", "When"), lang.get("journal_col_file", "File"),
            lang.get("journal_col_change", "Change"), lang.get("journal_col_folder", "Folder")])
        self._list.setRootIsDecorated(False)
        self._list.itemSelectionChanged.connect(self._sync_buttons)
        layout.addWidget(self._list, stretch=1)
        self._empty = QLabel(lang.get("journal_empty", "Nothing has been written over yet."))
        self._empty.setStyleSheet(hint_style())
        layout.addWidget(self._empty)
        layout.addLayout(self._build_buttons(lang))
        self.refresh()

    def _build_buttons(self, lang: dict) -> QHBoxLayout:
        row = QHBoxLayout()
        self._restore = QPushButton(lang.get("journal_restore", "Restore"))
        self._restore.clicked.connect(self.restore_selected)
        self._reveal = QPushButton(lang.get("journal_show", "Show in Folder"))
        self._reveal.clicked.connect(self._reveal_selected)
        self._forget = QPushButton(lang.get("journal_forget", "Forget"))
        self._forget.clicked.connect(self.forget_selected)
        for button in (self._restore, self._reveal, self._forget):
            row.addWidget(button)
        row.addStretch(1)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        row.addWidget(close)
        return row

    def refresh(self) -> None:
        """Re-read the journal into the list."""
        self._list.clear()
        for entry in overwrite_journal.list_entries():
            item = QTreeWidgetItem(entry_row(entry))
            item.setData(0, Qt.ItemDataRole.UserRole, entry.entry_id)
            item.setToolTip(1, entry.path)
            self._list.addTopLevelItem(item)
        if self._list.topLevelItemCount():
            self._list.setCurrentItem(self._list.topLevelItem(0))
        for column in range(3):
            self._list.resizeColumnToContents(column)
        self._empty.setVisible(self._list.topLevelItemCount() == 0)
        self._sync_buttons()

    def _selected(self) -> tuple[str, str] | None:
        item = self._list.currentItem()
        if item is None or not item.isSelected():
            return None
        return str(item.data(0, Qt.ItemDataRole.UserRole)), item.toolTip(1)

    def _sync_buttons(self) -> None:
        chosen = self._selected() is not None
        for button in (self._restore, self._reveal, self._forget):
            button.setEnabled(chosen)

    def restore_selected(self) -> bool:
        """Put the selected copy back; True on success."""
        chosen = self._selected()
        if chosen is None or not overwrite_journal.restore_entry(chosen[0]):
            return False
        self.refresh()
        self.restored.emit(chosen[1])
        return True

    def forget_selected(self) -> bool:
        """Delete the selected copy; True when one was deleted."""
        chosen = self._selected()
        if chosen is None or not overwrite_journal.forget_entry(chosen[0]):
            return False
        self.refresh()
        return True

    def _reveal_selected(self) -> None:  # pragma: no cover - opens the file manager
        chosen = self._selected()
        if chosen is not None:
            from Imervue.system.file_manager import reveal_in_file_manager
            reveal_in_file_manager(chosen[1])


def open_overwrite_journal(ui) -> OverwriteJournalDialog:
    """Show the list (one at a time); a restored photo the viewer is showing is reloaded."""
    from Imervue.gui.modeless import show_modeless

    def reload_if_shown(path: str) -> None:
        viewer = getattr(ui, "viewer", None)
        reload_hook = getattr(viewer, "reload_current_image_with_recipe", None)
        if callable(reload_hook):
            reload_hook()
        toast = getattr(ui, "toast", None)
        if toast is not None:
            toast.success(language_wrapper.language_word_dict.get(
                "journal_restored", "Restored {name}").format(name=Path(path).name))

    def build() -> OverwriteJournalDialog:
        dialog = OverwriteJournalDialog(ui)
        dialog.restored.connect(reload_if_shown)
        return dialog

    return show_modeless(ui, "overwrite_journal", build)
