"""Closing a window asks before it stops running work or drops Modify annotations."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication

from Imervue.gui import close_guard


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
