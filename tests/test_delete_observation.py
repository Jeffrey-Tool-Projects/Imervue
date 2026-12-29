"""Deletion authority starts at the user's mark, including for delayed batches."""
from __future__ import annotations

import os
import stat
import sys
import threading
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.gpu_image_view.actions.delete import record_delete_undo, undo_delete
from Imervue.system import deletion_guard


def _viewer():
    return SimpleNamespace(model=SimpleNamespace(images=[]), undo_stack=[], current_index=0,
                           update=Mock(), _tile_file_signatures={})


def _mark(view, paths, mode="delete"):
    action = {"mode": mode, "deleted_paths": paths, "restored": False}
    record_delete_undo(view, action)
    return action


def _write(root, name, data=b"photo"):
    path = root / name
    path.write_bytes(data)
    return str(path)


@pytest.mark.parametrize("folder", [False, True])
def test_mark_freezes_original_identity_before_a_replacement(tmp_path, folder):
    path = tmp_path / "photo.jpg"
    if folder:
        path.mkdir()
    else:
        path.write_bytes(b"photo")
    original = deletion_guard.capture(str(path))
    view = _viewer()
    action = _mark(view, [str(path)], "delete_external" if folder else "delete")
    path.rename(tmp_path / "original")
    if folder:
        path.mkdir()
    else:
        path.write_bytes(b"other")

    assert action["observations"] == {str(path): original}
    guard = deletion_guard.DeletionGuard(action["observations"])
    guard.prepare([str(path)])
    assert not guard.allows(str(path))
    assert str(path) in guard.protected


def test_mark_freezes_existing_and_absent_sidecars_once_per_path(tmp_path, monkeypatch):
    path = _write(tmp_path, "photo.jpg")
    sidecar = _write(tmp_path, "photo.jpg.xmp")
    capture = Mock(wraps=deletion_guard.capture)
    monkeypatch.setattr(deletion_guard, "capture", capture)
    view = _viewer()
    action = _mark(view, [path, path])
    capture.assert_called_once_with(path)
    assert list(action["observations"]) == [path]

    Path(sidecar).write_bytes(b"new edit")
    new = _write(tmp_path, "photo.xmp")
    guard = deletion_guard.DeletionGuard(action["observations"])
    guard.prepare([path])
    assert guard.allows(path)
    assert not guard.allows(sidecar)
    assert not guard.allows(new)
    undo_delete(view)
    capture.assert_called_once_with(path)


def test_missing_at_mark_never_authorizes_a_later_arrival(tmp_path):
    path = str(tmp_path / "late.jpg")
    action = _mark(_viewer(), [path])
    Path(path).write_bytes(b"later")
    guard = deletion_guard.DeletionGuard(action["observations"])
    guard.prepare([path])
    assert not guard.allows(path)
    assert path in guard.protected


def test_preexisting_observations_are_never_replaced_when_recorded_again(tmp_path):
    path = _write(tmp_path, "photo.jpg")
    before = {path: deletion_guard.capture(path)}
    Path(path).write_bytes(b"changed")
    action = {"mode": "delete", "deleted_paths": [path], "observations": before}
    record_delete_undo(_viewer(), action)
    assert action["observations"] is before


def test_cached_image_is_not_authority_for_a_directory_now_holding_the_name(tmp_path):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    path = _write(tmp_path, "photo.jpg")
    view = _viewer()
    view._tile_file_signatures[path] = (5, os.stat(path).st_mtime_ns, ".jpg")
    Path(path).rename(tmp_path / "old.jpg")
    Path(path).mkdir()
    action = _mark(view, [path])
    guard = guard_for([action])
    guard.prepare([path])
    assert not guard.allows(path)
    assert path in guard.protected


