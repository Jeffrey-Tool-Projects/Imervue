"""Tree disk requests must keep their original identities across the queue and retry."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread

from Imervue.gpu_image_view.actions import delete_observation
from Imervue.gui import deletion_notice
from Imervue.gui import trash_failure_notice as notice
from Imervue.gui.file_tree_trash import _TrashRequest
from Imervue.system import trash_ops
from tests.test_file_tree_multiselect import _make_tree


def _swap(run, name, *, folder=False):
    path = Path(name)
    assert path.resolve().is_relative_to(run.root)
    before = path.stat()
    path.rename(path.with_suffix(".original"))
    if folder:
        path.mkdir()
    else:
        path.write_bytes(b"other")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


@pytest.fixture
def disk(tmp_path, qapp, monkeypatch, pump_until):
    files = [tmp_path / f"{n}.jpg" for n in range(4)]
    for path in files:
        path.write_bytes(b"photo")
    tree, main, _ = _make_tree(files)
    monkeypatch.setattr(tree._tree_state, "save", Mock())
    main.viewer.undo_stack = []
    run = SimpleNamespace(
        tree=tree, main=main, root=tmp_path, paths=list(map(str, files)), refused=set(),
        sent=[], removed=[], asked=[], reviews=[], warnings=[], calls=[], callbacks=[],
        entered=Event(), release=Event(), before=None, during=None, gui=get_ident(),
    )
    run.release.set()
    trash = trash_ops.trash_batch
    delete = trash_ops.delete_outright

    def dispatch(paths, *args, **kwargs):
        run.calls.append(("bin", list(paths), kwargs.get("guard"), get_ident()))
        run.entered.set()
        if not run.release.wait(5):
            raise TimeoutError("test did not release the worker")
        if run.before:
            run.before()
        return trash(paths, *args, **kwargs)

    def retry(paths, *args, **kwargs):
        run.calls.append(("retry", list(paths), kwargs.get("guard"), get_ident()))
        return delete(paths, *args, **kwargs)

    def ask(_parent, paths):
        run.asked.append(list(paths))
        if run.during:
            run.during()
        return True

    def warn(message, *, action=None):
        run.warnings.append(message)
        if action:
            action[1]()

    def review(parent, title, message, paths, confirm_label):
        run.reviews.append((sorted(paths), confirm_label, get_ident()))
        return False

    main.toast.warning = warn
    monkeypatch.setattr(deletion_notice, "confirm_paths", review)
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", ask)
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda p: p not in run.refused)
    monkeypatch.setattr(trash_ops, "_trash_many", lambda paths: run.sent.append(list(paths)))
    monkeypatch.setattr(trash_ops, "_remove_outright", run.removed.append)
    monkeypatch.setattr(trash_ops, "_unlink_chunk", lambda paths, *, guard=None:
                        trash_ops._each(paths, run.removed.append, guard))
    monkeypatch.setattr(trash_ops, "trash_batch", dispatch)
    monkeypatch.setattr(trash_ops, "delete_outright", retry)
    monkeypatch.setattr(notice, "delete_outright", retry)
    try:
        yield run
    finally:
        run.release.set()
        for worker in tree.findChildren(QThread):
            assert worker.wait(5000)
        tree.shutdown()
        _after_close(tree)
        assert pump_until(lambda: _idle(run))
        tree.deleteLater()


def _after_close(tree):
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    for worker in tree.findChildren(QThread):
        assert not worker.isRunning()
        QCoreApplication.sendPostedEvents(worker, QEvent.Type.DeferredDelete)


def _idle(run):
    return not run.tree._trash_workers and not run.tree.findChildren(QThread)


def _submit(run, *paths):
    run.tree._trash_in_background(_TrashRequest(paths, run.callbacks.append))


@pytest.mark.parametrize("folder", [False, True])
@pytest.mark.parametrize("direct", [False, True])
def test_replacement_before_the_shell_is_never_a_delete_target(disk, pump_until, folder, direct):
    first = disk.paths[0]
    disk.before = lambda: _swap(disk, first, folder=folder)
    if direct:
        _submit(disk, first)
    else:
        disk.tree._delete_path(first)
    assert pump_until(lambda: _idle(disk))
    assert not disk.sent and not disk.asked and not disk.removed
    assert disk.reviews == [([first], None, disk.gui)]
    assert len(disk.warnings) == 1 and not disk.main.toast.calls


def test_mixed_selection_observes_loose_files_before_plugins_can_replace_them(disk, pump_until):
    photo, loose = disk.paths[:2]
    viewer = disk.main.viewer
    viewer.model.images = [photo]
    viewer.tile_textures = {}
    viewer.tile_grid_mode = True
    viewer.update = Mock()
    disk.main.plugin_manager = SimpleNamespace(
        dispatch_image_deleted=lambda *_: _swap(disk, loose),
    )
    disk.tree._delete_paths([photo, loose])
    assert pump_until(lambda: _idle(disk))
    assert not disk.sent and not disk.removed
    assert disk.reviews == [([loose], None, disk.gui)]
    assert viewer.undo_stack[0]["deleted_paths"] == [photo]
    assert disk.main.toast.calls == [("info", "Moved 1 items to trash")]


@pytest.mark.parametrize("closing", [False, True])
def test_mixed_selection_reserves_loose_children_before_a_nested_command(
    disk, monkeypatch, pump_until, closing
):
    folder = disk.root / "album"
    folder.mkdir()
    loose = folder / "item.jpg"
    loose.write_bytes(b"photo")
    photo = disk.paths[0]
    viewer = disk.main.viewer
    viewer.model.images = [photo]
    viewer.tile_textures = {}
    viewer.tile_grid_mode = True
    viewer.update = Mock()
    monkeypatch.setattr(disk.tree, "refresh_pending_hidden", Mock())

    def nested(*_):
        disk.tree._delete_path(str(folder))
        _swap(disk, str(loose))
        if closing:
            disk.tree.shutdown()

    disk.main.plugin_manager = SimpleNamespace(dispatch_image_deleted=nested)
    disk.tree._delete_paths([photo, str(loose)])
    assert pump_until(lambda: _idle(disk))
    assert [action["deleted_paths"] for action in viewer.undo_stack] == [[photo]]
    assert not disk.sent and not disk.removed
    assert disk.reviews == [([str(loose)], None, disk.gui)]
    assert len(disk.warnings) == (1 if closing else 2)


def test_startup_error_releases_bulk_observation_without_waiting(disk, monkeypatch):
    pending = []
    watches = SimpleNamespace(add=lambda _: True, close=Mock())
    monkeypatch.setattr(delete_observation.delete_watch, "new_watches", lambda: watches)
    monkeypatch.setattr(delete_observation, "_SYNC_LIMIT", 0)
    monkeypatch.setattr(delete_observation, "_submit", pending.append)
    monkeypatch.setattr(trash_ops, "FileDeleteWorker", Mock(side_effect=RuntimeError))
    _submit(disk, *disk.paths)
    batch, = pending
    assert batch.cancelled.is_set() and batch.finished.is_set()
    watches.close.assert_called_once()
    assert not disk.calls and not disk.asked and not disk.tree._trash_keys
    assert len(disk.warnings) == 1 and disk.callbacks == [[]]


def test_unverifiable_mark_is_reported_separately_from_a_refused_retry(disk, pump_until):
    unverified, refused = disk.paths[:2]
    disk.main.viewer._tile_file_signatures = {unverified: (-1, 0)}
    disk.refused.add(refused)
    _submit(disk, unverified, refused)
    assert pump_until(lambda: _idle(disk))
    assert not disk.sent and disk.asked == [[refused]] and disk.removed == [refused]
    assert disk.reviews == [([unverified], None, disk.gui)]


def test_refusal_question_cannot_authorize_a_replacement_and_reuses_guard(disk, pump_until):
    first, second = disk.paths[:2]
    disk.refused.update((first, second))
    disk.during = lambda: _swap(disk, first)
    _submit(disk, first, second)
    assert pump_until(lambda: _idle(disk))
    assert disk.asked == [[first, second]]
    assert disk.removed == [second] and disk.callbacks == [[second]]
    assert disk.reviews == [([first], None, disk.gui)]
    assert len(disk.warnings) == 1
    before, retry = disk.calls
    assert before[2] is not None and retry[2] is before[2]


@pytest.mark.parametrize("permanent", [False, True])
def test_new_companion_is_reported_while_unchanged_photo_can_go(disk, pump_until, permanent):
    photo = disk.paths[0]
    side = Path(photo).with_suffix(".xmp")
    if permanent:
        disk.refused.add(photo)
    disk.before = lambda: side.write_bytes(b"late edit")
    _submit(disk, photo)
    assert pump_until(lambda: _idle(disk))
    assert disk.callbacks == [[photo]]
    assert disk.sent == ([] if permanent else [[photo]])
    assert disk.removed == ([photo] if permanent else [])
    assert disk.reviews == [([str(side)], None, disk.gui)]
    assert len(disk.warnings) == 1


@pytest.mark.parametrize("closing", [False, True])
def test_queued_names_share_a_shell_batch_but_keep_their_admission_marks(
    disk, pump_until, closing
):
    first, second, third = disk.paths[:3]
    disk.release.clear()
    _submit(disk, first)
    assert pump_until(disk.entered.is_set)
    disk.tree._delete_path(second)
    _submit(disk, third)
    _swap(disk, second)
    if closing:
        _swap(disk, first)
    disk.release.set()
    if closing:
        disk.tree.shutdown()
        _after_close(disk.tree)
    assert pump_until(lambda: _idle(disk))
    assert [call[1] for call in disk.calls] == [[first], [second, third]]
    assert all(call[2] is not None for call in disk.calls)
    assert (disk.calls[-1][3] == disk.gui) is closing
    assert disk.sent == ([[third]] if closing else [[first], [third]])
    assert disk.callbacks == ([] if closing else [[first], [third]])
    protected = [first, second] if closing else [second]
    assert disk.reviews == [(protected, None, disk.gui)]
    assert len(disk.warnings) == int(not closing)
    assert not disk.asked and not disk.removed and not disk.tree._trash_keys
