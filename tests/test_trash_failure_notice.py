"""Tests for the notice about deleted files the Recycle Bin could not take."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QLineEdit, QMessageBox

from Imervue.gui import trash_failure_notice as notice
from Imervue.gui.dialog_rows import PathListConfirmation
from Imervue.system import trash_ops

# The real question: conftest answers it with "Keep Them" for every other test.
_ASK = notice._ask_to_delete_permanently


def _files(tmp_path, *names):
    paths = []
    for name in names:
        (tmp_path / name).write_bytes(b"x")
        paths.append(str(tmp_path / name))
    return paths


class TestOfferPermanentDelete:
    def test_nothing_to_ask_about(self, monkeypatch):
        asked = []
        monkeypatch.setattr(notice, "_ask_to_delete_permanently",
                            lambda *args: asked.append(args) or True)
        assert notice.offer_permanent_delete(None, []) == []
        assert asked == []

    def test_keeping_them_touches_nothing(self, tmp_path, monkeypatch):
        paths = _files(tmp_path, "a.jpg", "b.jpg")
        monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_args: False)
        assert notice.offer_permanent_delete(None, paths) == []
        assert all((tmp_path / name).exists() for name in ("a.jpg", "b.jpg"))

    def test_deleting_them_removes_the_files_and_their_sidecars(self, tmp_path, monkeypatch,
                                                                os_trash):
        paths = _files(tmp_path, "a.jpg", "a.jpg.xmp")[:1]
        monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_args: True)
        assert notice.offer_permanent_delete(None, paths) == paths
        assert list(tmp_path.iterdir()) == []
        assert os_trash == []                        # unlinked, not trashed


class TestTheQuestion:
    @pytest.fixture
    def ask(self, qapp, monkeypatch):
        """Exercise the real prompt without entering a modal event loop."""
        monkeypatch.setattr(QMessageBox, "exec", lambda *_: pytest.fail("truncated message box"))
        monkeypatch.setattr(notice.language_wrapper, "language_word_dict", {})

        def ask(paths, respond):
            def fake_exec(dialog):
                respond(dialog)
                return dialog.result()

            monkeypatch.setattr(PathListConfirmation, "exec", fake_exec)
            return _ASK(None, paths)

        return ask

    def test_explicit_delete_forever_is_a_yes(self, ask):
        def delete(dialog):
            button = dialog.confirm_button
            assert dialog.buttons.buttonRole(button) == QDialogButtonBox.ButtonRole.DestructiveRole
            assert button.text() == "Delete Forever" and not button.autoDefault()
            button.click()

        assert ask(["E:/DCIM/a.jpg"], delete) is True

    @pytest.mark.parametrize("language", ["English", "Traditional_Chinese", "Chinese",
                                          "Korean", "Japanese"])
    def test_localized_warning_and_keep_default(self, qapp, ask, language, monkeypatch):
        words = notice.language_wrapper.choose_language_dict[language]
        monkeypatch.setattr(notice.language_wrapper, "language_word_dict", words)

        def keep(dialog):
            dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            font = dialog.font()
            font.setPointSize(22)
            dialog.setFont(font)
            dialog.show()
            qapp.processEvents()
            assert dialog.windowTitle() == words["trash_left_in_place_title"]
            warning = dialog.findChild(QLabel)
            assert warning.height() >= warning.heightForWidth(warning.width())
            listing = dialog.file_list
            assert listing.viewport().height() >= listing.sizeHintForRow(0)
            expected = words["trash_left_in_place"].format(count=2, paths="")
            assert warning.text().splitlines() == [line for line in expected.splitlines() if line]
            assert dialog.confirm_button.text() == words["recycle_bin_purge"]
            cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
            assert cancel.text() == words["trash_keep_files"]
            assert cancel.isDefault() and not dialog.confirm_button.isDefault()
            cancel.click()

        assert ask(["a.jpg", "b.jpg"], keep) is False

    def test_review_and_select_the_last_path_by_keyboard(self, ask):
        paths = [f"E:/DCIM/IMG_{i:04}.JPG" for i in range(11)] + ["F:/DCIM/IMG_0000.JPG"]

        def review(dialog):
            warning = dialog.findChild(QLabel).text()
            assert warning.startswith("12 deleted file(s) could not go to the Recycle Bin")
            assert warning.endswith("Delete them permanently? This cannot be undone.")
            assert "IMG_" not in warning and "…" not in warning
            assert dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).text() == "Keep Them"
            listing = dialog.file_list
            items = [listing.item(i) for i in range(listing.count())]
            assert [item.data(Qt.ItemDataRole.AccessibleTextRole) for item in items] == paths
            assert [items[0].text(), items[-1].text()] == [paths[0], paths[-1]]
            QTest.keyClick(listing, Qt.Key.Key_End)
            detail = dialog.findChild(QLineEdit)
            QTest.keyClick(detail, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
            assert detail.isReadOnly() and detail.selectedText() == paths[-1]
            dialog.reject()

        assert ask(paths, review) is False


@pytest.mark.parametrize("background", [False, True])
def test_only_the_distinct_reviewed_paths_are_deleted(qapp, monkeypatch, background):
    files = ["  IMG 1.jpg", "F:/DCIM/IMG 2.jpg"]
    candidates = [files[0], *files, "", " \t", None, [], "bad\0path", files[1]]
    reviewed, removed = [], []

    def accept(_parent, paths):
        reviewed.extend(paths)
        candidates.append("unreviewed.jpg")
        return True

    def delete(paths, *_):
        removed.extend(paths)
        return list(paths), []

    monkeypatch.setattr(notice, "_ask_to_delete_permanently", accept)
    monkeypatch.setattr(notice, "delete_outright", delete)
    monkeypatch.setattr(trash_ops, "delete_outright", delete)
    if background:
        monkeypatch.setattr(trash_ops.PermanentDeleteWorker, "start", lambda worker: worker.run())
        got = []
        worker = notice.offer_permanent_delete_async(None, candidates, got.append)
        worker.deleteLater()
        assert got == [files]
    else:
        assert notice.offer_permanent_delete(None, candidates) == files
    assert reviewed == removed == files


@pytest.mark.parametrize("invalid", [
    ["", " \t", None, 3, "a\0b"], [".", "..", "/", "dir/..", "dir/."], "bare.jpg",
])
def test_invalid_candidates_never_prompt_or_start_a_worker(monkeypatch, invalid):
    monkeypatch.setattr(notice, "_ask_to_delete_permanently",
                        lambda *_: pytest.fail("nothing to review"))
    assert notice.offer_permanent_delete(None, invalid) == []
    got = []
    assert notice.offer_permanent_delete_async(None, invalid, got.append) is None
    assert got == [[]]


def test_a_folder_left_in_place_is_deleted_with_its_contents(tmp_path, monkeypatch):
    """Folders soft-deleted in the file tree are among the pending deletions too."""
    folder = tmp_path / "card" / "DCIM"
    folder.mkdir(parents=True)
    (folder / "IMG_0001.JPG").write_bytes(b"x")
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_args: True)
    assert notice.offer_permanent_delete(None, [str(folder)]) == [str(folder)]
    assert not folder.exists()


class TestOfferPermanentDeleteAsync:
    def test_nothing_to_ask_about_answers_at_once(self, monkeypatch):
        monkeypatch.setattr(notice, "_ask_to_delete_permanently",
                            lambda *_args: pytest.fail("nothing to ask"))
        got = []
        assert notice.offer_permanent_delete_async(None, [], got.append) is None
        assert got == [[]]

    def test_keeping_them_answers_at_once_and_touches_nothing(self, tmp_path, monkeypatch):
        paths = _files(tmp_path, "a.jpg")
        monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_args: False)
        got = []
        assert notice.offer_permanent_delete_async(None, paths, got.append) is None
        assert got == [[]]
        assert (tmp_path / "a.jpg").exists()

    def test_deleting_runs_on_a_worker_and_reports_back(self, qapp, tmp_path, monkeypatch,
                                                        pump_until, os_trash):
        paths = _files(tmp_path, "a.jpg", "a.jpg.xmp")[:1]
        monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_args: True)
        got = []
        worker = notice.offer_permanent_delete_async(None, paths, got.append)
        assert worker is not None
        gone = []
        worker.destroyed.connect(lambda *_: gone.append(True))
        try:
            assert pump_until(lambda: got and gone)
        finally:
            if not gone:
                worker.wait()
        assert got == [paths]
        assert list(tmp_path.iterdir()) == []

