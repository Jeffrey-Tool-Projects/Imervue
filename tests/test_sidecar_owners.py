"""Directory ownership checks for sidecars after a batch of photos was removed."""
from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from Imervue.system import trash_ops
from Imervue.system.file_transfer import sidecars_of


def _write(folder: Path, name: str) -> str:
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_bytes(b"photo or edits")
    return str(path)


@pytest.fixture
def disk(tmp_path, monkeypatch):
    """Move synthetic files out of sight and record every attempted batch and folder read."""
    from Imervue.gpu_image_view.actions import keyboard_actions

    state = SimpleNamespace(removed=[], attempts=[], blocked=set(), reads=Counter(), denied=set())
    destination = tmp_path / "intercepted"
    destination.mkdir()
    listdir = os.listdir

    def listing(folder):
        if not isinstance(folder, int) and Path(folder).is_relative_to(tmp_path):
            state.reads[Path(folder)] += 1
            if Path(folder) in state.denied:
                raise PermissionError("directory listing unavailable")
        return listdir(folder)

    def remove(path):
        path = str(path)
        assert Path(path).resolve().is_relative_to(tmp_path)
        state.attempts.append(path)
        if path in state.blocked:
            raise PermissionError("in use")
        os.replace(path, destination / str(len(state.removed)))
        state.removed.append(path)

    def retry(path):
        try:
            remove(path)
        except PermissionError:
            return False
        return True

    def trash(group):
        if not state.blocked.isdisjoint(group):
            raise PermissionError("retry individually")
        for path in group:
            remove(path)

    monkeypatch.setattr(os, "listdir", listing)
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda _path: True)
    monkeypatch.setattr(trash_ops, "_trash_many", trash)
    monkeypatch.setattr(keyboard_actions, "_send_to_trash", retry)
    monkeypatch.setattr(trash_ops, "_remove_outright", remove)
    monkeypatch.setattr(Path, "unlink", remove)
    return state


@pytest.mark.parametrize("operation", [
    trash_ops.trash_batch, trash_ops.delete_outright, trash_ops.purge_batch,
])
def test_one_lookup_per_folder_across_chunks_preserves_each_folders_raw(
        tmp_path, disk, operation):
    folders = [tmp_path / "a", tmp_path / "b"]
    photos, removable, shared = [], [], []
    for i in range(12):
        for index, folder in enumerate(folders):
            photos.append(_write(folder, f"img{i}.jpg"))
            edits = _write(folder, f"img{i}.xmp")
            if i % 3 == index:
                _write(folder, f"img{i}.raw")
                shared.append(edits)
            else:
                removable.append(edits)
    assert operation(photos, chunk_size=3) == (photos, [])
    assert disk.reads == Counter(folders)
    assert disk.removed == photos + removable
    assert all(Path(path).exists() for path in shared)


def test_unreadable_listing_keeps_only_ambiguous_edits_in_place(tmp_path, disk):
    photos = [_write(tmp_path, f"{i}.jpg") for i in range(3)]
    sides = [_write(tmp_path, f"{i}.xmp") for i in range(3)]
    appended = _write(tmp_path, "1.jpg.annotations.json")
    disk.denied.add(tmp_path)
    assert trash_ops.trash_batch(photos) == (photos, [])
    assert disk.removed == photos + [appended]
    assert disk.reads == {tmp_path: 1}
    assert all(Path(path).exists() for path in sides)


def test_the_standalone_lookup_rechecks_unreadable_and_changing_folders(tmp_path, disk):
    photo = _write(tmp_path, "img.jpg")
    side = _write(tmp_path, "img.xmp")
    disk.denied.add(tmp_path)
    assert sidecars_of(photo) == []
    disk.denied.clear()
    assert sidecars_of(photo) == [side]
    _write(tmp_path, "img.cr2")
    assert sidecars_of(photo) == []


def test_appended_sidecars_alone_do_not_list_the_directory(tmp_path, disk):
    path = _write(tmp_path, "img.jpg")
    extra = [_write(tmp_path, name) for name in ("img.jpg.xmp", "img.jpg.annotations.json")]
    assert trash_ops.trash_batch([path]) == ([path], [])
    assert disk.removed == [path, *extra]
    assert not disk.reads


@pytest.mark.parametrize("failed", [False, True])
def test_shared_xmp_follows_only_a_successfully_removed_pair(tmp_path, disk, failed):
    jpg, raw, side = [_write(tmp_path, "img." + ext) for ext in ("jpg", "raw", "xmp")]
    if failed:
        disk.blocked.add(raw)
    done, refused = trash_ops.trash_batch([jpg, raw])
    assert done == ([jpg] if failed else [jpg, raw])
    assert refused == ([raw] if failed else [])
    assert disk.removed == ([jpg] if failed else [jpg, raw, side])
    assert disk.reads == {tmp_path: 1}


def test_failed_owners_never_trigger_sidecar_lookups_or_removal(tmp_path, disk):
    ok, locked = [_write(tmp_path, name) for name in ("ok.jpg", "locked.jpg")]
    _write(tmp_path, "locked.xmp")
    _write(tmp_path, "locked.jpg.annotations.json")
    disk.blocked.add(locked)
    assert trash_ops.trash_batch([ok, locked]) == ([ok], [locked])
    assert disk.attempts == [ok, locked]
    assert not disk.reads


def test_a_later_operation_sees_a_new_raw_sibling(tmp_path, disk):
    first, second = [_write(tmp_path, name) for name in ("first.jpg", "second.jpg")]
    first_side = _write(tmp_path, "first.xmp")
    _write(tmp_path, "second.xmp")
    assert trash_ops.trash_batch([first]) == ([first], [])
    _write(tmp_path, "second.raw")
    assert trash_ops.trash_batch([second]) == ([second], [])
    assert disk.removed == [first, first_side, second]
    assert disk.reads == {tmp_path: 2}
