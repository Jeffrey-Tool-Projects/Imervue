"""A pending deletion must still refer to the object the user marked."""
from __future__ import annotations

import os
import stat
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.system import trash_ops
from Imervue.system.deletion_guard import DeletionGuard, FileIdentity, Unavailable, capture


def _photo(folder: Path, name: str = "A.jpg") -> str:
    path = folder / name
    path.write_bytes(b"original")
    return str(path)


def _replace(path: str) -> None:
    old = os.lstat(path)
    fresh = Path(path + ".replacement")
    fresh.write_bytes(b"replaced")
    os.utime(fresh, ns=(old.st_atime_ns, old.st_mtime_ns))
    os.replace(fresh, path)
    assert os.lstat(path).st_mtime_ns == old.st_mtime_ns
    assert os.lstat(path).st_size == old.st_size


def _guard(*paths):
    return DeletionGuard({path: capture(path) for path in paths})


@pytest.fixture
def requests(monkeypatch):
    calls = []
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda _path: True)
    monkeypatch.setattr(trash_ops, "_trash_many", calls.extend)
    monkeypatch.setattr(trash_ops, "_remove_outright", calls.append)
    return calls


@pytest.mark.parametrize("operation", [trash_ops.trash_batch, trash_ops.delete_outright,
                                       trash_ops.purge_batch])
def test_replacing_a_file_with_the_same_size_and_mtime_protects_the_new_file(
        tmp_path, requests, operation, monkeypatch):
    path = _photo(tmp_path)
    guard = _guard(path)
    _replace(path)
    monkeypatch.setattr(Path, "unlink", lambda p: requests.append(str(p)))
    assert operation([path], guard=guard) == ([], [])
    assert guard.protected == {path}
    assert requests == []


def test_capture_freezes_the_owner_and_every_potential_companion(tmp_path):
    jpeg = _photo(tmp_path)
    _photo(tmp_path, "A.raw")
    shared = _photo(tmp_path, "A.xmp")
    snapshot = capture(jpeg)
    info = os.lstat(jpeg)
    expected = FileIdentity(stat.S_IFREG, info.st_dev, info.st_ino, info.st_size,
                            info.st_mtime_ns, info.st_ctime_ns, getattr(info, "st_birthtime_ns", None))
    assert snapshot.path == jpeg and snapshot.identity == expected
    assert dict(snapshot.sidecars) == {
        jpeg + ".xmp": Unavailable.MISSING,
        jpeg + ".annotations.json": Unavailable.MISSING,
        shared: capture(shared).identity,
    }
    with pytest.raises(FrozenInstanceError):
        snapshot.path = shared
    with pytest.raises(FrozenInstanceError):
        snapshot.identity.size = 0


def test_missing_is_distinct_from_unreadable_and_a_new_file_is_protected(
        tmp_path, requests, monkeypatch):
    original = os.lstat
    missing = str(tmp_path / "missing.jpg")
    absent = str(tmp_path / "absent.jpg")
    denied = _photo(tmp_path)

    def cannot_stat(path, *args, **kwargs):
        if str(path) == denied:
            raise PermissionError("locked")
        return original(path, *args, **kwargs)

    with monkeypatch.context() as locked:
        locked.setattr(os, "lstat", cannot_stat)
        assert capture(denied).identity is Unavailable.UNREADABLE
        assert capture(missing).identity is Unavailable.MISSING
        guard = _guard(missing, denied, absent)
    Path(missing).write_bytes(b"new")
    assert trash_ops.trash_batch([missing, denied, absent], guard=guard) == ([], [])
    assert guard.protected == {missing, denied}
    assert not requests


def test_newly_unreadable_file_and_changed_directory_are_protected(tmp_path, requests, monkeypatch):
    path = _photo(tmp_path)
    directory = tmp_path / "Trip.2025"
    directory.mkdir()
    assert capture(str(directory)).sidecars == ()
    guard = _guard(path, str(directory))
    directory.rename(tmp_path / "previous")
    directory.mkdir()
    original = os.lstat

    def cannot_stat(name, *args, **kwargs):
        if str(name) == path:
            raise PermissionError("locked")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", cannot_stat)
    assert trash_ops.delete_outright([path, str(directory)], guard=guard) == ([], [])
    assert guard.protected == {path, str(directory)}
    assert not requests


