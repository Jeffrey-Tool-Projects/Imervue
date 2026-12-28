"""Confirmed purges own their targets and worker until the result is settled."""
from __future__ import annotations

from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QMessageBox
from shiboken6 import isValid

from Imervue.gpu_image_view.actions.delete import (
    pending_deleted_paths, pending_deletion_list,
)
from Imervue.gui.dialog_rows import PathListConfirmation
from Imervue.gui.recycle_bin_dialog import (
    RecycleBinDialog, list_pending_entries, pending_external_paths,
)
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system import trash_ops


def _select(dialog, *paths):
    for i in range(dialog._tree.topLevelItemCount()):
        item = dialog._tree.topLevelItem(i)
        item.setSelected(item.text(1) in paths)


def _listed(dialog):
    return {dialog._tree.topLevelItem(i).text(1)
            for i in range(dialog._tree.topLevelItemCount())}


@pytest.fixture
def run(qapp, monkeypatch, pump_until, request):
    action = {"mode": "delete", "deleted_paths": ["b", "d"], "indices": [1, 3],
              "folder_positions": {"b": 1, "d": 3}, "undo_index": 5}
    external = {"mode": "delete_external", "deleted_paths": ["folder"]}
    tree = SimpleNamespace(refresh_pending_hidden=Mock())
    toast = SimpleNamespace(warning=Mock())
    viewer = SimpleNamespace(
        undo_stack=[action, external], main_window=SimpleNamespace(tree=tree, toast=toast),
        model=SimpleNamespace(images=["a", "c", "e"]), _unfiltered_images=list("abcde"),
    )
    dialog = RecycleBinDialog(viewer)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    endings = []
    dialog.finished.connect(lambda code: endings.append((code, pending_deleted_paths(viewer.undo_stack))))
    dialog._confirm_purge = Mock(return_value=True)
    dialog.show()
    _select(dialog, "b", "d")
    started, release, exiting = Event(), Event(), Event()
    calls = []

    def purge(paths, trash, report):
        calls.append((list(paths), list(trash), QThread.currentThread() is qapp.thread()))
        started.set()
        if not release.wait(10):
            raise TimeoutError("blocked purge")
        report(2, 2)
        return ["b"], ["d"]

    monkeypatch.setattr(trash_ops, "purge_batch", purge)
    if "threaded" not in request.fixturenames:
        monkeypatch.setattr(trash_ops.FilePurgeWorker, "start", lambda self: None)
    try:
        yield SimpleNamespace(
            dialog=dialog, viewer=viewer, action=action, external=external, calls=calls,
            warning=toast.warning, tree=tree, started=started, release=release,
            exiting=exiting, endings=endings,
        )
    finally:
        release.set()
        exiting.set()
        for worker in dialog.findChildren(trash_ops.FilePurgeWorker):
            if isValid(worker):
                assert worker.wait(10000)
        assert pump_until(lambda: not getattr(dialog, "_worker_retiring", False))
        dialog.deleteLater()


@pytest.fixture
def threaded(run, pump_until):
    run.dialog._purge_selected()
    run.worker = run.dialog._worker
    assert pump_until(run.started.is_set)
    assert run.calls == [(["d", "b"], [], False)]
    return run


@pytest.mark.parametrize(("close", "result"), [
    ("close", 0), ("reject", 0), ("escape", 0), ("accept", 1), ("done", 8),
])
def test_close_waits_for_failure_recovery_and_keeps_first_result(threaded, pump_until, close, result):
    dialog = threaded.dialog
    if close == "escape":
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
    elif close == "done":
        dialog.done(result)
    else:
        getattr(dialog, close)()
    dialog.done(9)
    assert not threaded.endings and threaded.worker.isRunning()
    assert not threaded.worker.isInterruptionRequested()
    threaded.release.set()
    assert pump_until(lambda: bool(threaded.endings))
    assert threaded.endings == [(result, {"folder", "d"})]
    threaded.warning.assert_called_once()


def test_nested_events_during_warning_see_recovered_rows_before_closing(threaded, pump_until, qapp):
    from Imervue.plugin.worker_retirement import drain_retiring_workers

    threaded.warning.side_effect = lambda *_: qapp.processEvents()
    threaded.dialog.reject()
    threaded.release.set()
    assert threaded.worker.wait(10000)
    drain_retiring_workers()
    assert pump_until(lambda: bool(threaded.endings))
    assert threaded.endings == [(0, {"folder", "d"})]
    threaded.warning.assert_called_once()


