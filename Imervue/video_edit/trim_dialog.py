"""Edit one Video Edit segment using exact source times."""
from __future__ import annotations

import re

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.project import MIN_SEGMENT_MS, Segment, format_time_ms, make_segment

_TIMECODE = re.compile(r"([0-9]{1,19}(?::[0-5][0-9]){0,2})(?:[.,]([0-9]{1,3}))?")


def parse_time_ms(text: str) -> int | None:
    """Read seconds, m:ss or h:mm:ss with optional fractional seconds to millisecond precision."""
    match = _TIMECODE.fullmatch(text.strip())
    if match is None:
        return None
    clock, fraction = match.groups(default="")
    seconds = 0
    for field in clock.split(":"):
        seconds = seconds * 60 + int(field)
    return seconds * 1000 + int(fraction.ljust(3, "0"))


class TrimDialog(QDialog):
    """Edit a segment's start and end within the source video."""

    def __init__(self, segment: Segment, duration_ms: int, marks: tuple[int | None, int | None],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration_ms = duration_ms
        tr = language_wrapper.language_word_dict.get
        self.setWindowTitle(tr("video_edit_trim_title", "Trim Segment"))
        layout = QVBoxLayout(self)
        hint = tr("video_edit_trim_hint", "Enter seconds or h:mm:ss.mmm. The video ends at {end}.")
        layout.addWidget(QLabel(hint.format(end=format_time_ms(duration_ms))))
        form = QFormLayout()
        self._start = QLineEdit()
        self._end = QLineEdit()
        form.addRow(tr("video_edit_trim_start", "Start"), self._start)
        form.addRow(tr("video_edit_trim_end", "End"), self._end)
        layout.addLayout(form)
        self._feedback = QLabel()
        layout.addWidget(self._feedback)

        standard = QDialogButtonBox.StandardButton
        buttons = QDialogButtonBox(standard.Ok | standard.Cancel)
        self._ok = buttons.button(standard.Ok)
        self._ok.setText(tr("video_edit_trim_ok", "OK"))
        self._ok.setDefault(True)
        buttons.button(standard.Cancel).setText(tr("video_edit_cancel", "Cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        use_marks = buttons.addButton(
            tr("video_edit_trim_marks", "Use In–Out"), QDialogButtonBox.ButtonRole.ActionRole)
        use_marks.setAutoDefault(False)
        start, end = marks
        marked = (make_segment(start, end, duration_ms)
                  if start is not None and end is not None and duration_ms > 0 else None)
        use_marks.setEnabled(marked is not None)
        if marked is not None:
            use_marks.clicked.connect(lambda: self._show_segment(marked))
        layout.addWidget(buttons)

        self._start.textChanged.connect(self._refresh)
        self._end.textChanged.connect(self._refresh)
        self._show_segment(segment)
        self._start.selectAll()

    def _show_segment(self, segment: Segment) -> None:
        self._start.setText(format_time_ms(segment.start_ms))
        self._end.setText(format_time_ms(segment.end_ms))

    def segment(self) -> Segment | None:
        """Return the typed range, rejecting reversed or out-of-bounds times."""
        start = parse_time_ms(self._start.text())
        end = parse_time_ms(self._end.text())
        if start is None or end is None or not 0 <= start < end <= self._duration_ms:
            return None
        return make_segment(start, end)

    def _refresh(self) -> None:
        tr = language_wrapper.language_word_dict.get
        segment = self.segment()
        self._ok.setEnabled(segment is not None)
        if segment is None:
            warning = tr("video_edit_trim_invalid", "Keep at least {minimum} ms within the video.")
            self._feedback.setText(warning.format(minimum=MIN_SEGMENT_MS))
        else:
            length = tr("video_edit_trim_length", "Segment length: {length}")
            self._feedback.setText(length.format(length=format_time_ms(segment.duration_ms)))

    def accept(self) -> None:
        """Keep the dialog open until the typed range is valid."""
        if self.segment() is not None:
            super().accept()