def test_link_identity_never_stats_its_target_or_searches_for_companions(tmp_path, monkeypatch):
    link = str(tmp_path / "link.jpg")
    original = os.lstat
    info = SimpleNamespace(st_mode=stat.S_IFLNK, st_size=10, st_ino=4, st_dev=2,
                           st_mtime_ns=100, st_ctime_ns=110)
    removed = []

    def link_stat(path, *args, **kwargs):
        return info if str(path) == link else original(path, *args, **kwargs)

    def follow(_path, *_args, **_kwargs):
        pytest.fail("followed the symlink")

    with monkeypatch.context() as fake:
        fake.setattr(os, "lstat", link_stat)
        fake.setattr(Path, "is_file", follow)
        fake.setattr(Path, "is_dir", follow)
        fake.setattr(Path, "exists", follow)
        fake.setattr(Path, "unlink", lambda p: removed.append(str(p)))
        assert capture(link).sidecars == ()
        guard = _guard(link)
        assert trash_ops.delete_outright([link], guard=guard) == ([link], [])
        info.st_ino += 1
        assert trash_ops.delete_outright([link], guard=guard) == ([], [])
    assert removed == [link] and guard.protected == {link}


def test_unmapped_unreadable_or_conflicting_marks_fail_closed(tmp_path, requests):
    names = [_photo(tmp_path, f"image{i}.jpg") for i in range(5)]
    unmapped, unreadable, conflict, wrong_path, delayed = names
    first = capture(conflict)
    _replace(conflict)
    resolve = Mock(side_effect=RuntimeError("snapshot task failed"))
    guard = DeletionGuard.from_mappings([
        {unreadable: None, conflict: first, wrong_path: capture(unmapped)},
        {conflict: capture(conflict), delayed: resolve},
    ])
    resolve.assert_not_called()
    assert trash_ops.trash_batch(names, guard=guard) == ([], [])
    assert trash_ops.delete_outright(names, guard=guard) == ([], [])
    resolve.assert_called_once_with()
    assert guard.protected == set(names)
    assert not requests


def test_deferred_capture_is_resolved_once_and_kept_across_a_retry(tmp_path, requests, monkeypatch):
    path = _photo(tmp_path)
    resolve = Mock(side_effect=lambda: capture(path))
    source = {path: resolve}
    guard = DeletionGuard(source)
    source.clear()
    resolve.assert_not_called()
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda _p: False)
    assert trash_ops.trash_batch([path], guard=guard) == ([], [path])
    Path(path).write_bytes(b"edited")
    assert trash_ops.delete_outright([path], guard=guard) == ([], [])
    resolve.assert_called_once_with()
    assert guard.protected == {path} and not requests


def test_changed_and_new_companions_survive_an_unchanged_photo(tmp_path, requests):
    path = _photo(tmp_path)
    side = _photo(tmp_path, "A.jpg.xmp")
    adobe = _photo(tmp_path, "A.xmp")
    first = capture(path)
    _replace(side)
    annotations = _photo(tmp_path, "A.jpg.annotations.json")
    guard = DeletionGuard.from_mappings([{path: first}, {path: capture(path)}])
    assert trash_ops.trash_batch([path], guard=guard) == ([path], [])
    assert requests == [path, adobe]
    assert guard.protected == {side, annotations}


@pytest.mark.parametrize("pair", [False, True])
def test_shared_adobe_sidecar_goes_only_with_the_last_owner(tmp_path, os_trash, pair):
    jpeg = _photo(tmp_path)
    raw = _photo(tmp_path, "A.raw")
    adobe = _photo(tmp_path, "A.xmp")
    owners = [jpeg, raw] if pair else [jpeg]
    guard = _guard(*owners)
    assert trash_ops.trash_batch(owners, guard=guard) == (owners, [])
    assert os_trash == (owners + [adobe] if pair else owners)
    assert not guard.protected