@pytest.mark.parametrize(("signature", "current", "allowed"), [
    ((5, 10), (0, 7), True),
    ((5, 10, ".jpg"), (0, 7), True),
    ((5, 11), (0, 7), False),
    ((5, 10, ".jpg", (0, 7)), (0, 7), True),
    ((5, 10, ".jpg", (0, 7)), (0, 8), False),
    ((5, 10, ".jpg", (0, 7)), (1, 7), False),
    ((5, 10, ".jpg", (0, 7)), (1, 0), True),
    ((5, 10, ".jpg", (0, 0)), (1, 7), True),
    ((5, 10, ".jpg", None), (1, 7), True),
    ((5, 11, ".jpg", (0, 7)), (0, 7), False),
])
def test_mark_compares_the_displayed_version_with_the_captured_entry(
        monkeypatch, signature, current, allowed):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    path = "preview.jpg"
    entry = deletion_guard.FileIdentity(stat.S_IFREG, *current, 5, 10, 11, None)
    capture = Mock(return_value=deletion_guard.DeletionSnapshot(path, entry, ()))
    monkeypatch.setattr(deletion_guard, "capture", capture)
    monkeypatch.setattr(deletion_guard, "_identity", lambda _p: entry)
    view = _viewer()
    view._tile_file_signatures[path] = signature
    guard = guard_for([_mark(view, [path])])
    guard.prepare([path])
    assert guard.allows(path) is allowed
    assert guard.protected == (set() if allowed else {path})
    capture.assert_called_once_with(path)


@pytest.mark.parametrize(("wall", "frame", "watched", "tile", "allowed"), [
    (False, "full", 7, None, False),
    (False, "full", 7, 8, False),
    (False, "full", 8, 7, True),
    (False, "preview", 7, 8, False),
    (False, None, 8, 7, False),
    (True, "full", 8, 7, False),
    (True, "full", 7, 8, True),
    (False, (5, 10, ".jpg", (0, 7)), 8, 8, False),
    (False, (5, 10, ".jpg", (0, 8)), 7, 7, True),
    (False, (5, 10, ".jpg"), 7, 8, False),
    (True, (5, 10, ".jpg", (0, 8)), 8, 7, False),
])
def test_mark_uses_the_displayed_photo_during_zoom_and_on_return_to_the_wall(
        qapp, monkeypatch, wall, frame, watched, tile, allowed):
    from Imervue.gpu_image_view import shown_file_watch
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    path = "renamed.jpg"
    current = deletion_guard.FileIdentity(stat.S_IFREG, 0, 8, 5, 10, 11, None)
    monkeypatch.setattr(deletion_guard, "_identity", lambda _p: current)
    read = Mock(return_value=(5, 10, ".jpg", (0, watched)))
    monkeypatch.setattr(shown_file_watch, "file_signature", read)
    view = _viewer()
    view.tile_grid_mode = wall
    view.deep_zoom = SimpleNamespace(source_signature=frame) if isinstance(frame, tuple) else frame
    view._deep_zoom_loading = None if frame == "full" else path
    view._deep_zoom_path = path
    if tile is not None:
        view._tile_file_signatures[path] = (5, 10, ".jpg", (0, tile))
    watch = view._shown_file_watch = shown_file_watch.ShownFileWatch(lambda _p: True, Mock())
    try:
        watch.follow("prior.jpg")
        watch.rename("prior.jpg", path)
        guard = guard_for([_mark(view, [path])])
        guard.prepare([path])
        assert guard.allows(path) is allowed
        read.assert_called_once_with("prior.jpg")
    finally:
        watch.follow(None)
        watch.deleteLater()


@pytest.mark.parametrize(("tab", "displayed"), [(0, 7), (1, 8), (2, 8)])
@pytest.mark.parametrize("on_disk", [7, 8])
def test_list_under_another_tab_cannot_authorize_a_restored_file(
        monkeypatch, tab, displayed, on_disk):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    path = "photo.jpg"
    old = (5, 10, ".jpg", (0, 7))
    active = (5, 10, ".jpg", (0, 8))
    view = _viewer()
    view.main_window = SimpleNamespace(
        _main_tabs=SimpleNamespace(currentIndex=lambda: tab),
        _view_stack=SimpleNamespace(currentIndex=lambda: 1),
        image_list_view=SimpleNamespace(preview_signatures=lambda _paths: {path: old}))
    view._tile_file_signatures[path] = active
    view._deep_zoom_path = path
    view.deep_zoom = SimpleNamespace(source_signature=active)
    current = deletion_guard.FileIdentity(stat.S_IFREG, 0, on_disk, 5, 10, 11, None)
    monkeypatch.setattr(deletion_guard, "_identity", lambda _p: current)
    for wall in (False, True):
        view.tile_grid_mode = wall
        guard = guard_for([_mark(view, [path])])
        guard.prepare([path])
        assert guard.allows(path) is (on_disk == displayed)


