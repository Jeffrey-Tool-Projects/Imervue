"""Timecode input and confirmation of one Video Edit segment."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.project import Segment, format_time_ms
from Imervue.video_edit.trim_dialog import TrimDialog, parse_time_ms


@pytest.mark.parametrize(("text", "expected"), [
    ("0", 0), (" 90.1 ", 90_100), ("12,03", 12_030), ("0.001", 1),
    ("1:00", 60_000), ("123:59.999", 7_439_999), ("1:02:03,4", 3_723_400),
    ("25:02:03.004", 90_123_004),
])
def test_timecode_reads_exact_milliseconds(text, expected):
    assert parse_time_ms(text) == expected
    assert parse_time_ms(format_time_ms(expected)) == expected


@pytest.mark.parametrize("text", [
    "", " ", "+1", "-1", "1e3", "NaN", ".5", "1.", "1.1234", "1,5.0", "1:2",
    "1:60", "1:60:00", "1:00:60", "1::00", "1:00:00:00", "1 2",
    pytest.param("9" * 5000, id="oversized-paste"),
])
def test_bad_timecode_is_rejected(text):
    assert parse_time_ms(text) is None


@pytest.fixture
def dialog(qapp, monkeypatch, request):
    monkeypatch.setattr(language_wrapper, "language_word_dict", {
        "video_edit_trim_length": "Length {length}", "video_edit_trim_invalid": "Minimum {minimum}",
    })
    marks = getattr(request, "param", (8999, 123))
    widget = TrimDialog(Segment(1250, 2501), 10_000, marks)
    widget.show()
    yield widget
    widget.close()
    widget.deleteLater()


def _use_marks(dialog):
    buttons = dialog.findChild(QDialogButtonBox)
    return next(button for button in buttons.buttons()
                if buttons.buttonRole(button) == QDialogButtonBox.ButtonRole.ActionRole)


def _labels(dialog):
    return {label.text() for label in dialog.findChildren(QLabel)}


def test_populates_exact_source_times_and_updates_length_while_typing(dialog):
    start, end = dialog.findChildren(QLineEdit)
    assert (start.text(), end.text()) == ("0:01.250", "0:02.501")
    assert "Length 0:01.251" in _labels(dialog)
    end.setText("10")
    start.setText("9,900")
    assert "Length 0:00.100" in _labels(dialog)
    assert dialog.segment() == Segment(9900, 10_000)
    QTest.keyClick(start, Qt.Key.Key_Return)
    assert dialog.result() == QDialog.DialogCode.Accepted


@pytest.mark.parametrize(("first", "last"), [
    ("", "1"), ("0", "bad"), ("-1", "1"), ("1", "1"), ("2", "1"),
    ("0", "10.001"), ("1", "1.099"),
])
def test_invalid_range_cannot_be_confirmed_even_with_return(dialog, first, last):
    start, end = dialog.findChildren(QLineEdit)
    start.setText(first)
    end.setText(last)
    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    assert not ok.isEnabled()
    assert dialog.segment() is None
    assert "Minimum 100" in _labels(dialog)
    QTest.keyClick(end, Qt.Key.Key_Return)
    dialog.accept()
    assert dialog.isVisible()
    start.setText("0")
    end.setText("0.1")
    assert ok.isEnabled()
    ok.click()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.segment() == Segment(0, 100)


def test_reversed_marks_fill_fields_without_confirming(dialog):
    _use_marks(dialog).click()
    assert [edit.text() for edit in dialog.findChildren(QLineEdit)] == ["0:00.123", "0:08.999"]
    assert dialog.segment() == Segment(123, 8999)
    assert "Length 0:08.876" in _labels(dialog)
    assert dialog.isVisible()
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    assert not dialog.isVisible()
    assert dialog.result() == QDialog.DialogCode.Rejected


@pytest.mark.parametrize("dialog", [(9900, 11_000)], indirect=True)
def test_marks_clamp_to_video_and_keep_a_minimum_length_segment(dialog):
    _use_marks(dialog).click()
    assert dialog.segment() == Segment(9900, 10_000)


@pytest.mark.parametrize("dialog", [
    (None, None), (0, None), (None, 500), (10, 109), (9901, 11_000),
], indirect=True)
def test_unusable_marks_leave_manual_editing_available(dialog):
    assert not _use_marks(dialog).isEnabled()
    assert dialog.segment() == Segment(1250, 2501)
    dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Cancel).click()
    assert not dialog.isVisible()
    assert dialog.result() == QDialog.DialogCode.Rejected


def test_unknown_video_length_blocks_edits_and_marks(qapp):
    dialog = TrimDialog(Segment(0, 1000), 0, (0, 1000))
    try:
        assert dialog.segment() is None
        assert not _use_marks(dialog).isEnabled()
    finally:
        dialog.deleteLater()