@pytest.mark.parametrize("error", [PermissionError, ImportError])
def test_each_retry_rechecks_its_file_even_when_an_earlier_retry_changed_it(
        tmp_path, requests, monkeypatch, error):
    from Imervue.gpu_image_view.actions import keyboard_actions

    a, b, c, d = paths = [_photo(tmp_path, f"{name}.jpg") for name in "abcd"]
    guard = _guard(*paths)

    def unavailable(group):
        assert group == paths
        _replace(a)
        raise error("could not trash group")

    def retry(path):
        requests.append(path)
        if path == b:
            _replace(c)
        return path == b

    monkeypatch.setattr(trash_ops, "_trash_many", unavailable)
    monkeypatch.setattr(keyboard_actions, "_send_to_trash", retry)
    assert trash_ops.trash_batch(paths, guard=guard) == ([b], [d])
    assert requests == [b, d]
    assert guard.protected == {a, c}


@pytest.mark.parametrize("operation", ["unlink", "stranded", "permanent"])
def test_each_direct_removal_rechecks_the_entry_even_within_one_chunk(
        tmp_path, requests, monkeypatch, operation):
    a, b, c = paths = [_photo(tmp_path, f"{name}.jpg") for name in "abc"]
    guard = _guard(*paths)

    def remove(path):
        requests.append(str(path))
        if str(path) == a:
            _replace(b)
        if str(path) == c:
            _replace(c)
            raise PermissionError("entry just changed")

    monkeypatch.setattr(trash_ops, "_remove_outright", remove)
    monkeypatch.setattr(Path, "unlink", remove)
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda _p: False)
    if operation == "permanent":
        result = trash_ops.delete_outright(paths, guard=guard)
    elif operation == "stranded":
        result = trash_ops.purge_batch([], paths, guard=guard)
    else:
        result = trash_ops.purge_batch(paths, guard=guard)
    assert result == ([a], [])
    assert requests == [a, c] and guard.protected == {b, c}


def test_each_chunk_and_the_post_delete_sidecar_pass_recheck_the_snapshot(
        tmp_path, requests, monkeypatch):
    a, b = paths = [_photo(tmp_path, f"{name}.jpg") for name in "ab"]
    side = _photo(tmp_path, "a.jpg.xmp")
    guard = _guard(*paths)
    progress = []

    def trash(group):
        requests.extend(group)
        if a in group:
            _replace(b)
            _replace(side)

    monkeypatch.setattr(trash_ops, "_trash_many", trash)
    assert trash_ops.trash_batch(paths, lambda *args: progress.append(args), 1,
                                 guard=guard) == ([a], [])
    assert requests == [a] and guard.protected == {b, side}
    assert progress == [(1, 2), (2, 2)]


@pytest.mark.parametrize("worker_cls", [
    trash_ops.FileDeleteWorker, trash_ops.FilePurgeWorker, trash_ops.PermanentDeleteWorker,
])
def test_workers_report_protection_separately_and_count_every_requested_entry(
        qapp, tmp_path, requests, monkeypatch, worker_cls):
    good, changed, absent = paths = [_photo(tmp_path, f"{name}.jpg") for name in "abc"]
    guard = _guard(*paths)
    worker = worker_cls(paths, guard=guard)
    _replace(changed)
    os.replace(absent, absent + ".moved")
    monkeypatch.setattr(Path, "unlink", lambda p: requests.append(str(p)))
    results, progress = [], []
    worker.finished_with.connect(lambda *args: results.append(args))
    worker.progress.connect(lambda *args: progress.append(args))
    worker.run()
    assert results == [([good], [])] and progress == [(3, 3)]
    assert guard.protected == {changed} and requests == [good]


def test_worker_exception_excludes_protected_and_now_missing_paths_from_retry(
        qapp, tmp_path, requests, monkeypatch):
    a, b, c, d = paths = [_photo(tmp_path, f"{name}.jpg") for name in "abcd"]
    guard = _guard(*paths)
    _replace(a)

    def bug(group):
        requests.extend(group)
        _replace(b)
        os.replace(c, c + ".gone")
        raise TypeError("unexpected")

    monkeypatch.setattr(trash_ops, "_trash_many", bug)
    worker = trash_ops.FileDeleteWorker(paths, guard=guard)
    results = []
    worker.finished_with.connect(lambda *args: results.append(args))
    worker.run()
    assert results == [([], [d])]
    assert requests == [b, c, d] and guard.protected == {a, b}