def test_small_mark_freezes_only_selected_versions_before_the_first_capture(monkeypatch):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    class OnlyLookups(dict):
        def __iter__(self):
            pytest.fail("A small mark must not copy the entire wall")

        keys = items = values = __iter__

    view = _viewer()
    first, second = "first.jpg", "second.jpg"
    current = deletion_guard.FileIdentity(stat.S_IFREG, 0, 8, 5, 10, 11, None)
    view._tile_file_signatures = OnlyLookups({second: (5, 10, ".jpg", (0, 7))})

    def capture(path):
        if path == first:
            view._tile_file_signatures[second] = (5, 10, ".jpg", (0, 8))
        return deletion_guard.DeletionSnapshot(path, current, ())

    monkeypatch.setattr(deletion_guard, "capture", capture)
    guard = guard_for([_mark(view, [first, second])])
    assert guard.prepare([first, second]) == {first}


def test_guard_combines_active_paths_and_denies_missing_or_conflicting_marks(tmp_path):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    a, b, c, d, e = (_write(tmp_path, name) for name in "abcde")
    view = _viewer()
    first = _mark(view, [a, b])
    first["deleted_paths"].remove(b)
    first["observations"][b] = Mock(side_effect=AssertionError("detached mark"))
    restored = _mark(view, [b])
    restored["restored"] = True
    restored["observations"][b] = Mock(side_effect=AssertionError("restored mark"))
    Path(a).write_bytes(b"changed")
    current = _mark(view, [a, b, c, d])
    del current["observations"][c]
    legacy = {"mode": "delete_external", "deleted_paths": [e]}
    assert guard_for([legacy]) is None
    guard = guard_for(iter([first, restored, current, legacy]))
    guard.prepare([a, b, c, d, e])
    assert guard.allows(b) and guard.allows(d)
    assert not guard.allows(a) and not guard.allows(c) and not guard.allows(e)
    first["observations"][b].assert_not_called()
    restored["observations"][b].assert_not_called()


@pytest.fixture
def watch_support(monkeypatch):
    if os.name == "nt" or sys.platform == "linux":
        return
    from Imervue.gpu_image_view.actions import delete_watch

    def watch():
        names = {}

        def entries(directory):
            return {(p.name, p.stat().st_ino) for p in Path(directory).iterdir()}

        def add(directory):
            names[directory] = entries(directory)
            return True

        return SimpleNamespace(add=add, close=names.clear,
                               unchanged=lambda path: entries(path) == names[path])

    monkeypatch.setattr(delete_watch, "new_watches", watch)


@pytest.fixture
def readers(monkeypatch):
    from Imervue.gpu_image_view.actions import delete_observation as observation

    readers = []

    def reader(**kwargs):
        thread = threading.Thread(**kwargs)
        readers.append(thread)
        return thread

    monkeypatch.setattr(observation, "Thread", reader)
    try:
        yield readers
    finally:
        for thread in readers:
            thread.join(5)
            assert not thread.is_alive()


@pytest.fixture
def delayed(tmp_path, monkeypatch, readers, watch_support):
    from Imervue.gpu_image_view.actions import delete_observation as observation

    paths = [_write(tmp_path, f"p-{i}.jpg") for i in range(20)]
    entered, release = threading.Event(), threading.Event()
    calls = []
    original = deletion_guard.capture

    def hold(path):
        if threading.current_thread() is threading.main_thread():
            raise AssertionError("bulk capture on the GUI thread")
        calls.append(path)
        entered.set()
        if not release.wait(5):
            raise TimeoutError("test did not release the reader")
        return original(path)

    monkeypatch.setattr(deletion_guard, "capture", hold)
    try:
        yield SimpleNamespace(paths=paths, calls=calls, entered=entered, readers=readers,
                              release=release, module=observation)
    finally:
        release.set()


