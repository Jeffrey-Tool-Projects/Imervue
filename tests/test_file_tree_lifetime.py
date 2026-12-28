"""Tree deletion owns the operation until thread exit and through any nested decision."""
from __future__ import annotations

from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt, Signal

from _instant_worker import DeferredDeleteWorker, FailingDeleteWorker, InstantDeleteWorker
from Imervue.gui import trash_failure_notice as notice
from Imervue.gui.file_tree_trash import _TrashRequest
from Imervue.system import trash_ops
from tests.test_file_tree_multiselect import _make_tree


@pytest.fixture
def queue(qapp, tmp_path, monkeypatch, pump_until):
    files = [tmp_path / f"{i}.jpg" for i in range(4)]
    for path in files:
        path.touch()
    tree, main, _ = _make_tree(files)
    tree.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    monkeypatch.setattr(tree._tree_state, "save", Mock())
    main.viewer.undo_stack = []
    run = SimpleNamespace(
        tree=tree, main=main, paths=list(map(str, files)), refused=set(), gui=get_ident(),
        progress=[], sent=[], asked=[], removed=[], callbacks=[], gates=[], agree=True,
    )

    def trash(paths, report=None, *, guard=None):
        run.sent.append((list(paths), get_ident()))
        if report is not None:
            report(len(paths), len(paths))
        return [p for p in paths if p not in run.refused], [p for p in paths if p in run.refused]

    def ask(_parent, paths):
        run.asked.append((paths, get_ident()))
        return run.agree

    def remove(paths, report=None, *, guard=None):
        run.removed.append((list(paths), get_ident()))
        return list(paths), []

    main.show_progress = lambda *args: run.progress.append((args, get_ident()))
    monkeypatch.setattr(trash_ops, "trash_batch", trash)
    monkeypatch.setattr(trash_ops, "delete_outright", remove)
    monkeypatch.setattr(notice, "delete_outright", remove)
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", ask)
    try:
        yield run
    finally:
        # Never leave a held QThread parented to a widget after a failed assertion.
        monkeypatch.setattr(notice, "_ask_to_delete_permanently", lambda *_: False)
        for gate in run.gates:
            gate.release.set()
        for worker in tree.findChildren(QThread):
            assert QThread.wait(worker, 5000)
        tree.shutdown()
        _after_close(tree)
        assert pump_until(lambda: not tree.findChildren(QThread))
        tree.deleteLater()


def _hold_after_result(run, monkeypatch, stage):
    """Stop the first real worker after emitting its result and before leaving run()."""
    kind = "FileDeleteWorker" if stage == "trash" else "PermanentDeleteWorker"
    gate = SimpleNamespace(worker=None, ready=Event(), release=Event(), exited=Event(), joins=[])
    run.gates.append(gate)

    class Held(getattr(trash_ops, kind)):
        sent = Signal()

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if gate.worker is None:
                gate.worker = self
                self.sent.connect(gate.ready.set, Qt.ConnectionType.QueuedConnection)

        def run(self):
            super().run()
            if gate.worker is self:
                self.sent.emit()
                gate.release.wait(5)
                gate.exited.set()

        def wait(self, *args):
            # A shutdown join itself opens the gate, so the test cannot deadlock.
            gate.joins.append(get_ident())
            gate.release.set()
            return super().wait(5000)

    monkeypatch.setattr(trash_ops, kind, Held)
    if stage == "permanent":
        run.refused.add(run.paths[0])
    return gate


def _submit(run, *paths):
    def done(gone):
        run.callbacks.append((list(gone), get_ident()))

    run.tree._trash_in_background(_TrashRequest(paths, done))


def _drained(run):
    return not run.tree._trash_workers and not run.tree.findChildren(QThread)


