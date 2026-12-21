"""Unhandled exceptions reach the user as an error toast, not only the log."""
from __future__ import annotations

import logging
import threading

import pytest
from PySide6.QtWidgets import QWidget

from Imervue.gui import error_notifier
from Imervue.gui.error_notifier import ErrorNotifier, error_summary
from Imervue.system import log_setup


class _Toast:
    def __init__(self):
        self.errors: list = []

    def error(self, text, duration_ms=None, *, action=None):
        self.errors.append((text, action))


@pytest.fixture
def window(qapp):
    host = QWidget()
    host.toast = _Toast()
    yield host
    host.deleteLater()


def test_error_summary_names_the_type_and_first_line():
    assert error_summary(ValueError, ValueError("bad value\nmore")) == "ValueError: bad value"
    assert error_summary(KeyError, None) == "KeyError"
    assert error_summary(RuntimeError, RuntimeError("x" * 300)).endswith("…")


def test_an_exception_shows_one_error_toast_with_the_log_button(window, qapp):
    clock = [100.0]
    notifier = ErrorNotifier(window, clock=lambda: clock[0])
    try:
        notifier._on_exception(ZeroDivisionError, ZeroDivisionError("division by zero"))
        qapp.processEvents()
        (text, (label, callback)), = window.toast.errors
        assert "ZeroDivisionError: division by zero" in text
        assert label == "Open Log Folder"
        assert callback is error_notifier.open_log_folder
    finally:
        notifier.detach()


def test_a_repeating_failure_is_shown_once_per_quiet_period(window, qapp):
    clock = [0.0]
    notifier = ErrorNotifier(window, clock=lambda: clock[0])
    try:
        for _ in range(3):
            notifier._show("Boom")
        assert len(window.toast.errors) == 1
        clock[0] = error_notifier.QUIET_SECONDS + 1
        notifier._show("Boom")
        assert len(window.toast.errors) == 2
    finally:
        notifier.detach()


def test_listeners_hear_main_thread_and_worker_thread_exceptions(monkeypatch):
    heard: list = []
    monkeypatch.setattr(log_setup, "_exception_listeners", [])
    monkeypatch.setattr("sys.excepthook", lambda *_a: None)
    monkeypatch.setattr(threading, "excepthook", lambda _args: None)
    log_setup.install_exception_logging()
    log_setup.add_exception_listener(lambda exc_type, _value: heard.append(exc_type))
    import sys
    sys.excepthook(ValueError, ValueError("main"), None)
    worker = threading.Thread(target=lambda: 1 / 0)
    worker.start()
    worker.join()
    assert heard == [ValueError, ZeroDivisionError]


def test_a_failing_listener_does_not_hide_the_error(monkeypatch, caplog):
    monkeypatch.setattr(log_setup, "_exception_listeners", [])

    def broken(*_a):
        raise RuntimeError("listener broke")

    log_setup.add_exception_listener(broken)
    with caplog.at_level(logging.ERROR, logger="Imervue"):
        log_setup._notify_listeners(ValueError, ValueError("x"))
    assert "Exception listener failed" in caplog.text


def test_open_log_folder_without_a_log_file_does_nothing(monkeypatch):
    monkeypatch.setattr(error_notifier, "current_log_file", lambda: None)
    assert error_notifier.open_log_folder() is False


def test_window_without_toast_is_ignored(qapp):
    host = QWidget()
    notifier = ErrorNotifier(host)
    try:
        notifier._show("Boom")   # no toast attribute: nothing to show, no error
    finally:
        notifier.detach()
        host.deleteLater()