def test_bulk_mark_and_guard_creation_do_not_wait_for_disk(delayed):
    d = delayed
    view = _viewer()
    action = _mark(view, d.paths)
    assert d.entered.wait(3)
    assert d.calls == d.paths[:1]
    sources = action["observations"]
    assert set(sources) == set(d.paths) and all(map(callable, sources.values()))
    assert deepcopy(action) == action
    guard = d.module.guard_for([action])
    assert not d.release.is_set()
    d.release.set()
    assert guard.prepare(d.paths) == set(d.paths)
    assert all(guard.allows(path) for path in d.paths)
    assert d.calls == d.paths


def test_bulk_mark_keeps_list_conflicts_after_the_rows_are_removed(delayed):
    view = _viewer()
    changed, conflict = delayed.paths[-2:]
    versions = {changed: (1, 2, ".jpg"), conflict: None}
    view.main_window = SimpleNamespace(
        _view_stack=SimpleNamespace(currentIndex=lambda: 1),
        image_list_view=SimpleNamespace(preview_signatures=lambda _paths: versions))
    action = _mark(view, delayed.paths)
    assert delayed.entered.wait(3)
    versions.clear()
    delayed.release.set()
    guard = delayed.module.guard_for([action])
    assert guard.prepare(delayed.paths) == set(delayed.paths[:-2])
    assert all(guard.allows(path) for path in delayed.paths[:-2])
    assert not guard.allows(changed) and not guard.allows(conflict)
    assert guard.protected == {changed, conflict}


def test_undo_cancels_active_and_queued_reads_without_waiting(delayed):
    d = delayed
    view = _viewer()
    first = _mark(view, d.paths)
    assert d.entered.wait(3)
    second = _mark(view, d.paths, "delete_external")
    assert len(d.readers) == 1
    undo_delete(view)
    undo_delete(view)
    assert view.undo_stack == []
    assert all(action["observations"][d.paths[-1]]() is None for action in (first, second))
    d.release.set()
    d.readers[0].join(5)
    assert d.calls == d.paths[:1]


def test_undo_keeps_completed_snapshots_resolvable(delayed):
    view = _viewer()
    action = _mark(view, delayed.paths, "delete_external")
    assert delayed.entered.wait(3)
    source = action["observations"][delayed.paths[-1]]
    delayed.release.set()
    snapshot = source()
    assert snapshot is not None
    undo_delete(view)
    assert source() is snapshot


def test_undo_does_not_cancel_a_pending_sibling_split_out_after_a_purge(delayed):
    view = _viewer()
    action = _mark(view, delayed.paths, "delete_external")
    assert delayed.entered.wait(3)
    path = action["deleted_paths"].pop()
    source = action["observations"].pop(path)
    view.undo_stack.append({"mode": "delete_external", "deleted_paths": [path],
                            "observations": {path: source}})
    undo_delete(view)
    assert view.undo_stack == [action]
    delayed.release.set()
    guard = delayed.module.guard_for([action])
    assert guard.prepare(action["deleted_paths"]) == set(action["deleted_paths"])
    assert all(guard.allows(p) for p in action["deleted_paths"])


def test_bin_restore_releases_unrelated_batch_but_keeps_split_siblings(delayed, qapp):
    from Imervue.gui.recycle_bin_dialog import RecycleBinDialog

    view = _viewer()
    first = _mark(view, delayed.paths[:10], "delete_external")
    assert delayed.entered.wait(3)
    second = _mark(view, delayed.paths[10:], "delete_external")
    unrelated = second["observations"][delayed.paths[-1]]
    path = first["deleted_paths"].pop()
    source = first["observations"].pop(path)
    recovery = {"mode": "delete_external", "deleted_paths": [path],
                "observations": {path: source}}
    view.undo_stack.append(recovery)
    dialog = RecycleBinDialog(view)
    try:
        selected = {path, *second["deleted_paths"]}
        for i in range(dialog._tree.topLevelItemCount()):
            item = dialog._tree.topLevelItem(i)
            item.setSelected(item.text(1) in selected)
        dialog._restore_selected()
        assert all(not a.get("observations") for a in (recovery, second))
    finally:
        delayed.release.set()
        dialog.deleteLater()
    guard = delayed.module.guard_for(view.undo_stack)
    assert guard.prepare(first["deleted_paths"]) == set(first["deleted_paths"])
    assert unrelated() is None
    assert delayed.calls == delayed.paths[:10]


