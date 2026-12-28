"""Tests for the row builders in ``Imervue.gui.dialog_rows``."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QLineEdit, QPushButton, QSlider, QWidget

from Imervue.gui import dialog_rows
from Imervue.gui.dialog_rows import (
    action_button_row, folder_picker_row, path_browse_row, quality_slider,
)


@pytest.fixture(autouse=True)
def _english(monkeypatch):
    monkeypatch.setattr(dialog_rows.language_wrapper, "language_word_dict", {})


def _hosted(row):
    host = QWidget()
    host.setLayout(row)
    return host


def _widgets(row):
    return [row.itemAt(i).widget() for i in range(row.count())]


# ---------------------------------------------------------------------------
# path_browse_row / folder_picker_row
# ---------------------------------------------------------------------------


def test_path_browse_row(qapp):
    calls = []
    row, edit, browse = path_browse_row(lambda: calls.append(True))
    host = _hosted(row)
    try:
        assert _widgets(row) == [edit, browse]
        assert isinstance(edit, QLineEdit) and isinstance(browse, QPushButton)
        assert browse.text() == "Browse..."
        assert [row.stretch(i) for i in range(2)] == [1, 0]
        browse.click()
        browse.click()
        assert calls == [True, True]
    finally:
        host.deleteLater()


def test_folder_picker_row_holds_label_stretching_edit_and_browse(qapp):
    row, edit = folder_picker_row("Source:", lambda: None)
    host = _hosted(row)
    try:
        label, line_edit, browse = _widgets(row)
        assert isinstance(label, QLabel) and label.text() == "Source:"
        assert line_edit is edit and isinstance(edit, QLineEdit)
        assert isinstance(browse, QPushButton) and browse.text() == "Browse..."
        assert [row.stretch(i) for i in range(3)] == [0, 1, 0]
    finally:
        host.deleteLater()


def test_folder_picker_browse_button_calls_back(qapp):
    calls = []
    row, _edit = folder_picker_row("Out:", lambda: calls.append(True))
    host = _hosted(row)
    try:
        row.itemAt(2).widget().click()
        row.itemAt(2).widget().click()
        assert calls == [True, True]
    finally:
        host.deleteLater()


def test_browse_label_is_translated(qapp, monkeypatch):
    monkeypatch.setattr(dialog_rows.language_wrapper, "language_word_dict",
                        {"batch_convert_browse": "瀏覽..."})
    row, _edit = folder_picker_row("", lambda: None)
    host = _hosted(row)
    try:
        assert row.itemAt(2).widget().text() == "瀏覽..."
        assert row.itemAt(0).widget().text() == ""
    finally:
        host.deleteLater()


@pytest.mark.parametrize("builder", ["folder", "path"])
def test_browse_text_override(qapp, monkeypatch, builder):
    monkeypatch.setattr(dialog_rows.language_wrapper, "language_word_dict",
                        {"batch_convert_browse": "unused"})
    if builder == "folder":
        row, _edit = folder_picker_row("Src:", lambda: None, browse_text="Pick…")
    else:
        row, _edit, _browse = path_browse_row(lambda: None, browse_text="Pick…")
    host = _hosted(row)
    try:
        assert _widgets(row)[-1].text() == "Pick…"
    finally:
        host.deleteLater()


# ---------------------------------------------------------------------------
# quality_slider
# ---------------------------------------------------------------------------


def test_quality_slider_defaults(qapp):
    label, slider = quality_slider({})
    try:
        assert isinstance(label, QLabel) and isinstance(slider, QSlider)
        assert label.text() == "Quality: 85"
        assert (slider.minimum(), slider.maximum(), slider.value()) == (0, 100, 85)
    finally:
        label.deleteLater()
        slider.deleteLater()


@pytest.mark.parametrize("value", [0, 1, 99, 100])
def test_quality_slider_label_tracks_value(qapp, value):
    label, slider = quality_slider({}, value=50)
    try:
        assert label.text() == "Quality: 50"
        slider.setValue(value)
        assert label.text() == f"Quality: {value}"
    finally:
        label.deleteLater()
        slider.deleteLater()


def test_quality_slider_clamps_out_of_range(qapp):
    label, slider = quality_slider({})
    try:
        slider.setValue(150)
        assert slider.value() == 100 and label.text() == "Quality: 100"
    finally:
        label.deleteLater()
        slider.deleteLater()


def test_quality_slider_translated_prefix(qapp):
    label, slider = quality_slider({"export_quality": "品質："}, value=70)
    try:
        assert label.text() == "品質： 70"
        slider.setValue(71)
        assert label.text() == "品質： 71"
    finally:
        label.deleteLater()
        slider.deleteLater()


# ---------------------------------------------------------------------------
# action_button_row
# ---------------------------------------------------------------------------


def test_action_button_row_right_aligns_in_order(qapp):
    a, b = QPushButton("Cancel"), QPushButton("Go")
    row = action_button_row(a, b)
    host = _hosted(row)
    try:
        assert _widgets(row) == [None, a, b]
    finally:
        host.deleteLater()


def test_action_button_row_without_buttons_is_a_stretch(qapp):
    row = action_button_row()
    host = _hosted(row)
    try:
        assert _widgets(row) == [None]
    finally:
        host.deleteLater()


# ---------------------------------------------------------------------------
# save_path_into / open_path_into
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("picked", "expected"), [("/new.png", "/new.png"), ("", "/old.png")])
def test_save_path_into(qapp, monkeypatch, picked, expected):
    from PySide6.QtWidgets import QFileDialog
    calls = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda *args: calls.append(args) or (picked, "")))
    edit = QLineEdit("/old.png")
    try:
        returned = dialog_rows.save_path_into(None, edit, "Output", dialog_rows.image_save_filter())
        assert edit.text() == expected
        assert returned == (picked or None)
        assert calls == [(None, "Output", "/old.png", "Images (*.png *.jpg *.tif)")]
    finally:
        edit.deleteLater()


@pytest.mark.parametrize(("picked", "expected"), [("/p.icc", "/p.icc"), ("", "/keep.icc")])
def test_open_path_into_starts_empty(qapp, monkeypatch, picked, expected):
    from PySide6.QtWidgets import QFileDialog
    calls = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(
        lambda *args: calls.append(args) or (picked, "")))
    edit = QLineEdit("/keep.icc")
    try:
        dialog_rows.open_path_into(None, edit, "ICC profile", "ICC (*.icc)")
        assert edit.text() == expected
        assert calls == [(None, "ICC profile", "", "ICC (*.icc)")]
    finally:
        edit.deleteLater()


def test_save_path_into_explicit_start(qapp, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    calls = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda *args: calls.append(args) or ("", "")))
    edit = QLineEdit("/current.png")
    try:
        dialog_rows.save_path_into(None, edit, "Output", "F", start="merged.png")
        assert calls == [(None, "Output", "merged.png", "F")]
        assert edit.text() == "/current.png"
    finally:
        edit.deleteLater()


def test_open_path_into_explicit_start(qapp, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    calls = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(
        lambda *args: calls.append(args) or ("", "")))
    edit = QLineEdit("/keep.cube")
    try:
        dialog_rows.open_path_into(None, edit, "LUT", "F", start="C:/luts")
        assert calls == [(None, "LUT", "C:/luts", "F")]
        assert edit.text() == "/keep.cube"
    finally:
        edit.deleteLater()


# ---------------------------------------------------------------------------
# ask_to_replace / may_replace
# ---------------------------------------------------------------------------


@pytest.fixture
def questions(monkeypatch):
    """Record every QMessageBox.question and answer it with ``answers["reply"]``."""
    from PySide6.QtWidgets import QMessageBox
    answers = {"reply": QMessageBox.StandardButton.No, "asked": []}

    def question(_parent, title, text, buttons, default):
        answers["asked"].append((title, text, buttons, default))
        return answers["reply"]

    monkeypatch.setattr(QMessageBox, "question", question)
    return answers


def test_ask_to_replace_defaults_to_no(qapp, questions):
    from PySide6.QtWidgets import QMessageBox
    assert dialog_rows.ask_to_replace(None, "x.png exists") is False
    ((title, text, _buttons, default),) = questions["asked"]
    assert (title, text) == ("Replace File?", "x.png exists")
    assert default == QMessageBox.StandardButton.No
    questions["reply"] = QMessageBox.StandardButton.Yes
    assert dialog_rows.ask_to_replace(None, "x.png exists") is True


def test_may_replace_a_missing_file_without_asking(qapp, questions, tmp_path):
    assert dialog_rows.may_replace(None, str(tmp_path / "new.gif"), None) is True
    assert questions["asked"] == []


def test_an_appended_suffix_checks_the_final_name_only(qapp, questions, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    choose = dialog_rows.save_path_with_suffix
    picked = str(tmp_path / "sunset.v2")
    target = tmp_path / "sunset.v2.mp4"
    assert choose(None, "", ".mp4") == ""
    assert choose(None, picked, ".mp4") == str(target)
    target.write_bytes(b"first cut")
    assert choose(None, str(target), ".mp4") == str(target)
    assert choose(None, "SCENE.MP4", ".mp4") == "SCENE.MP4"
    assert not questions["asked"]
    assert choose(None, picked, ".mp4") == ""
    assert target.name in questions["asked"][0][1]
    questions["reply"] = QMessageBox.StandardButton.Yes
    assert choose(None, picked, ".mp4") == str(target)


@pytest.mark.parametrize("suffix", [".pdf", ".mp4"])
def test_declining_an_appended_suffix_never_starts_a_render(
        qapp, questions, tmp_path, monkeypatch, suffix):
    from PySide6.QtCore import QThreadPool
    from Imervue.gui.contact_sheet_dialog import ContactSheetDialog
    from Imervue.gui.slideshow_mp4_dialog import SlideshowMp4Dialog

    picked = tmp_path / "album"
    target = picked.with_suffix(suffix)
    target.write_bytes(b"original")
    monkeypatch.setattr(dialog_rows.QFileDialog, "getSaveFileName", lambda *_: (str(picked), ""))
    monkeypatch.setattr(QThreadPool, "globalInstance", lambda: pytest.fail("started a render"))
    dialog = (ContactSheetDialog if suffix == ".pdf" else SlideshowMp4Dialog)(None)
    try:
        dialog._export(["image.png"])
        assert target.name in questions["asked"][0][1]
        assert target.read_bytes() == b"original"
    finally:
        dialog.deleteLater()


def test_may_replace_what_the_save_dialog_confirmed(qapp, questions, tmp_path):
    taken = tmp_path / "out.gif"
    taken.write_bytes(b"x")
    assert dialog_rows.may_replace(None, str(taken), str(taken)) is True
    assert questions["asked"] == []


def test_may_replace_asks_about_any_other_existing_file(qapp, questions, tmp_path):
    taken = tmp_path / "out.gif"
    taken.write_bytes(b"x")
    other = tmp_path / "other.gif"
    other.write_bytes(b"y")
    assert dialog_rows.may_replace(None, str(taken), str(other)) is False
    assert dialog_rows.may_replace(None, str(taken), None) is False
    assert [asked[1] for asked in questions["asked"]] == [
        "“out.gif” already exists. Replace it?"] * 2


# ----------------------------------------------------------------------
# confirm_once: Yes / No with "Don't ask again"
# ----------------------------------------------------------------------

@pytest.fixture
def answers(monkeypatch):
    """Script the question's answers; record how often it was shown."""
    shown: list[str] = []
    replies: list[tuple[bool, bool]] = []

    def ask(_parent, title, _text):
        shown.append(title)
        return replies.pop(0)

    monkeypatch.setattr(dialog_rows, "_ask_with_dont_ask_again", ask)
    return shown, replies


