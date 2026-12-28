"""Row builders and path pickers shared by the batch, folder and tool dialogs.

Each row builder returns the layout plus the widgets the caller keeps a handle
on; its Browse button only calls the caller's slot, which typically opens the
file dialog through ``save_path_into`` / ``open_path_into``. Visibility and
persistence stay with the caller.
"""
from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from Imervue.gui.file_filters import image_filter
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.file_transfer import is_same_file

def image_save_filter() -> str:
    """Save-dialog filter shared by the single-image tool dialogs that write PNG / JPEG / TIFF."""
    return image_filter(("png", "jpg", "tif"))


def path_browse_row(
    on_browse: Callable[[], None], *, browse_text: str | None = None,
) -> tuple[QHBoxLayout, QLineEdit, QPushButton]:
    """Build ``stretching path edit | Browse…`` and return the row, edit and button.

    The Browse button calls ``on_browse``; ``browse_text`` overrides its
    default translated "Browse..." label.
    """
    if browse_text is None:
        browse_text = language_wrapper.language_word_dict.get("batch_convert_browse", "Browse...")
    row = QHBoxLayout()
    edit = QLineEdit()
    row.addWidget(edit, 1)
    browse = QPushButton(browse_text)
    browse.clicked.connect(on_browse)
    row.addWidget(browse)
    return row, edit, browse


def folder_picker_row(
    label: str, on_browse: Callable[[], None], *, browse_text: str | None = None,
) -> tuple[QHBoxLayout, QLineEdit]:
    """Build ``label | stretching path edit | Browse…`` and return the row and its edit.

    The Browse button calls ``on_browse``; the caller owns the file dialog and
    decides what to write into the edit. ``browse_text`` overrides the button's
    default translated "Browse..." label.
    """
    row, edit, _browse = path_browse_row(on_browse, browse_text=browse_text)
    row.insertWidget(0, QLabel(label))
    return row, edit


def save_path_into(
    parent: QWidget, edit: QLineEdit, title: str, file_filter: str,
    *, start: str | None = None,
) -> str | None:
    """Ask for a save path; a picked path replaces ``edit``'s text and is returned.

    The dialog starts at ``start`` when given, else at the edit's current text.
    It asks before picking an existing file. Returns None when cancelled.
    """
    directory = edit.text() if start is None else start
    path, _ = QFileDialog.getSaveFileName(parent, title, directory, file_filter)
    if not path:
        return None
    edit.setText(path)
    return path


def confirm(parent: QWidget | None, title: str, text: str) -> bool:
    """Ask Yes / No before something that can't be undone; True only for Yes.

    No is the default button. Left to itself Qt makes Yes the default, so a
    stray Enter deleted files, tags or bookmarks.
    """
    no = QMessageBox.StandardButton.No
    answer = QMessageBox.question(parent, title, text, QMessageBox.StandardButton.Yes | no, no)
    return answer == QMessageBox.StandardButton.Yes


# user_setting_dict key: the confirmations the user ticked "Don't ask again" on.
SKIPPED_CONFIRMATIONS_KEY = "skipped_confirmations"


def confirmation_skipped(key: str) -> bool:
    """Whether the user chose "Don't ask again" for the confirmation named *key*."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    skipped = user_setting_dict.get(SKIPPED_CONFIRMATIONS_KEY)
    return isinstance(skipped, list) and key in skipped


def reset_skipped_confirmations() -> int:
    """Ask every "Don't ask again" confirmation again; return how many were skipped."""
    from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
    skipped = user_setting_dict.get(SKIPPED_CONFIRMATIONS_KEY)
    count = len(skipped) if isinstance(skipped, list) else 0
    user_setting_dict[SKIPPED_CONFIRMATIONS_KEY] = []
    schedule_save()
    return count


def _remember_skip(key: str) -> None:
    from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
    skipped = user_setting_dict.get(SKIPPED_CONFIRMATIONS_KEY)
    skipped = list(skipped) if isinstance(skipped, list) else []
    if key not in skipped:
        skipped.append(key)
    user_setting_dict[SKIPPED_CONFIRMATIONS_KEY] = skipped
    schedule_save()


def show_dont_ask_again_question(
    parent: QWidget | None, title: str, text: str,
) -> tuple[bool, bool]:
    """Show the Yes / No question (No is the default); return ``(yes, dont_ask_again)``."""
    box = QMessageBox(QMessageBox.Icon.Question, title, text,
                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, parent)
    box.setDefaultButton(QMessageBox.StandardButton.No)
    remember = QCheckBox(language_wrapper.language_word_dict.get(
        "confirm_dont_ask_again", "Don't ask again"))
    box.setCheckBox(remember)
    answer = box.exec() == QMessageBox.StandardButton.Yes
    ticked = remember.isChecked()
    box.deleteLater()
    return answer, ticked


# The question confirm_once shows; the test suite replaces it so nothing blocks on the modal.
_ask_with_dont_ask_again = show_dont_ask_again_question


def confirm_once(parent: QWidget | None, key: str, title: str, text: str) -> bool:
    """Ask Yes / No (No is the default) with a "Don't ask again" box; True for Yes.

    Once the user answers Yes with the box ticked, the confirmation named *key*
    is skipped and answers Yes until Preferences asks every one again. A No
    never remembers the box: it would turn the action off for good.
    """
    if confirmation_skipped(key):
        return True
    answer, ticked = _ask_with_dont_ask_again(parent, title, text)
    if answer and ticked:
        _remember_skip(key)
    return answer


class _ConfirmationWarning(QLabel):
    """Reserve the wrapped warning's full height before the list takes the remaining room."""

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._fit_height()

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt override
        super().changeEvent(event)
        if self.isVisible() and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit_height()

    def _fit_height(self) -> None:
        # heightForWidth includes the old minimum, even after the label widens.
        self.setMinimumHeight(0)
        self.setMinimumHeight(self.heightForWidth(self.width()))