def test_parent_change_prevents_late_same_size_substitution(delayed, tmp_path):
    d = delayed
    path = d.paths[-1]
    other = _write(tmp_path, "already-here.jpg", b"other")
    original = os.stat(path)
    os.utime(other, ns=(original.st_atime_ns, original.st_mtime_ns))
    action = _mark(_viewer(), d.paths)
    assert d.entered.wait(3)
    os.replace(other, path)
    d.release.set()
    guard = d.module.guard_for([action])
    guard.prepare([path])
    assert not guard.allows(path)
    assert path in guard.protected


def test_copied_thumbnail_signature_blocks_an_older_different_file(delayed):
    d = delayed
    path = d.paths[-1]
    view = _viewer()
    view._tile_file_signatures[path] = (123, 456, ".jpg")
    action = _mark(view, d.paths)
    assert d.entered.wait(3)
    view._tile_file_signatures.clear()
    d.release.set()
    guard = d.module.guard_for([action])
    guard.prepare(d.paths)
    assert guard.allows(d.paths[0])
    assert not guard.allows(path)


def test_delayed_mark_keeps_the_id_visible_before_the_new_preview_lands(delayed, monkeypatch):
    d = delayed
    path = d.paths[-1]
    replacement = deletion_guard.FileIdentity(stat.S_IFREG, 0, 8, 5, 10, 11, None)
    lookup = deletion_guard._identity
    monkeypatch.setattr(deletion_guard, "_identity",
                        lambda p: replacement if p == path else lookup(p))
    view = _viewer()
    view._tile_file_signatures[path] = (5, 10, ".jpg", (0, 7))
    action = _mark(view, d.paths)
    assert d.entered.wait(3)
    view._tile_file_signatures[path] = (5, 10, ".jpg", (0, 8))
    d.release.set()
    guard = d.module.guard_for([action])
    assert guard.prepare(d.paths) == set(d.paths) - {path}
    assert not guard.allows(path) and guard.protected == {path}
    assert all(guard.allows(p) for p in d.paths[:-1])


def test_failed_reader_start_cannot_grant_permission(tmp_path, monkeypatch, watch_support):
    from Imervue.gpu_image_view.actions import delete_observation as observation

    paths = [_write(tmp_path, str(i)) for i in range(20)]
    monkeypatch.setattr(observation, "Thread", Mock(side_effect=RuntimeError("worker unavailable")))
    action = _mark(_viewer(), paths)
    guard = observation.guard_for([action])
    assert not guard.prepare(paths)
    assert not any(guard.allows(path) for path in paths)


@pytest.mark.parametrize("count", [1, 20])
def test_capture_error_is_closed_and_does_not_strand_other_rows(tmp_path, monkeypatch, count, readers):
    from Imervue.gpu_image_view.actions import delete_observation as observation

    paths = [_write(tmp_path, str(i)) for i in range(count)]
    original = deletion_guard.capture

    def fail(path):
        if path == paths[0]:
            raise OSError("unreadable")
        return original(path)

    monkeypatch.setattr(deletion_guard, "capture", fail)
    action = _mark(_viewer(), paths)
    guard = observation.guard_for([action])
    guard.prepare(paths)
    assert not guard.allows(paths[0])
    assert all(guard.allows(p) for p in paths[1:])