def test_confirm_once_asks_and_returns_the_answer(answers):
    shown, replies = answers
    replies.extend([(False, False), (True, False)])
    assert dialog_rows.confirm_once(None, "k", "T", "text") is False
    assert dialog_rows.confirm_once(None, "k", "T", "text") is True
    assert shown == ["T", "T"]


def test_yes_with_dont_ask_again_skips_the_question_next_time(answers):
    shown, replies = answers
    replies.append((True, True))
    assert dialog_rows.confirm_once(None, "k", "T", "text") is True
    assert dialog_rows.confirm_once(None, "k", "T", "text") is True
    assert shown == ["T"]
    assert dialog_rows.confirmation_skipped("k")
    assert not dialog_rows.confirmation_skipped("other")


def test_no_never_remembers_the_box(answers):
    """Remembering a No would switch the action off for good."""
    _shown, replies = answers
    replies.extend([(False, True), (True, False)])
    assert dialog_rows.confirm_once(None, "k", "T", "text") is False
    assert not dialog_rows.confirmation_skipped("k")
    assert dialog_rows.confirm_once(None, "k", "T", "text") is True


def test_reset_asks_every_skipped_question_again(answers):
    shown, replies = answers
    replies.extend([(True, True), (True, True), (True, False)])
    dialog_rows.confirm_once(None, "a", "A", "text")
    dialog_rows.confirm_once(None, "b", "B", "text")
    assert dialog_rows.reset_skipped_confirmations() == 2
    assert dialog_rows.reset_skipped_confirmations() == 0
    dialog_rows.confirm_once(None, "a", "A", "text")
    assert shown == ["A", "B", "A"]


