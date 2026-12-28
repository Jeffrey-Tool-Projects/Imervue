"""Closing a window protects running work, Modify annotations and unsaved video cuts."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication

from Imervue.gui import close_guard, dialog_rows


@pytest.fixture
def registry(qapp, monkeypatch):
    """A stand-in job registry on the application, removed afterwards."""
    fake = SimpleNamespace(jobs=[])
    monkeypatch.setattr(QCoreApplication.instance(), "_imervue_jobs", fake, raising=False)
    return fake


@pytest.fixture
def asked(monkeypatch):
    """Record both questions and answer them from ``replies``."""
    calls: dict[str, list] = {"busy": [], "annotations": []}
    replies = {"busy": True, "annotations": True}

    def busy(_parent, reasons):
        calls["busy"].append(list(reasons))
        return replies["busy"]

    def annotations(_parent, paths):
        calls["annotations"].append(list(paths))
        return replies["annotations"]

    monkeypatch.setattr(close_guard, "_ask_quit_while_busy", busy)
    monkeypatch.setattr(close_guard, "_ask_discard_annotations", annotations)
    return calls, replies


def _job(title: str, settled: bool):
    return SimpleNamespace(title=title, settled=settled)


def test_nothing_running_and_nothing_unsaved_closes_without_asking(registry, asked):
    calls, _replies = asked
    assert close_guard.confirm_close_work(SimpleNamespace(), last_window=True)
    assert calls == {"busy": [], "annotations": []}


def test_running_jobs_are_named_and_keep_working_cancels_the_close(registry, asked):
    calls, replies = asked
    registry.jobs = [_job("Batch Export", False), _job("Done", True)]
    replies["busy"] = False
    assert not close_guard.confirm_close_work(SimpleNamespace(), last_window=True)
    assert calls["busy"] == [["Batch Export"]]


def test_jobs_only_stop_with_the_last_window(registry, asked):
    calls, _replies = asked
    registry.jobs = [_job("Batch Export", False)]
    assert close_guard.confirm_close_work(SimpleNamespace(), last_window=False)
    assert calls["busy"] == []


def test_a_running_video_export_is_named_in_any_window(registry, asked):
    calls, _replies = asked
    window = SimpleNamespace(_video_edit=SimpleNamespace(export_running=True))
    assert close_guard.confirm_close_work(window, last_window=False)
    assert calls["busy"] == [["Video Edit export"]]


def test_unsaved_annotations_are_listed_and_cancel_keeps_the_window(registry, asked):
    calls, replies = asked
    replies["annotations"] = False
    window = SimpleNamespace(modify_panel=SimpleNamespace(
        unsaved_annotation_paths=lambda: ["a.png", "b.png"]))
    assert not close_guard.confirm_close_work(window, last_window=True)
    assert calls["annotations"] == [["a.png", "b.png"]]


def test_pending_video_saves_wait_for_consent_to_stop_jobs_and_discard_annotations(
        registry, asked, monkeypatch):
    calls, replies = asked
    retried = []
    window = SimpleNamespace(
        _video_edit=SimpleNamespace(save_pending_cuts=lambda: retried.append(True)),
        modify_panel=SimpleNamespace(unsaved_annotation_paths=lambda: ["a.png"]))
    registry.jobs = [_job("Batch Export", False)]
    monkeypatch.setattr(dialog_rows, "confirm_paths", lambda *_: pytest.fail("edits saved"))
    replies["busy"] = False
    assert not close_guard.confirm_close_work(window, last_window=True)
    assert not calls["annotations"] and not retried
    replies.update(busy=True, annotations=False)
    assert not close_guard.confirm_close_work(window, last_window=True)
    assert calls["annotations"] == [["a.png"]] and not retried
    replies["annotations"] = True
    assert close_guard.confirm_close_work(window, last_window=True)
    assert retried == [True]


@pytest.mark.parametrize(("last_window", "quit_anyway"), [(True, False), (False, True)])
def test_unsaved_video_edits_list_the_source_and_default_to_cancel_in_any_window(
        registry, monkeypatch, last_window, quit_anyway):
    from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QWidget
    path = "D:/Videos/clip.mp4"
    window = QWidget()
    window._video_edit = SimpleNamespace(save_pending_cuts=lambda: path)
    lang = close_guard.language_wrapper.language_word_dict
    monkeypatch.setitem(lang, "close_video_cuts_title", "Keep video edits?")
    monkeypatch.setitem(lang, "close_video_cuts_text", "Reconnect the source.")
    monkeypatch.setitem(lang, "close_busy_quit", "Quit now")
    shown = []

    def respond(dialog):
        shown.append(dialog.windowTitle())
        assert dialog.findChild(QLabel).text() == "Reconnect the source."
        assert dialog.file_list.count() == 1 and dialog.file_list.item(0).toolTip() == path
        assert dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).isDefault()
        assert not dialog.confirm_button.isDefault() and dialog.confirm_button.text() == "Quit now"
        return QDialog.DialogCode.Accepted if quit_anyway else QDialog.DialogCode.Rejected

    monkeypatch.setattr(dialog_rows.PathListConfirmation, "exec", respond)
    try:
        assert close_guard.confirm_close_work(window, last_window=last_window) is quit_anyway
        assert shown == ["Keep video edits?"]
    finally:
        window.deleteLater()


def test_no_registry_means_no_running_jobs(qapp, monkeypatch):
    monkeypatch.delattr(QCoreApplication.instance(), "_imervue_jobs", raising=False)
    assert close_guard.running_job_titles() == []


def test_the_busy_question_defaults_to_keep_working(qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    seen = {}

    def fake_exec(box):
        seen["default"] = box.defaultButton().text()
        seen["text"] = box.text()

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    assert close_guard._ask_quit_while_busy(None, ["Batch Export"]) is False
    assert seen["default"] == "Keep Working"
    assert "• Batch Export" in seen["text"]