@pytest.mark.parametrize("count", [1, 32, 64, 128])
def test_just_created_files_can_be_marked_without_a_populated_cache(tmp_path, readers, count):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    view = _viewer()
    view._tile_file_signatures = None
    paths = [_write(tmp_path, f"fresh-{i}.jpg") for i in range(count)]
    action = _mark(view, paths)
    guard = guard_for([action])
    assert guard.prepare(paths) == set(paths)
    assert all(guard.allows(p) for p in paths)


@pytest.mark.parametrize(("folders", "per_folder"), [(9, 1), (20, 2), (100, 6), (256, 2)])
def test_many_local_parents_preserve_all_marked_files(tmp_path, readers, folders, per_folder):
    from Imervue.gpu_image_view.actions.delete_observation import guard_for

    roots = [tmp_path / str(i) for i in range(folders)]
    for root in roots:
        root.mkdir()
    paths = [_write(root, f"{i}.jpg") for i in range(per_folder) for root in roots]
    action = _mark(_viewer(), paths)
    guard = guard_for([action])
    assert guard.prepare(paths) == set(paths)
    assert all(guard.allows(p) for p in paths)


def test_directory_change_affects_only_its_own_group(tmp_path, delayed):
    d = delayed
    stable = tmp_path / "stable"
    stable.mkdir()
    sibling = _write(stable, "unchanged.jpg")
    action = _mark(_viewer(), [*d.paths, sibling])
    assert d.entered.wait(3)
    _write(tmp_path, "added.jpg")
    d.release.set()
    guard = d.module.guard_for([action])
    assert guard.prepare([d.paths[0], sibling]) == {sibling}
    assert guard.allows(sibling)
    assert not guard.allows(d.paths[0])


def test_timeout_leaves_the_entire_pending_batch_protected(delayed, monkeypatch):
    d = delayed
    action = _mark(_viewer(), d.paths)
    assert d.entered.wait(3)
    monkeypatch.setattr(d.module, "_WAIT_SECONDS", 0)
    guard = d.module.guard_for([action])
    assert not guard.prepare(d.paths)
    d.release.set()
    assert not any(guard.allows(p) for p in d.paths)


@pytest.mark.skipif(os.name != "nt" and sys.platform != "linux", reason="Needs native notifications")
def test_replacement_is_caught_even_with_identical_parent_timestamps(
        delayed, tmp_path, monkeypatch):
    d = delayed
    path = d.paths[0]
    other = _write(tmp_path, "prior.jpg", b"other")
    monkeypatch.setattr(d.module, "_directory_stamp", lambda directory: (1, 2, 3, 4))
    monkeypatch.setattr(d.module, "_newer", lambda *args: False)
    action = _mark(_viewer(), d.paths)
    assert d.entered.wait(3)
    os.replace(other, path)
    d.release.set()
    guard = d.module.guard_for([action])
    assert not guard.prepare([path])
    assert not guard.allows(path)


@pytest.fixture
def handles(monkeypatch):
    if os.name != "nt":
        pytest.skip("Win32 short-lived directory notifications")
    from Imervue.gpu_image_view.actions import delete_watch

    kernel = delete_watch._kernel()
    start, close = kernel.FindFirstChangeNotificationW, kernel.FindCloseChangeNotification
    opened, closed = [], []

    def record_start(*args):
        handle = start(*args)
        opened.append(handle)
        return handle

    def record_close(handle):
        result = close(handle)
        closed.append((handle, bool(result)))
        return result

    monkeypatch.setattr(kernel, "FindFirstChangeNotificationW", record_start)
    monkeypatch.setattr(kernel, "FindCloseChangeNotification", record_close)
    return SimpleNamespace(opened=opened, closed=closed)


def test_cancel_closes_the_live_handle_before_the_delayed_reader_exits(handles, delayed):
    d = delayed
    view = _viewer()
    _mark(view, d.paths, "delete_external")
    assert d.entered.wait(3)
    assert len(handles.opened) == 1 and not handles.closed
    undo_delete(view)
    assert handles.closed == [(handles.opened[0], True)]
    assert not d.release.is_set()
    d.release.set()
    d.readers[0].join(5)
    assert handles.closed == [(handles.opened[0], True)]