def test_a_malformed_skip_list_is_treated_as_empty(answers):
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    _shown, replies = answers
    user_setting_dict[dialog_rows.SKIPPED_CONFIRMATIONS_KEY] = "k"
    assert not dialog_rows.confirmation_skipped("k")
    replies.append((True, True))
    dialog_rows.confirm_once(None, "k", "T", "text")
    assert user_setting_dict[dialog_rows.SKIPPED_CONFIRMATIONS_KEY] == ["k"]


def test_the_real_question_defaults_to_no_and_offers_the_box(qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    seen = {}

    def fake_exec(box):
        seen["default"] = box.defaultButton() is box.button(QMessageBox.StandardButton.No)
        seen["box"] = box.checkBox().text()
        box.checkBox().setChecked(True)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    assert dialog_rows.show_dont_ask_again_question(None, "T", "text") == (True, True)
    assert seen == {"default": True, "box": "Don't ask again"}


def test_path_list_confirmation_lists_files_and_defaults_to_cancel(qapp):
    dialog = dialog_rows.PathListConfirmation(
        None, "T", "Delete?", ["C:/a/one.png", "C:/b/two.jpg"], "Delete permanently")
    try:
        assert [dialog.file_list.item(i).text() for i in range(2)] == ["one.png", "two.jpg"]
        assert dialog.file_list.item(0).toolTip() == "C:/a/one.png"
        cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert cancel.isDefault()
        assert not dialog.confirm_button.isDefault()
        assert dialog.confirm_button.text() == "Delete permanently"
    finally:
        dialog.deleteLater()


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Escape])
@pytest.mark.parametrize("cancel_label", [None, "保留"])
def test_path_confirmation_opens_on_cancel_and_rejects_keyboard_dismissal(qapp, key, cancel_label):
    dialog = dialog_rows.PathListConfirmation(
        None, "T", "Delete?", ["one.png"], "Delete", cancel_label=cancel_label)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    try:
        dialog.show()
        cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert dialog.focusWidget() is cancel and cancel.isDefault()
        if cancel_label:
            assert cancel.text() == cancel_label
        assert not dialog.confirm_button.autoDefault()
        QTest.keyClick(cancel, key)
        assert not dialog.isVisible() and dialog.result() == dialog.DialogCode.Rejected
    finally:
        dialog.deleteLater()