def _after_close(tree):
    # Simulate the outer event loop regaining control after closeEvent.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    for worker in tree.findChildren(QThread):
        assert not worker.isRunning()
        QCoreApplication.sendPostedEvents(worker, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("stage", ["trash", "permanent"])
def test_result_does_not_start_the_next_request_before_thread_exit(
    queue, stage, monkeypatch, pump_until
):
    first, second = queue.paths[:2]
    gate = _hold_after_result(queue, monkeypatch, stage)
    _submit(queue, first)
    assert pump_until(gate.ready.is_set)
    assert gate.worker in queue.tree._trash_workers and not gate.exited.is_set()
    assert not queue.callbacks and not gate.joins
    queue.tree._delete_path(first)
    _submit(queue, second)
    assert [r.paths for r in queue.tree._pending_trash] == [(second,)]
    gate.release.set()
    assert pump_until(lambda: _drained(queue))
    assert queue.callbacks == [([first], queue.gui), ([second], queue.gui)]
    assert [paths for paths, _ in queue.sent] == [[first], [second]]
    assert all(tid != queue.gui for _, tid in queue.sent + queue.removed)
    assert queue.progress == [((1, 1), queue.gui)] * 2
    assert queue.asked == ([([first], queue.gui)] if stage == "permanent" else [])
    assert not gate.joins and not queue.tree._trash_keys


@pytest.mark.parametrize("stage", ["trash", "permanent"])
def test_shutdown_joins_after_result_and_never_delivers_it(queue, stage, monkeypatch, pump_until):
    gate = _hold_after_result(queue, monkeypatch, stage)
    _submit(queue, queue.paths[0])
    assert pump_until(gate.ready.is_set)
    queue.tree.shutdown()
    assert gate.joins == [queue.gui] and gate.exited.is_set()
    _after_close(queue.tree)
    assert pump_until(lambda: _drained(queue))
    assert not queue.callbacks and not queue.main.toast.calls
    assert not queue.tree._trash_keys


def test_shutdown_drops_undelivered_signals_and_flushes_only_the_original_queue(
    queue, monkeypatch, pump_until
):
    first, second, third, late = queue.paths
    queue.refused.add(first)
    gate = _hold_after_result(queue, monkeypatch, "trash")
    _submit(queue, first)
    _submit(queue, second)
    _submit(queue, third)
    queue.tree.shutdown()  # no event loop turn after start()
    queue.tree.shutdown()
    _submit(queue, late)
    _after_close(queue.tree)
    assert pump_until(lambda: _drained(queue))
    assert gate.joins == [queue.gui] and gate.exited.is_set()
    assert [paths for paths, _ in queue.sent] == [[first], [second, third]]
    assert queue.sent[-1][1] == queue.gui
    assert not queue.progress and not queue.callbacks and not queue.asked and not queue.removed
    assert not queue.tree._pending_trash and not queue.tree._trash_keys
    queue.tree._tree_state.save.assert_called_once()


@pytest.mark.parametrize("close", [True, False])
def test_nested_offer_pauses_new_commands_and_cannot_outlive_shutdown(
    queue, monkeypatch, pump_until, close
):
    first, second = queue.paths[:2]
    queue.refused.add(first)
    snapshots = []

    def answer(tree, paths):
        tree._delete_path(first)
        _submit(queue, second)
        snapshots.append((paths, get_ident(), [r.paths for r in tree._pending_trash]))
        if close:
            tree.shutdown()
        return True

    monkeypatch.setattr(notice, "_ask_to_delete_permanently", answer)
    _submit(queue, first)
    assert pump_until(lambda: snapshots and _drained(queue))
    assert snapshots == [([first], queue.gui, [(second,)])]
    assert [paths for paths, _ in queue.sent] == [[first], [second]]
    assert (queue.sent[-1][1] == queue.gui) is close
    assert not queue.tree._trash_keys and not queue.main.toast.calls
    if close:
        assert not queue.callbacks and not queue.removed
    else:
        assert queue.callbacks == [([first], queue.gui), ([second], queue.gui)]
        assert [paths for paths, _ in queue.removed] == [[first]]


def test_shutdown_in_a_callback_suppresses_later_batch_callbacks_and_toasts(
    queue, monkeypatch, pump_until
):
    first, second, third = queue.paths[:3]
    queue.agree = False
    queue.refused.add(third)
    gate = _hold_after_result(queue, monkeypatch, "trash")
    _submit(queue, first)
    queue.tree._trash_in_background(_TrashRequest((second,), lambda _: queue.tree.shutdown()))
    _submit(queue, third)
    gate.release.set()
    assert pump_until(lambda: _drained(queue))
    assert queue.callbacks == [([first], queue.gui)]
    assert not queue.main.toast.calls


def test_shutdown_stops_new_viewer_and_loose_tree_deletes(queue):
    photo, loose = queue.paths[:2]
    viewer = queue.main.viewer
    viewer.model.images = [photo]
    viewer.tile_textures = {}
    viewer.tile_grid_mode = True
    viewer.update = Mock()
    queue.tree.shutdown()
    queue.tree._delete_path(photo)
    queue.tree._delete_paths([photo, loose])
    assert viewer.model.images == [photo] and not viewer.undo_stack
    assert not queue.tree._pending_trash and not queue.tree._trash_workers
    assert not queue.main.toast.calls


@pytest.mark.parametrize("close", [True, False])
def test_deferred_permanent_adapter_delivers_once_or_is_retired_on_close(queue, monkeypatch, close):
    monkeypatch.setattr(InstantDeleteWorker, "created", [])
    monkeypatch.setattr(trash_ops, "FileDeleteWorker", FailingDeleteWorker)
    monkeypatch.setattr(trash_ops, "PermanentDeleteWorker", DeferredDeleteWorker)
    path = queue.paths[0]
    _submit(queue, path)
    first, retry = InstantDeleteWorker.created
    assert first.paths == retry.paths == [path]
    retry.deleteLater = Mock()
    assert queue.tree._trash_workers == {retry} and not queue.callbacks
    if close:
        queue.tree.shutdown()
    retry.finish()
    retry.finish()
    assert queue.callbacks == ([] if close else [([path], queue.gui)])
    assert not queue.tree._trash_workers and not queue.tree._trash_keys
    retry.deleteLater.assert_called_once()


def test_interrupted_confirmation_releases_its_paths_for_retry(queue, monkeypatch):
    class DeferredFailure(FailingDeleteWorker):
        def start(self):
            pass

        def report_failure(self):
            super().start()

    monkeypatch.setattr(InstantDeleteWorker, "created", [])
    monkeypatch.setattr(trash_ops, "FileDeleteWorker", DeferredFailure)
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", Mock(side_effect=RuntimeError))
    path = queue.paths[0]
    _submit(queue, path)
    InstantDeleteWorker.created[0].report_failure()
    assert queue.callbacks == [([], queue.gui)] and not queue.removed
    assert not queue.tree._trash_workers and not queue.tree._trash_keys
    monkeypatch.setattr(trash_ops, "FileDeleteWorker", InstantDeleteWorker)
    queue.tree._delete_path(path)
    assert len(InstantDeleteWorker.created) == 2
    assert [kind for kind, _ in queue.main.toast.calls] == ["warning", "info"]