def test_result_before_thread_exit_still_defers_close(threaded, qapp, pump_until):
    posted = Event()

    def hold_exit(*_):
        if QThread.currentThread() is not qapp.thread():
            posted.set()
            threaded.exiting.wait(10)

    threaded.worker.finished_with.connect(hold_exit, Qt.ConnectionType.DirectConnection)
    threaded.release.set()
    assert pump_until(lambda: posted.is_set() and threaded.warning.called)
    threaded.dialog.accept()
    assert threaded.worker.isRunning() and not threaded.endings
    threaded.exiting.set()
    assert pump_until(lambda: bool(threaded.endings))
    assert threaded.endings == [(1, {"folder", "d"})]


def test_completed_worker_is_released_while_bin_remains_open(threaded, pump_until):
    threaded.release.set()
    assert threaded.worker.wait(10000)
    assert pump_until(lambda: threaded.dialog._worker is None)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert threaded.dialog.isVisible() and not threaded.endings
    assert not isValid(threaded.worker)
    assert not threaded.dialog.findChildren(trash_ops.FilePurgeWorker)
    assert _listed(threaded.dialog) == {"folder", "d"}


@pytest.mark.parametrize("again", ["purge", "restore"])
def test_no_overlapping_changes_to_the_pending_rows(run, again):
    dialog = run.dialog
    dialog._purge_selected()
    first = dialog._worker
    _select(dialog, "folder")
    if again == "purge":
        dialog._purge_selected()
    else:
        dialog._restore_selected()
    assert dialog._worker is first
    dialog._confirm_purge.assert_called_once_with(["d", "b"])
    assert run.external["deleted_paths"] == ["folder"]
    first.finished_with.emit(["b", "d"], [])


def test_a_second_bin_cannot_overwrite_an_inflight_action_on_the_same_stack(run):
    _select(run.dialog, "b")
    run.dialog._purge_selected()
    second = RecycleBinDialog(run.viewer)
    try:
        second._confirm_purge = Mock(return_value=True)
        _select(second, "d")
        second._purge_selected()
        second._restore_selected()
        second._confirm_purge.assert_not_called()
        assert run.action["deleted_paths"] == ["d"]
        assert pending_deleted_paths(run.viewer.undo_stack) == {"b", "d", "folder"}
    finally:
        run.dialog._worker.finished_with.emit([], ["b"])
        second.deleteLater()
    assert run.action["deleted_paths"] == ["b", "d"]


def test_partial_failure_keeps_unselected_siblings_and_their_order(run):
    run.action.update(deleted_paths=list("abcde"), indices=list(range(5)),
                      folder_positions={p: i for i, p in enumerate("abcde")})
    run.dialog.refresh()
    _select(run.dialog, "b", "d")
    run.dialog._purge_selected()
    assert run.action["deleted_paths"] == list("ace")
    run.dialog._worker.finished_with.emit(["b"], ["d"])
    assert run.action["deleted_paths"] == list("acde")
    assert run.action["indices"] == [0, 2, 3, 4]
    assert run.action["folder_positions"] == {p: i for i, p in enumerate("acde")}


def test_inflight_paths_are_hidden_but_not_sent_to_shutdown_again(run):
    _select(run.dialog, "b", "folder")
    run.dialog._purge_selected()
    stack = run.viewer.undo_stack
    assert run.action["deleted_paths"] == ["d"]
    assert run.external["restored"]
    assert _listed(run.dialog) == {"d"}
    assert pending_deletion_list(stack) == ["d"]
    assert pending_deleted_paths(stack) == {"b", "d", "folder"}
    assert pending_external_paths(stack) == {"folder"}
    run.dialog._worker.finished_with.emit(["b"], ["folder"])
    assert pending_external_paths(stack) == {"folder"}
    assert _listed(run.dialog) == {"d", "folder"}
    assert run.tree.refresh_pending_hidden.called