def _check_confirmation_layout(dialog):
    question = dialog.findChild(QLabel)
    assert question.height() >= question.heightForWidth(question.width())
    assert dialog.width() <= 768 and dialog.height() <= 520
    assert dialog.file_list.viewport().height() >= dialog.file_list.sizeHintForRow(0)
    for button in dialog.buttons.buttons():
        assert button.width() >= button.fontMetrics().horizontalAdvance(button.text())
    for control in (dialog.file_list, dialog.findChild(QLineEdit), *dialog.buttons.buttons()):
        assert dialog.rect().contains(QRect(control.mapTo(dialog, QPoint()), control.size()))
    return question.height()


@pytest.mark.parametrize("language", ["English", "Japanese"])
def test_wrapped_warning_fits_on_open_resize_and_font_changes(qapp, language):
    words = dialog_rows.language_wrapper.choose_language_dict[language]
    text = (words["culling_confirm_delete"].format(n=3)
            + "\n" + words["culling_confirm_delete_hint"])
    paths = ["a/one.jpg", "b/one.jpg", "x" * 180 + "/two.png"]
    dialog = dialog_rows.PathListConfirmation(
        None, "T", text, paths, words["culling_delete_confirm_button"])
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    try:
        font = QFont(dialog.font())
        font.setPointSize(22)
        dialog.setFont(font)
        dialog.show()
        qapp.processEvents()
        _check_confirmation_layout(dialog)
        dialog.resize(410, 260)
        qapp.processEvents()
        narrow = _check_confirmation_layout(dialog)
        dialog.resize(720, 360)
        qapp.processEvents()
        # A different fallback font may fit the same number of lines at both widths.
        assert _check_confirmation_layout(dialog) <= narrow
        font.setPointSize(11)
        dialog.setFont(font)
        dialog.resize(460, 360)
        qapp.processEvents()
        small = _check_confirmation_layout(dialog)
        font.setPointSize(22)
        dialog.setFont(font)
        qapp.processEvents()
        assert _check_confirmation_layout(dialog) > small
    finally:
        dialog.deleteLater()


