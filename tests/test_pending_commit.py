"""Exercise both File menu delete workers with synthetic operations and a real event loop."""
from __future__ import annotations

from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt, Signal
from PySide6.QtWidgets import QWidget

from Imervue.gpu_image_view.actions import delete
from Imervue.gui import trash_failure_notice as notice
from Imervue.system import trash_ops


def _photos(names):
    return [f"album/{name}.jpg" for name in names]


def _delete(names):
    slots = ["abcdefgh".index(name) for name in names]
    return {"mode": "delete", "deleted_paths": _photos(names), "indices": slots,
            "folder_positions": dict(zip(_photos(names), slots, strict=True))}


@pytest.fixture
def batch(qapp, monkeypatch):
    window = QWidget()
    viewer = window.viewer = SimpleNamespace(
        main_window=window, model=SimpleNamespace(images=_photos("aceg")),
        _unfiltered_images=_photos("abcdefg"), undo_stack=[_delete("bd")],
        current_index=1, focused_tile_index=2, selected_tiles=set(_photos("c")),
        tile_grid_mode=True, update=Mock(), load_deep_zoom_image=Mock(),
    )
    run = SimpleNamespace(
        window=window, viewer=viewer, sent=[], asked=[], removed=[], threads=[], agree=True,
        refused=_photos("bd"), failed=_photos("d"), started=Event(), release=Event(),
    )
    run.release.set()

    def trash(paths, *_):
        run.sent.append(list(paths))
        return [p for p in paths if p not in run.refused], run.refused

    def ask(_parent, paths):
        run.threads.append(get_ident())
        run.asked.append(list(paths))
        return run.agree

    def remove(paths, *_):
        run.removed.append(list(paths))
        run.started.set()
        if not run.release.wait(5):
            raise TimeoutError("test did not release the worker")
        return [p for p in paths if p not in run.failed], run.failed

    monkeypatch.setattr(trash_ops, "trash_batch", trash)
    monkeypatch.setattr(trash_ops, "delete_outright", remove)
    monkeypatch.setattr(notice, "delete_outright", remove)
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", ask)
    try:
        yield run
    finally:
        run.release.set()
        for worker in window.findChildren(QThread):
            worker.wait()
        window.deleteLater()


def _finished(batch):
    return not batch.window.findChildren(QThread) and batch.window._pending_commit_worker is None


@pytest.mark.parametrize("rescan", [False, True])
@pytest.mark.parametrize(("agree", "refused", "failed", "live"), [
    (False, "", "", "aceg"), (False, "d", "", "acdeg"),
    (True, "bd", "", "aceg"), (True, "bd", "d", "acdeg"), (True, "bd", "bd", "abcdeg"),
])
def test_commit_reconciles_full_order_and_rebases_later_undo(
        batch, pump_until, rescan, agree, refused, failed, live):
    batch.agree, batch.refused, batch.failed = agree, _photos(refused), _photos(failed)
    viewer = batch.viewer
    notice.commit_pending_in_background(batch.window)
    later = _delete("f")
    viewer.undo_stack.append(later)
    if rescan:
        viewer._unfiltered_images = _photos("aceg")
    assert pump_until(lambda: _finished(batch))
    assert batch.sent == [_photos("bd")]
    assert batch.asked == ([_photos(refused)] if refused else [])
    assert batch.removed == (batch.asked if agree else [])
    assert batch.threads == [get_ident()] * len(batch.asked)
    assert viewer.undo_stack == [later] and viewer.undo_stack[0] is later
    assert viewer.model.images == _photos(live)
    assert viewer._unfiltered_images == _photos(live if rescan else live.replace("g", "fg"))
    assert viewer.model.images[viewer.current_index] == "album/c.jpg"
    assert viewer.model.images[viewer.focused_tile_index] == "album/e.jpg"
    assert viewer.selected_tiles == set(_photos("c"))
    viewer._unfiltered_images = viewer.model.images.copy()
    delete.undo_delete(viewer)
    assert viewer.model.images == _photos(live.replace("g", "fg"))


@pytest.mark.parametrize("state", ["wall", "zoom", "loading", "other"])
def test_kept_photos_use_current_folder_and_filter_without_reopening(batch, pump_until, state):
    viewer = batch.viewer
    batch.agree = False
    notice.commit_pending_in_background(batch.window)
    viewer._unfiltered_images = _photos("aceg")
    folder = "other" if state == "other" else "album"
    batch.window._current_view_folder = lambda: folder
    if state == "other":
        viewer._unfiltered_images = viewer.model.images = ["other/x.jpg", "other/y.jpg"]
    if state in ("zoom", "loading"):
        viewer.tile_grid_mode = False
        viewer.current_index = 0
        setattr(viewer, "_deep_zoom_path" if state == "zoom" else "_deep_zoom_loading",
                "album/c.jpg")
    applied = []

    def filter_images(mode):
        applied.append(mode)
        viewer.model.images = [p for p in viewer._unfiltered_images if p not in _photos("d")]

    batch.window._apply_image_filter = lambda: filter_images("wall")
    batch.window._reapply_filter_preserving_current = lambda: filter_images("zoom")
    assert pump_until(lambda: _finished(batch))
    if state == "other":
        assert not applied
        assert viewer.model.images == viewer._unfiltered_images == ["other/x.jpg", "other/y.jpg"]
    else:
        assert applied == ["wall" if state == "wall" else "zoom"]
        assert viewer.model.images == _photos("abceg")
        assert viewer._unfiltered_images == _photos("abcdeg")
        assert viewer.model.images[viewer.current_index] == "album/c.jpg"
        assert viewer.model.images[viewer.focused_tile_index] == "album/e.jpg"
    viewer.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("phase", ["trash", "permanent"])