@pytest.mark.parametrize("failed", [[], ["d"], ["b", "d"]])
def test_only_exact_failures_return_once_with_positions_and_undo_stamp(run, failed):
    run.dialog._purge_selected()
    worker = run.dialog._worker
    worker.finished_with.emit(["a", "other"], [*failed, "unconfirmed", *failed])
    worker.finished_with.emit([], ["d"])
    assert run.action["deleted_paths"] == failed
    assert run.action["indices"] == ["abcde".index(p) for p in failed]
    remaining = [p for p in "abcde" if p not in "bd" or p in failed]
    assert run.action.get("folder_positions", {}) == {p: remaining.index(p) for p in failed}
    assert run.action["undo_index"] == 5
    assert run.action["restored"] is (not failed)
    assert _listed(run.dialog) == {"folder", *failed}
    assert run.viewer._unfiltered_images == remaining
    assert run.warning.call_count == int(bool(failed))


def test_purged_photo_does_not_return_when_a_sibling_reapplies_the_filter(run):
    viewer = run.viewer

    def refilter():
        pending = pending_deleted_paths(viewer.undo_stack)
        viewer.model.images = [p for p in viewer._unfiltered_images if p not in pending]

    viewer.main_window._apply_image_filter = refilter
    _select(run.dialog, "b")
    run.dialog._purge_selected()
    refilter()
    assert viewer.model.images == list("ace")
    run.dialog._worker.finished_with.emit(["b"], [])
    _select(run.dialog, "d")
    run.dialog._restore_selected()
    assert viewer.model.images == viewer._unfiltered_images == list("acde")


def test_replaced_action_is_not_overwritten_when_failures_arrive(run):
    run.dialog._purge_selected()
    other = {"mode": "delete", "deleted_paths": ["later"], "indices": [99]}
    run.viewer.undo_stack[0] = other
    run.dialog._worker.finished_with.emit(["b"], ["d"])
    assert other == {"mode": "delete", "deleted_paths": ["later"], "indices": [99]}
    assert _listed(run.dialog) == {"d", "folder", "later"}
    recovered = [e for e in list_pending_entries(run.viewer.undo_stack) if e["path"] == "d"]
    assert len(recovered) == 1 and recovered[0]["original_index"] == 3


def test_rebuilding_the_stack_does_not_keep_the_finished_batch_hidden_or_busy(run):
    run.dialog._purge_selected()
    run.viewer.undo_stack = [action.copy() for action in run.viewer.undo_stack]
    run.dialog._worker.finished_with.emit(["b"], ["d"])
    assert pending_deleted_paths(run.viewer.undo_stack) == {"d", "folder"}
    _select(run.dialog, "folder")
    run.dialog._restore_selected()
    assert _listed(run.dialog) == {"d"}


@pytest.mark.parametrize("failed", [False, True])
def test_a_rescan_after_purging_an_earlier_photo_preserves_remaining_slots(run, failed):
    viewer = run.viewer
    later = {"mode": "delete", "deleted_paths": ["f"], "indices": [3],
             "folder_positions": {"f": 5}}
    viewer.undo_stack.append(later)
    viewer._unfiltered_images = list("abcdefg")
    viewer.model.images = list("aceg")
    _select(run.dialog, *("bd" if failed else "b"))
    run.dialog._purge_selected()
    viewer._unfiltered_images = list("aceg")
    run.dialog._worker.finished_with.emit(["b"], ["d"] if failed else [])
    assert run.action["indices"] == [3]
    viewer._unfiltered_images = list("aceg")
    run.dialog.refresh()
    _select(run.dialog, "d", "f")
    run.dialog._restore_selected()
    assert viewer.model.images == viewer._unfiltered_images == list("acdefg")


def test_failed_cleanup_cannot_follow_mutated_input_lists(run):
    paths = run.action["deleted_paths"]
    indices = run.action["indices"]
    positions = run.action["folder_positions"]
    run.dialog._purge_selected()
    paths[1] = "other"
    indices[1] = positions["d"] = 100
    run.dialog._worker.finished_with.emit(["b"], ["d", "other"])
    assert run.action["deleted_paths"] == ["d"]
    assert run.action["indices"] == [3]
    assert run.action["folder_positions"] == {"d": 2}


def test_reentering_from_tree_rebuild_cannot_start_another_action(run):
    dialog = run.dialog
    refresh = dialog.refresh

    def reenter():
        dialog.refresh = refresh
        refresh()
        _select(dialog, "folder")
        dialog._restore_selected()

    dialog.refresh = reenter
    dialog._purge_selected()
    assert run.external["deleted_paths"] == ["folder"]
    dialog._worker.finished_with.emit(["b", "d"], [])