def test_confirmation_disambiguates_names_and_shows_each_path_by_keyboard(qapp, monkeypatch):
    monkeypatch.setitem(dialog_rows.language_wrapper.language_word_dict, "recycle_bin_col_path",
                        "Selected file")
    paths = ["C:/one/camera/shot.jpg", "C:/two/camera/shot.jpg", "C:/three/solo.png"]
    dialog = dialog_rows.PathListConfirmation(None, "T", "Move?", paths, "Move")
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    try:
        dialog.show()
        listing = dialog.file_list
        items = [listing.item(i) for i in range(listing.count())]
        assert "one" in items[0].text() and "two" in items[1].text()
        assert items[2].text() == "solo.png"
        assert [item.toolTip() for item in items] == paths
        assert [item.data(Qt.ItemDataRole.AccessibleTextRole) for item in items] == paths
        detail = dialog.findChild(QLineEdit)
        assert detail.isReadOnly() and detail.accessibleName() == "Selected file"
        assert detail.text() == paths[0]
        listing.setFocus()
        QTest.keyClick(listing, Qt.Key.Key_Down)
        assert detail.text() == paths[1]
        QTest.keyClick(listing, Qt.Key.Key_End)
        assert detail.text() == paths[2]
        QTest.keyClick(dialog, Qt.Key.Key_Return)
        assert not dialog.isVisible() and dialog.result() == dialog.DialogCode.Rejected
    finally:
        dialog.deleteLater()


def test_path_confirmation_accepts_an_empty_list_without_a_selection(qapp):
    dialog = dialog_rows.PathListConfirmation(None, "T", "Move?", [], "Move")
    try:
        assert dialog.file_list.currentRow() == -1 and not dialog.findChild(QLineEdit).text()
    finally:
        dialog.deleteLater()


def test_confirm_paths_is_true_only_for_the_confirm_button(qapp, monkeypatch):
    from PySide6.QtWidgets import QDialog
    for code, expected in ((QDialog.DialogCode.Accepted, True), (QDialog.DialogCode.Rejected, False)):
        monkeypatch.setattr(dialog_rows.PathListConfirmation, "exec", lambda _d, c=code: c)
        assert dialog_rows.confirm_paths(None, "T", "x", ["a"], "Go") is expected
