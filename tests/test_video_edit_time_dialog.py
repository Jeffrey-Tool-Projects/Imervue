"""Exact video time entry, validation and keyboard confirmation."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.time_dialog import GoToTimeDialog


@pytest.fixture
def dialog(qapp, monkeypatch):
    monkeypatch.setattr(language_wrapper, "language_word_dict", {
        "video_edit_go_to_time": "Ir al tiempo…",
        "video_edit_time": "Tiempo",
        "video_edit_trim_hint": "Introduce segundos o h:mm:ss.mmm. El vídeo termina en {end}.",
        "video_edit_time_invalid": "Introduce un tiempo entre 0 y {end}.",
        "video_edit_trim_ok": "Aceptar",
        "video_edit_cancel": "Cancelar",
    })
    widget = GoToTimeDialog(65_041, 3_723_400)
    widget.show()
    yield widget
    widget.close()
    widget.deleteLater()


def test_current_time_is_selected_and_controls_use_the_active_language(dialog):
    field = dialog.findChild(QLineEdit)
    buttons = dialog.findChild(QDialogButtonBox)
    assert dialog.windowTitle() == "Ir al tiempo…"
    assert field.text() == field.selectedText() == "1:05.041"
    assert field.accessibleName() == "Tiempo"
    assert any(label.buddy() is field for label in dialog.findChildren(QLabel))
    assert "1:02:03.400" in field.accessibleDescription()
    assert buttons.button(QDialogButtonBox.StandardButton.Ok).text() == "Aceptar"
    cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    assert cancel.text() == "Cancelar"
    cancel.click()
    assert dialog.result() == QDialog.DialogCode.Rejected and not dialog.isVisible()


@pytest.mark.parametrize(("text", "expected"), [
    ("0", 0), ("1,001", 1001), (" 2:34.5 ", 154_500), ("1:02:03.400", 3_723_400),
])
def test_confirm_exact_time_including_both_endpoints(dialog, text, expected):
    field = dialog.findChild(QLineEdit)
    field.setText(text)
    assert dialog.time_ms() == expected
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert dialog.result() == QDialog.DialogCode.Accepted


@pytest.mark.parametrize("text", ["", "-1", "1:60", "1.0001", "1:02:03.401", "999999999999"])
def test_invalid_time_cannot_be_accepted_and_the_warning_clears_after_correction(dialog, text):
    field = dialog.findChild(QLineEdit)
    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    field.setText(text)
    warning = "Introduce un tiempo entre 0 y 1:02:03.400."
    assert field.accessibleDescription() == warning
    assert any(label.text() == warning and label.wordWrap() for label in dialog.findChildren(QLabel))
    assert not ok.isEnabled() and dialog.time_ms() is None
    QTest.keyClick(field, Qt.Key.Key_Return)
    dialog.accept()
    assert dialog.isVisible()
    field.setText("0.001")
    assert ok.isEnabled() and field.accessibleDescription() != warning
    ok.click()
    assert dialog.result() == QDialog.DialogCode.Accepted and dialog.time_ms() == 1


def test_unknown_duration_never_accepts_zero(qapp):
    widget = GoToTimeDialog(0, 0)
    try:
        assert widget.time_ms() is None
        buttons = widget.findChild(QDialogButtonBox)
        assert not buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()
    finally:
        widget.deleteLater()


def test_wrapped_feedback_fits_after_narrowing_and_correcting_long_translations(
        qapp, monkeypatch, pump_until):
    monkeypatch.setattr(language_wrapper, "language_word_dict", {
        "video_edit_trim_hint": "Introduce segundos o h:mm:ss.mmm. El vídeo termina en {end}.",
        "video_edit_time_invalid": "Choose a time in the range from the first frame of the "
                                   "video to the final frame, no later than {end}.",
    })
    widget = GoToTimeDialog(0, 3_723_400)
    try:
        widget.resize(widget.minimumSizeHint())
        widget.show()
        assert pump_until(widget.isVisible)
        feedback = next(label for label in widget.findChildren(QLabel) if label.wordWrap())
        field = widget.findChild(QLineEdit)
        for text in ("0", "bad", "1"):
            field.setText(text)
            widget.layout().activate()
            assert feedback.height() >= feedback.heightForWidth(feedback.width())
    finally:
        widget.close()
        widget.deleteLater()