def test_closing_the_bin_during_confirmation_does_not_launch_a_purge(run):
    def closed(_paths):
        run.dialog.reject()
        return True

    run.dialog._confirm_purge.side_effect = closed
    run.dialog._purge_selected()
    assert run.dialog._worker is None
    assert run.action["deleted_paths"] == ["b", "d"]


def test_the_same_path_is_only_submitted_once(run):
    run.action["deleted_paths"] = ["b", "b", "d"]
    run.action["indices"] = [1, 2, 3]
    run.dialog.refresh()
    _select(run.dialog, "b", "d")
    run.dialog._purge_selected()
    run.release.set()
    run.dialog._worker.run()
    assert len(run.calls) == 1
    assert run.calls[0][0] == ["d", "b"]
    assert run.action["deleted_paths"] == ["d"]


def test_an_unstartable_worker_returns_the_original_selection_to_the_bin(run, monkeypatch):
    def fail(_worker):
        raise RuntimeError("no thread available")

    monkeypatch.setattr(trash_ops.FilePurgeWorker, "start", fail)
    run.dialog._purge_selected()
    assert run.dialog._worker is None
    assert _listed(run.dialog) == {"b", "d", "folder"}
    assert run.action["indices"] == [1, 3]
    run.warning.assert_called_once()


def test_reentrant_warning_and_duplicate_result_cannot_repeat_the_submit(run):
    dialog = run.dialog
    dialog._purge_selected()
    worker = dialog._worker

    def retry(*_):
        _select(dialog, "d")
        dialog._purge_selected()
        worker.finished_with.emit([], ["d"])

    run.warning.side_effect = retry
    worker.finished_with.emit(["b"], ["d"])
    run.warning.assert_called_once()
    dialog._confirm_purge.assert_called_once_with(["d", "b"])
    assert run.action["deleted_paths"] == ["d"]


@pytest.mark.parametrize("decision", ["accept", "cancel", "changed"])
def test_confirmation_list_matches_every_worker_target_exactly(run, monkeypatch, decision):
    dialog = run.dialog
    del dialog._confirm_purge
    first, second, folder = "/one/photo.png", "/two/photo.png", "/three/album"
    run.action.update(deleted_paths=[first, second, first, "/keep.png"], indices=[1, 2, 3, 4])
    run.external["deleted_paths"] = [folder]
    dialog.refresh()
    _select(dialog, first, second, folder)
    lang = language_wrapper.language_word_dict
    monkeypatch.setitem(lang, "recycle_bin_purge", "永久刪除")
    monkeypatch.setitem(lang, "recycle_bin_purge_confirm", "永久刪除 {count} 個項目？")
    shown = []

    def answer(prompt):
        assert prompt.windowTitle() == prompt.confirm_button.text() == "永久刪除"
        assert prompt.buttons.button(QDialogButtonBox.StandardButton.Cancel).isDefault()
        assert "永久刪除 3 個項目？" in [label.text() for label in prompt.findChildren(QLabel)]
        shown.extend(prompt.file_list.item(i).toolTip() for i in range(prompt.file_list.count()))
        if decision == "changed":
            run.action["deleted_paths"][0] = "/another/photo.png"
        if decision == "cancel":
            return QDialog.DialogCode.Rejected
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(PathListConfirmation, "exec", answer)
    monkeypatch.setattr(QMessageBox, "question", Mock(side_effect=AssertionError("count only")))
    dialog._purge_selected()
    assert shown == [first, second, folder]
    if decision == "accept":
        run.release.set()
        dialog._worker.run()
        assert len(run.calls) == 1
        images, folders, _ = run.calls[0]
        assert images + folders == shown
        assert folders == [folder]
        assert run.action["deleted_paths"] == ["/keep.png"]
    else:
        assert dialog._worker is None and not run.calls
        assert len(run.action["deleted_paths"]) == 4
        assert run.external["deleted_paths"] == [folder]


@pytest.mark.parametrize("invalid", ["", "   ", "\t\n"])
def test_blank_path_prevents_any_prompt_or_submit_for_the_selection(run, invalid):
    run.action["deleted_paths"][1] = invalid
    run.dialog.refresh()
    run.dialog._tree.selectAll()
    run.dialog._purge_selected()
    run.dialog._confirm_purge.assert_not_called()
    assert run.dialog._worker is None and not run.calls
    assert run.action["deleted_paths"] == ["b", invalid]
