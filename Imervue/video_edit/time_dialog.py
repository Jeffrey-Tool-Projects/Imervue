"""Enter a precise time on the source or edited video timeline."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.project import format_time_ms
from Imervue.video_edit.trim_dialog import parse_time_ms


def time_title() -> str:
    """Return the localized label shared by the timeline action and dialog."""
    return language_wrapper.language_word_dict.get("video_edit_go_to_time", "Go to Time…")


class GoToTimeDialog(QDialog):
    """Ask for one millisecond position within a video of known duration."""

    def __init__(self, position_ms: int, duration_ms: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration_ms = duration_ms
        self.setWindowTitle(time_title())
        tr = language_wrapper.language_word_dict.get
        end = format_time_ms(duration_ms)
        hint = tr("video_edit_trim_hint", "Enter seconds or h:mm:ss.mmm. The video ends at {end}.")
        self._hint = hint.format(end=end)
        invalid = tr("video_edit_time_invalid", "Enter a time from 0 to {end}.")
        self._invalid = invalid.format(end=end)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        label = tr("video_edit_time", "Time")
        self._field = QLineEdit(format_time_ms(min(position_ms, duration_ms)))
        self._field.setAccessibleName(label)
        form.addRow(label, self._field)
        layout.addLayout(form)
        self._feedback = QLabel()
        self._feedback.setTextFormat(Qt.TextFormat.PlainText)
        self._feedback.setWordWrap(True)
        layout.addWidget(self._feedback)

        standard = QDialogButtonBox.StandardButton
        buttons = QDialogButtonBox(standard.Ok | standard.Cancel)
        self._ok = buttons.button(standard.Ok)
        self._ok.setText(tr("video_edit_trim_ok", "OK"))
        self._ok.setDefault(True)
        buttons.button(standard.Cancel).setText(tr("video_edit_cancel", "Cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._field.textChanged.connect(self._refresh)
        self._refresh()
        self._field.selectAll()

    def time_ms(self) -> int | None:
        """Return the entered time if it lies between zero and the video end, inclusive."""
        ms = parse_time_ms(self._field.text())
        if self._duration_ms <= 0 or ms is None or not 0 <= ms <= self._duration_ms:
            return None
        return ms

    def _refresh(self) -> None:
        valid = self.time_ms() is not None
        message = self._hint if valid else self._invalid
        self._ok.setEnabled(valid)
        self._feedback.setText(message)
        self._field.setAccessibleDescription(message)
        if self.isVisible():
            self._fit_feedback()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        """Keep translated hints readable when Qt limits the dialog to the screen width."""
        super().resizeEvent(event)
        self._fit_feedback()

    def _fit_feedback(self) -> None:
        label = self._feedback
        label.setMinimumHeight(0)
        label.setMinimumHeight(label.heightForWidth(label.width()))

    def accept(self) -> None:
        """Keep invalid entries open for correction, including when pressing Enter."""
        if self.time_ms() is not None:
            super().accept()


def ask_time(parent: QWidget, position_ms: int, duration_ms: int) -> int | None:
    """Return a confirmed position while the originating tab or preview is still present."""
    if duration_ms <= 0:
        return None
    visible = parent.isVisible()
    window = parent.window()
    dialog = GoToTimeDialog(position_ms, duration_ms, parent)
    try:
        if dialog.exec() != QDialog.DialogCode.Accepted or not isValid(dialog):
            return None
        if not isValid(parent) or parent.window() is not window or not parent.isEnabled():
            return None
        if visible and not parent.isVisible():
            return None
        return dialog.time_ms()
    finally:
        if isValid(dialog):
            dialog.deleteLater()
