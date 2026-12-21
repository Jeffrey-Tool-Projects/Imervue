"""Paint's crash recovery is offered by the main window at start-up, with a button."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gui import paint_recovery_notice as notice
from Imervue.paint import auto_save


class _Toast:
    def __init__(self):
        self.calls: list = []

    def warning(self, text, duration_ms=None, *, action=None):
        self.calls.append(("warning", text, duration_ms, action))

    def success(self, text):
        self.calls.append(("success", text))


def _window(restored=2):
    tabs: list = []
    workspace = SimpleNamespace(restore_all_autosaves=lambda: restored)
    return SimpleNamespace(toast=_Toast(), paint_workspace=workspace,
                           _main_tabs=SimpleNamespace(setCurrentIndex=tabs.append)), tabs


def test_pending_documents_are_offered_once_with_a_restore_button(monkeypatch):
    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", lambda _dir: ["a", "b"])
    window, tabs = _window()
    assert notice.offer_paint_recovery(window) is True
    assert notice.offer_paint_recovery(window) is False          # once per window
    (_kind, text, duration, (label, restore)), = window.toast.calls
    assert "2 unsaved document(s)" in text and duration == notice.NOTICE_DURATION_MS
    assert label == "Restore"
    restore()
    assert tabs == [notice.PAINT_TAB_INDEX]
    assert window.toast.calls[-1] == ("success", "Restored 2 document(s) in Paint.")


def test_nothing_to_recover_or_no_toast_shows_nothing(monkeypatch):
    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", lambda _dir: [])
    window, _tabs = _window()
    assert notice.offer_paint_recovery(window) is False and window.toast.calls == []
    monkeypatch.setattr(auto_save, "pending_recovery_snapshots",
                        lambda _dir: pytest.fail("no toast: the folder is not read"))
    assert notice.offer_paint_recovery(SimpleNamespace()) is False


def test_an_unreadable_autosave_folder_counts_as_none(monkeypatch):
    def broken(_dir):
        raise OSError("denied")

    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", broken)
    assert notice.pending_paint_documents() == 0


def test_restoring_nothing_says_nothing(monkeypatch):
    window, tabs = _window(restored=0)
    assert notice.restore_paint_documents(window) == 0
    assert tabs == [notice.PAINT_TAB_INDEX] and window.toast.calls == []


def test_the_workspace_does_not_offer_again(qapp, monkeypatch):
    from Imervue.paint.workspace_autosave_recovery import AutosaveRecoveryMixin
    offered: list = []
    host = SimpleNamespace(window=lambda: SimpleNamespace(_paint_recovery_offered=True),
                           pending_autosaves=lambda: offered.append("looked") or ["a"])
    AutosaveRecoveryMixin._maybe_offer_autosave_recovery(host)
    assert offered == []
