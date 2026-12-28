"""File > commit pending deletions sends them to the Recycle Bin on a worker thread."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QObject, Signal

from Imervue.gpu_image_view.actions import delete
from Imervue.gui import trash_failure_notice as notice
from Imervue.system import trash_ops


class _FakeDeleteWorker(QObject):
    """Stands in for FileDeleteWorker: no thread, no real Recycle Bin."""

    finished_with = Signal(list, list)
    finished = Signal()
    created: list = []

    def __init__(self, paths, parent=None):
        super().__init__()
        self.paths = list(paths)
        self.started = False
        self.waited = False
        _FakeDeleteWorker.created.append(self)

    def start(self):
        self.started = True

    def wait(self):
        self.waited = True
        return True


def _action(*paths, mode="delete"):
    return {"mode": mode, "deleted_paths": list(paths), "indices": [0] * len(paths),
            "restored": False}


@pytest.fixture
def window(monkeypatch):
    _FakeDeleteWorker.created = []
    offered = []
    monkeypatch.setattr(trash_ops, "FileDeleteWorker", _FakeDeleteWorker)
    def offer(_parent, paths, on_done):
        offered.append(list(paths))
        on_done([])

    monkeypatch.setattr(notice, "offer_permanent_delete_async", offer)
    win = SimpleNamespace(viewer=SimpleNamespace(undo_stack=[]), offered=offered)
    return win


def test_nothing_pending_starts_no_worker(qapp, window):
    window.viewer.undo_stack.append({"mode": "rotate"})
    assert notice.commit_pending_in_background(window) is None
    assert _FakeDeleteWorker.created == []


def test_commit_starts_a_worker_and_returns_at_once(qapp, window):
    window.viewer.undo_stack[:] = [_action("/p/a.png", "/p/b.png"),
                                   _action("/p/c", mode="delete_external")]
    worker = notice.commit_pending_in_background(window)
    assert worker.started
    assert worker.paths == ["/p/a.png", "/p/b.png", "/p/c"]
    # Still listed while the worker runs, so a rescan does not resurrect them.
    assert delete.pending_deleted_paths(window.viewer.undo_stack) == {"/p/a.png", "/p/b.png", "/p/c"}


def test_second_commit_while_one_runs_is_ignored(qapp, window):
    window.viewer.undo_stack.append(_action("/p/a.png"))
    assert notice.commit_pending_in_background(window) is not None
    assert notice.commit_pending_in_background(window) is None
    assert len(_FakeDeleteWorker.created) == 1


def test_finish_drops_only_the_committed_actions(qapp, window):
    rotate = {"mode": "rotate"}
    window.viewer.undo_stack[:] = [_action("/p/a.png"), rotate]
    worker = notice.commit_pending_in_background(window)
    later = _action("/p/later.png")
    window.viewer.undo_stack.append(later)        # deleted while the worker ran
    worker.finished_with.emit(["/p/a.png"], [])
    assert window.viewer.undo_stack == [rotate, later]
    assert window._pending_commit_worker is None
    assert window.offered == [[]]


def test_paths_the_bin_refused_are_offered_for_permanent_delete(qapp, window):
    window.viewer.undo_stack.append(_action("/usb/a.png", "/p/b.png"))
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit(["/p/b.png"], ["/usb/a.png"])
    assert window.offered == [["/usb/a.png"]]


def test_undo_leaves_a_committing_delete_alone(qapp):
    viewer = SimpleNamespace(undo_stack=[dict(_action("/p/a.png"), committing=True)],
                             model=SimpleNamespace(images=[]))
    delete.undo_delete(viewer)
    assert len(viewer.undo_stack) == 1
    assert viewer.model.images == []


def test_closing_mid_commit_waits_and_settles_it(qapp, window):
    window.viewer.undo_stack.append(_action("/p/a.png"))
    worker = notice.commit_pending_in_background(window)
    worker.commit_result = (["/p/a.png"], [])     # what the worker thread recorded
    notice.finish_pending_commit(window)
    assert worker.waited
    assert window.viewer.undo_stack == []
    # The queued slot arriving later finds nothing left to do.
    worker.finished_with.emit(["/p/a.png"], [])
    assert window.offered == [[]]


def test_closing_with_no_commit_running_is_a_no_op(qapp, window):
    notice.finish_pending_commit(window)
    assert _FakeDeleteWorker.created == []


@pytest.mark.parametrize("busy", [
    {"committing": True}, {"purging_paths": ("busy",)},
    {"purging_paths": ("busy",), "restored": True},
])
def test_never_dispatch_during_another_operation(qapp, window, busy):
    window.viewer.undo_stack[:] = [_action("a"), dict(_action("b"), **busy)]
    assert notice.commit_pending_in_background(window) is None
    assert not _FakeDeleteWorker.created


def test_actions_remain_hidden_until_the_final_decision(qapp, window, monkeypatch):
    action = _action("b", "d")
    viewer = window.viewer
    viewer.undo_stack.append(action)
    viewer._unfiltered_images = list("abcde")
    viewer.model = SimpleNamespace(images=list("ace"))
    offered = []

    def offer(parent, paths, on_done):
        offered.append((list(paths), delete.pending_deleted_paths(viewer.undo_stack), on_done))
        return _FakeDeleteWorker(paths, parent)

    monkeypatch.setattr(notice, "offer_permanent_delete_async", offer)
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit(["b"], ["d"])
    assert offered[0][:2] == (["d"], {"b", "d"})
    assert action["committing"]
    later = _action("e")
    viewer.undo_stack.append(later)
    assert notice.commit_pending_in_background(window) is None
    worker.finished_with.emit([], ["b", "d"])
    assert len(offered) == 1
    offered[0][2](["d"])
    assert viewer.undo_stack == [later]
    assert viewer._unfiltered_images == list("ace")
    assert window._pending_commit_worker is None
    offered[0][2]([])
    assert viewer.undo_stack == [later]


def test_undo_and_retry_are_available_when_the_worker_cannot_start(qapp, window, monkeypatch):
    action = _action("b")
    window.viewer.undo_stack.append(action)
    with monkeypatch.context() as patch:
        patch.setattr(_FakeDeleteWorker, "start", Mock(side_effect=RuntimeError("no thread")))
        assert notice.commit_pending_in_background(window) is None
    assert not action.get("committing")
    assert window.viewer.undo_stack == [action]
    assert window._pending_commit_worker is None
    assert not window.offered
    assert notice.commit_pending_in_background(window).started


def test_only_the_snapshot_is_offered_and_a_newer_delete_stays_hidden(qapp, window):
    viewer = window.viewer
    original = _action("b", "d", "d")
    viewer.undo_stack.append(original)
    viewer.model = SimpleNamespace(images=list("ace"))
    viewer._unfiltered_images = list("abcde")
    worker = notice.commit_pending_in_background(window)
    assert worker.paths == ["b", "d"]
    later = _action("d")
    viewer.undo_stack[:] = [later]
    worker.finished_with.emit(["b", "a"], ["d", "a", "d"])
    assert window.offered == [["d"]]
    assert viewer.undo_stack == [later]
    assert viewer._unfiltered_images == list("acde")
    assert viewer.model.images == list("ace")
    assert not original.get("committing")


@pytest.mark.parametrize("external", [False, True])
def test_external_entries_only_resync_the_tree(qapp, window, external):
    window.tree = SimpleNamespace(refresh_pending_hidden=Mock())
    viewer = window.viewer
    viewer.main_window = window
    viewer.model = SimpleNamespace(images=["a"])
    viewer._unfiltered_images = ["a"]
    viewer.undo_stack.append(_action("b", mode="delete_external" if external else "delete"))
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit([], ["b"])
    assert window.tree.refresh_pending_hidden.call_count == int(external)
    assert viewer.model.images == (["a"] if external else ["b", "a"])


def test_a_copied_action_is_not_removed_or_left_busy(qapp, window):
    original = _action("b")
    window.viewer.undo_stack.append(original)
    worker = notice.commit_pending_in_background(window)
    replacement = original.copy()
    window.viewer.undo_stack[:] = [replacement]
    worker.finished_with.emit([], ["b"])
    assert len(window.viewer.undo_stack) == 1 and window.viewer.undo_stack[0] is replacement
    assert not replacement.get("committing")


def test_shutdown_joins_a_deferred_offer_and_ignores_a_late_callback(qapp, window, monkeypatch):
    deferred = _FakeDeleteWorker(["b"])
    deferred.commit_result = (["b"], [])

    def offer(_parent, _paths, on_done):
        deferred.done = on_done
        return deferred

    monkeypatch.setattr(notice, "offer_permanent_delete_async", offer)
    window.viewer.undo_stack[:] = [_action("b")]
    window.viewer._unfiltered_images = list("abc")
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit([], ["b"])
    notice.finish_pending_commit(window)
    assert deferred.waited
    assert window._pending_commit_worker is None
    assert window.viewer._unfiltered_images == list("ac")
    deferred.done([])
    assert window.viewer._unfiltered_images == list("ac")


@pytest.mark.parametrize("change", ["close", "replace"])
def test_a_tree_refresh_cannot_restart_image_loading_after_teardown(qapp, window, change):
    viewer = window.viewer
    viewer.main_window = window
    viewer.undo_stack[:] = [_action("b"), _action("dir", mode="delete_external")]
    viewer.model = SimpleNamespace(images=list("ac"))
    viewer._unfiltered_images = list("abc")
    window._apply_image_filter = Mock()

    def teardown():
        if change == "close":
            notice.finish_pending_commit(window)
        else:
            window.viewer = SimpleNamespace(undo_stack=[_action("new")])

    window.tree = SimpleNamespace(refresh_pending_hidden=teardown)
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit([], ["b", "dir"])
    assert not viewer.undo_stack and window._pending_commit_worker is None
    window._apply_image_filter.assert_not_called()


def test_interrupted_offer_keeps_only_the_refused_photos(qapp, window, monkeypatch):
    viewer = window.viewer
    viewer.undo_stack.append(_action("b", "d"))
    viewer.model = SimpleNamespace(images=list("ace"))
    viewer._unfiltered_images = list("abcde")
    monkeypatch.setattr(notice, "offer_permanent_delete_async",
                        Mock(side_effect=RuntimeError("dialog closed")))
    worker = notice.commit_pending_in_background(window)
    worker.finished_with.emit(["b"], ["d"])
    assert not viewer.undo_stack and window._pending_commit_worker is None
    assert viewer.model.images == viewer._unfiltered_images == list("acde")