class PathListConfirmation(QDialog):
    """Show all paths with Cancel as the default, or just Close for read-only review."""

    def __init__(self, parent: QWidget | None, title: str, text: str,
                 paths: list[str], confirm_label: str | None, *, cancel_label: str | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        message = _ConfirmationWarning(text)
        message.setWordWrap(True)
        layout.addWidget(message)
        self.file_list = QListWidget()
        self.file_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        names = [Path(path).name or str(path) for path in paths]
        counts = Counter(names)
        for path, name in zip(paths, names, strict=True):
            full = str(path)
            item = QListWidgetItem(full if counts[name] > 1 else name)
            item.setToolTip(full)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, full)
            self.file_list.addItem(item)
        layout.addWidget(self.file_list)
        # The full path must also be available without hovering over a row.
        detail = QLineEdit()
        detail.setReadOnly(True)
        detail.setAccessibleName(language_wrapper.language_word_dict.get(
            "recycle_bin_col_path", "Path"))
        self.file_list.currentItemChanged.connect(
            lambda item, _old: detail.setText(item.toolTip() if item else ""))
        if paths:
            self.file_list.setCurrentRow(0)
        layout.addWidget(detail)
        standard = QDialogButtonBox.StandardButton
        dismiss = standard.Close if confirm_label is None else standard.Cancel
        self.buttons = QDialogButtonBox(dismiss)
        cancel = self.buttons.button(dismiss)
        self.confirm_button = None
        if confirm_label is None:
            cancel.setText(language_wrapper.language_word_dict.get("close", "Close"))
        else:
            self.confirm_button = self.buttons.addButton(
                confirm_label, QDialogButtonBox.ButtonRole.DestructiveRole)
            self.confirm_button.setAutoDefault(False)
            self.confirm_button.clicked.connect(self.accept)
        if cancel_label and confirm_label is not None:
            cancel.setText(cancel_label)
        cancel.setDefault(True)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        cancel.setFocus()
        # A wrapped label's size hint can get narrower as the font grows.
        # Let large type use the available width before pushing the buttons down.
        preferred = max(460, self.sizeHint().width(), 19 * self.fontMetrics().height())
        self.resize(min(preferred, 740, self.screen().availableGeometry().width() - 32), 360)


def confirm_paths(parent: QWidget | None, title: str, text: str, paths: list[str],
                  confirm_label: str | None, *, cancel_label: str | None = None) -> bool:
    """Show every path. A read-only review with no confirm label always returns False."""
    dialog = PathListConfirmation(
        parent, title, text, paths, confirm_label, cancel_label=cancel_label)
    try:
        return dialog.exec() == QDialog.DialogCode.Accepted and confirm_label is not None
    finally:
        dialog.deleteLater()


def ask_to_replace(parent: QWidget | None, text: str) -> bool:
    """Ask whether to replace an existing file; No is the default answer."""
    title = language_wrapper.language_word_dict.get("export_replace_title", "Replace File?")
    return confirm(parent, title, text)


def may_replace(parent: QWidget | None, path: str, confirmed: str | None) -> bool:
    """Whether writing *path* replaces nothing the user has not agreed to replace.

    A missing file replaces nothing. *confirmed* is the path last picked through
    ``save_path_into``, whose Save dialog asked before picking an existing file;
    any other existing file (a typed path, a default) is asked about here.
    """
    if not os.path.exists(path) or (confirmed and is_same_file(path, confirmed)):
        return True
    text = language_wrapper.language_word_dict.get(
        "export_replace", "“{name}” already exists. Replace it?")
    return ask_to_replace(parent, text.format(name=Path(path).name))


def save_path_with_suffix(parent: QWidget | None, path: str, suffix: str) -> str:
    """Complete a Save dialog path, asking before replacing a file Qt never saw."""
    if not path or path.lower().endswith(suffix.lower()):
        return path
    target = path + suffix
    return target if may_replace(parent, target, None) else ""


def open_path_into(
    parent: QWidget, edit: QLineEdit, title: str, file_filter: str, *, start: str = "",
) -> None:
    """Ask for an existing file starting at ``start``; a picked path replaces ``edit``'s text."""
    path, _ = QFileDialog.getOpenFileName(parent, title, start, file_filter)
    if path:
        edit.setText(path)


def quality_slider(lang: dict, value: int = 85) -> tuple[QLabel, QSlider]:
    """A "Quality: N" label and a 0–100 slider that keeps the label's number current."""
    prefix = lang.get("export_quality", "Quality:")
    label = QLabel(f"{prefix} {value}")
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(value)
    slider.valueChanged.connect(lambda v: label.setText(f"{prefix} {v}"))
    return label, slider


def action_button_row(*buttons: QPushButton) -> QHBoxLayout:
    """Right-align ``buttons`` in a row, in the order given."""
    row = QHBoxLayout()
    row.addStretch()
    for button in buttons:
        row.addWidget(button)
    return row