def test_replacement_between_success_and_sidecar_pass_keeps_its_companions(
        tmp_path, requests, monkeypatch):
    path = _photo(tmp_path)
    xmp = _photo(tmp_path, "A.xmp")
    annotations = _photo(tmp_path, "A.jpg.annotations.json")
    guard = _guard(path)

    def reuse_name(group):
        requests.extend(group)
        if path in group:
            _replace(path)

    monkeypatch.setattr(trash_ops, "_trash_many", reuse_name)
    assert trash_ops.trash_batch([path], guard=guard) == ([], [])
    assert requests == [path]
    assert guard.protected == {path, xmp, annotations}


def test_junction_is_never_traversed_or_given_to_a_recursive_remover(
        tmp_path, requests, monkeypatch):
    directory = str(tmp_path / "junction")
    original = os.lstat
    info = SimpleNamespace(st_mode=stat.S_IFDIR, st_size=0, st_ino=4, st_dev=2,
                           st_mtime_ns=100, st_ctime_ns=110,
                           st_file_attributes=0x400, st_reparse_tag=0xA0000003)

    def junction_stat(path, *args, **kwargs):
        return info if str(path) == directory else original(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", junction_stat)
    guard = _guard(directory)
    assert trash_ops.delete_outright([directory], guard=guard) == ([], [])
    assert guard.protected == {directory} and not requests


@pytest.mark.parametrize("unreadable", [False, True])
def test_many_adobe_sidecars_check_shared_ownership_once_per_folder(
        tmp_path, requests, monkeypatch, unreadable):
    photos = [_photo(tmp_path, f"img{i}.jpg") for i in range(12)]
    sides = [_photo(tmp_path, f"img{i}.xmp") for i in range(12)]
    _photo(tmp_path, "img3.raw")
    guard = _guard(*photos)
    listing = os.listdir
    scans = []

    def count(folder):
        if Path(folder) == tmp_path:
            scans.append(folder)
            if unreadable:
                raise PermissionError("could not check for shared RAW files")
        return listing(folder)

    monkeypatch.setattr(os, "listdir", count)
    assert trash_ops.trash_batch(photos, guard=guard) == (photos, [])
    assert requests == photos + ([] if unreadable else [p for p in sides if p != sides[3]])
    assert guard.protected == (set(sides) if unreadable else set())
    assert len(scans) == 1


def test_a_guard_reused_after_a_prompt_notices_a_new_raw_owner(tmp_path, requests):
    a, b = (_photo(tmp_path, f"{name}.jpg") for name in "ab")
    first = _photo(tmp_path, "a.xmp")
    _photo(tmp_path, "b.xmp")
    guard = _guard(a, b)
    assert trash_ops.trash_batch([a], guard=guard) == ([a], [])
    _photo(tmp_path, "b.raw")
    assert trash_ops.trash_batch([b], guard=guard) == ([b], [])
    assert requests == [a, first, b] and not guard.protected


def test_recheck_the_owner_before_retrying_a_companion(tmp_path, requests, monkeypatch):
    from Imervue.gpu_image_view.actions import keyboard_actions

    path = _photo(tmp_path)
    side = _photo(tmp_path, "A.jpg.xmp")
    guard = _guard(path)

    def refuse_sidecar(group):
        if side in group:
            _replace(path)
            raise OSError("interrupted")
        requests.extend(group)

    monkeypatch.setattr(trash_ops, "_trash_many", refuse_sidecar)
    monkeypatch.setattr(keyboard_actions, "_send_to_trash", lambda p: requests.append(p) or True)
    assert trash_ops.trash_batch([path], guard=guard) == ([], [])
    assert requests == [path] and guard.protected == {path, side}


@pytest.mark.parametrize(("cls", "name"), [
    (trash_ops.FileDeleteWorker, "trash_batch"),
    (trash_ops.PermanentDeleteWorker, "delete_outright"),
    (trash_ops.FilePurgeWorker, "purge_batch"),
])
def test_unguarded_workers_keep_the_original_positional_calls(qapp, cls, name, monkeypatch):
    calls = []

    def original(*args):
        calls.append(args)
        return [], []

    monkeypatch.setattr(trash_ops, name, original)
    worker = cls(["synthetic.jpg"])
    worker.run()
    assert len(calls) == 1 and callable(calls[0][-1])
    assert calls[0][:-1] == ((["synthetic.jpg"], []) if name == "purge_batch" else (["synthetic.jpg"],))