def test_readers_close_all_real_handles_on_completion_and_failed_start(
        handles, readers, tmp_path, monkeypatch):
    from Imervue.gpu_image_view.actions import delete_observation as observation

    album = tmp_path / "album"
    album.mkdir()
    paths = [_write(album, f"{i}.jpg") for i in range(32)]
    for _ in range(8):
        action = _mark(_viewer(), paths)
        guard = observation.guard_for([action])
        assert guard.prepare(paths) == set(paths)
        readers[-1].join(5)
    monkeypatch.setattr(observation, "Thread", Mock(side_effect=RuntimeError("start failed")))
    failed = _mark(_viewer(), paths)
    assert not observation.guard_for([failed]).prepare(paths)
    assert len(handles.opened) == 9
    assert handles.closed == [(handle, True) for handle in handles.opened]
    album.rename(tmp_path / "renamed")


def test_local_watch_budget_exhaustion_preserves_exact_marks(handles, tmp_path, monkeypatch, readers):
    from Imervue.gpu_image_view.actions import delete_observation as observation, delete_watch

    monkeypatch.setattr(delete_watch, "_slots", threading.BoundedSemaphore(1))
    folder = tmp_path / "overflow"
    folder.mkdir()
    primary = tmp_path / "primary"
    primary.mkdir()
    paths = [_write(primary, f"{i}.jpg") for i in range(12)]
    overflow = _write(folder, "same.jpg")
    sidecar = _write(folder, "same.xmp")
    replacement = _write(folder, "prior.jpg", b"other")
    action = _mark(_viewer(), [overflow, *paths])
    os.replace(replacement, overflow)
    Path(sidecar).write_bytes(b"edited")
    guard = observation.guard_for([action])
    assert guard.prepare([*paths, overflow]) == {*paths, overflow}
    assert all(guard.allows(p) for p in paths)
    assert not guard.allows(overflow)
    assert not guard.allows(sidecar)
    assert len(handles.opened) == 1
    assert handles.closed == [(handles.opened[0], True)]


def test_windows_startup_exception_releases_prior_handle_and_both_slots(
        handles, tmp_path, monkeypatch, readers):
    from Imervue.gpu_image_view.actions import delete_observation as observation, delete_watch

    kernel = delete_watch._kernel()
    start = kernel.FindFirstChangeNotificationW
    slots = threading.BoundedSemaphore(2)
    monkeypatch.setattr(delete_watch, "_slots", slots)

    def fail_second(*args):
        if handles.opened:
            raise RuntimeError("startup failed")
        return start(*args)

    monkeypatch.setattr(kernel, "FindFirstChangeNotificationW", fail_second)
    other = tmp_path / "other"
    other.mkdir()
    paths = [_write(tmp_path, f"{i}.jpg") for i in range(10)] + [_write(other, "one.jpg")]
    action = _mark(_viewer(), paths)
    assert not observation.guard_for([action]).prepare(paths)
    assert not readers
    assert len(handles.opened) == 1
    assert handles.closed == [(handles.opened[0], True)]
    assert slots.acquire(blocking=False) and slots.acquire(blocking=False)


def test_platform_without_watches_takes_complete_immediate_snapshots(
        tmp_path, monkeypatch, readers):
    from Imervue.gpu_image_view.actions import delete_observation as observation, delete_watch

    monkeypatch.setattr(delete_watch, "new_watches", lambda: None)
    paths = [_write(tmp_path, f"{i}.jpg") for i in range(10)]
    replacement = _write(tmp_path, "prior.jpg", b"other")
    action = _mark(_viewer(), paths)
    assert not readers
    os.replace(replacement, paths[-1])
    guard = observation.guard_for([action])
    assert guard.prepare(paths) == set(paths)
    assert all(guard.allows(p) for p in paths[:-1])
    assert not guard.allows(paths[-1])