def test_closing_consumes_both_results_once_without_refreshing_the_view(
        batch, pump_until, phase):
    viewer = batch.viewer
    batch.window._apply_image_filter = Mock()
    batch.release.clear()
    notice.commit_pending_in_background(batch.window)
    later = _delete("f")
    viewer.undo_stack.append(later)
    if phase == "permanent":
        assert pump_until(batch.started.is_set)
        assert delete.pending_deleted_paths(viewer.undo_stack) == set(_photos("bdf"))
        assert notice.commit_pending_in_background(batch.window) is None
    batch.release.set()
    notice.finish_pending_commit(batch.window)
    assert batch.removed == [_photos("bd")]
    assert viewer.undo_stack == [later]
    assert viewer._unfiltered_images == _photos("acdefg")
    assert not any(worker.isRunning() for worker in batch.window.findChildren(QThread))
    notice.finish_pending_commit(batch.window)
    # An outer event loop would dispatch these after closeEvent returned.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    for worker in batch.window.findChildren(QThread):
        QCoreApplication.sendPostedEvents(worker, QEvent.Type.DeferredDelete)
    assert pump_until(lambda: _finished(batch))
    assert batch.sent == batch.asked == batch.removed == [_photos("bd")]
    batch.window._apply_image_filter.assert_not_called()
    viewer.update.assert_not_called()


def test_close_inside_the_question_prevents_a_late_permanent_delete(
        batch, pump_until, monkeypatch):
    def close(parent, paths):
        batch.asked.append(list(paths))
        notice.finish_pending_commit(parent)
        return True

    monkeypatch.setattr(notice, "_ask_to_delete_permanently", close)
    notice.commit_pending_in_background(batch.window)
    assert pump_until(lambda: _finished(batch))
    assert batch.asked == [_photos("bd")] and not batch.removed
    assert not batch.viewer.undo_stack
    batch.viewer.update.assert_not_called()


def test_permanent_delete_skips_a_file_that_disappeared_after_the_question(
        batch, pump_until, monkeypatch):
    # trash_ops skips a missing path in both the removed and failed lists.
    monkeypatch.setattr(trash_ops, "delete_outright", lambda *_: ([], _photos("d")))
    notice.commit_pending_in_background(batch.window)
    assert pump_until(lambda: _finished(batch))
    assert batch.asked == [_photos("bd")]
    assert batch.viewer.model.images == _photos("acdeg")
    assert batch.viewer._unfiltered_images == _photos("acdefg")


def test_failure_to_start_permanent_delete_keeps_the_photos(batch, pump_until, monkeypatch):
    batch.refused = _photos("d")
    monkeypatch.setattr(trash_ops.PermanentDeleteWorker, "start",
                        Mock(side_effect=RuntimeError("unavailable")))
    notice.commit_pending_in_background(batch.window)
    assert pump_until(lambda: _finished(batch))
    assert batch.asked == [_photos("d")] and not batch.removed
    assert batch.viewer.model.images == _photos("acdeg")
    assert batch.viewer._unfiltered_images == _photos("acdefg")
    assert not batch.viewer.undo_stack


@pytest.mark.parametrize("phase", ["trash", "permanent"])
def test_a_result_before_thread_exit_does_not_release_ownership(
        batch, pump_until, phase, monkeypatch):
    name = "FileDeleteWorker" if phase == "trash" else "PermanentDeleteWorker"
    seen = Event()
    release = Event()

    class LateExit(getattr(trash_ops, name)):
        result_sent = Signal()

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.result_sent.connect(seen.set, Qt.ConnectionType.QueuedConnection)

        def run(self):
            super().run()
            self.result_sent.emit()
            release.wait(5)

    monkeypatch.setattr(trash_ops, name, LateExit)
    notice.commit_pending_in_background(batch.window)
    try:
        assert pump_until(seen.is_set)
        assert delete.pending_deleted_paths(batch.viewer.undo_stack) == set(_photos("bd"))
        assert batch.window._pending_commit_worker is not None
        assert notice.commit_pending_in_background(batch.window) is None
    finally:
        release.set()
    assert pump_until(lambda: _finished(batch))
    assert batch.viewer.model.images == _photos("acdeg")