@pytest.mark.parametrize("failure", ["open", "add"])
def test_failed_watch_start_does_not_leave_a_reader_or_grant_deletion(
        tmp_path, monkeypatch, readers, failure):
    from Imervue.gpu_image_view.actions import delete_observation as observation, delete_watch

    first, last = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    last.mkdir()
    paths = [_write(first, f"{i}.jpg") for i in range(10)] + [_write(last, "other.jpg")]
    watches = Mock()
    watches.add.side_effect = [True, OSError("watch failed")]
    create = Mock(side_effect=AttributeError("unsupported")) if failure == "open" else lambda: watches
    monkeypatch.setattr(delete_watch, "new_watches", create)
    action = _mark(_viewer(), paths)
    guard = observation.guard_for([action])
    assert not guard.prepare(paths)
    assert all(not guard.allows(p) for p in paths)
    assert not readers
    if failure == "add":
        watches.close.assert_called_once_with()


@pytest.mark.skipif(os.name != "nt", reason="Win32 short-lived directory notifications")
def test_unwatchable_parent_is_protected_without_probing_a_slow_share(
        tmp_path, monkeypatch, readers):
    from Imervue.gpu_image_view.actions import delete_observation as observation, delete_watch

    paths = [_write(tmp_path, f"{i}.jpg") for i in range(32)]
    stamp = Mock(return_value=(1, 2, 3, 4))
    capture = Mock(wraps=deletion_guard.capture)
    monkeypatch.setattr(delete_watch, "_watch", lambda directory: None)
    monkeypatch.setattr(observation, "_directory_stamp", stamp)
    monkeypatch.setattr(deletion_guard, "capture", capture)
    action = _mark(_viewer(), paths)
    guard = observation.guard_for([action])
    assert not guard.prepare(paths)
    assert not any(guard.allows(p) for p in paths)
    stamp.assert_not_called()
    capture.assert_not_called()


@pytest.mark.parametrize(("watch_id", "stable_survives"), [(2, True), (-1, False)])
def test_linux_notification_blocks_same_tick_replacement_or_overflow(
        watch_id, stable_survives, delayed, tmp_path, monkeypatch):
    import struct

    from Imervue.gpu_image_view.actions import delete_watch

    d = delayed
    stable = tmp_path / "stable"
    stable.mkdir()
    sibling = _write(stable, "unchanged.jpg")
    other = _write(tmp_path, "prior.jpg", b"other")
    path = d.paths[-1]
    libc = Mock()
    libc.inotify_add_watch.side_effect = [2, 3]
    event = struct.pack("iIII", watch_id, 0x80 if watch_id > 0 else 0x4000, 7, 4)
    read = Mock(side_effect=[event + b"pic\x00", BlockingIOError(), BlockingIOError()])
    close = Mock()
    watches = delete_watch._LinuxWatches(libc, 41, read, close)
    monkeypatch.setattr(delete_watch, "new_watches", lambda: watches)
    monkeypatch.setattr(d.module, "_directory_stamp", lambda directory: (1, 2, 3, 4))
    monkeypatch.setattr(d.module, "_newer", lambda *args: False)
    action = _mark(_viewer(), [*d.paths, sibling])
    assert d.entered.wait(3)
    os.replace(other, path)
    d.release.set()
    guard = d.module.guard_for([action])
    assert guard.prepare([path, sibling]) == ({sibling} if stable_survives else set())
    assert not guard.allows(path)
    assert guard.allows(sibling) is stable_survives
    close.assert_called_once_with(41)


@pytest.mark.parametrize("failure", ["truncated", "error", "continuous"])
def test_broken_or_busy_linux_event_stream_is_bounded_and_closed(failure):
    import struct

    from Imervue.gpu_image_view.actions import delete_watch

    libc = Mock()
    libc.inotify_add_watch.return_value = 11
    change = struct.pack("iIII", 12, 0x02, 0, 0)
    events = {
        "truncated": [change[:-1]],
        "error": [OSError("descriptor lost")],
        "continuous": [change * 4096] * 128,
    }
    close = Mock()
    watches = delete_watch._LinuxWatches(libc, 5, Mock(side_effect=events[failure]), close)
    try:
        assert watches.add("album")
        assert not watches.unchanged("album")
        assert not watches.unchanged("album")
    finally:
        watches.close()
    close.assert_called_once_with(5)
