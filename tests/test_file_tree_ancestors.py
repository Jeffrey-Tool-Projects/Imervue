"""Holding a child also prevents a later tree command from removing its parent."""
from __future__ import annotations

import os
from unittest.mock import Mock

import pytest

from _instant_worker import DeferredDeleteWorker, InstantDeleteWorker
from Imervue.gui import file_tree_paths
from tests.test_file_tree_multiselect import _big_batch_tree

_HELD = ("Kept {count} folder(s). Finish or undo deletions inside before deleting the folders.")


@pytest.fixture
def branch(qapp, tmp_path, monkeypatch):
    tree, main, _ = _big_batch_tree(tmp_path, monkeypatch, 0, worker_cls=DeferredDeleteWorker)
    monkeypatch.setattr(tree, "refresh_pending_hidden", Mock())
    folder = tmp_path / "Album"
    child = folder / "Day"
    child.mkdir(parents=True)
    photo = child / "photo.jpg"
    photo.write_bytes(b"image")
    try:
        yield tree, main, str(folder), str(child), str(photo)
    finally:
        tree.deleteLater()


@pytest.mark.parametrize("stage", ["marked", "committing", "purging", "queued"])
def test_parent_folder_waits_for_an_earlier_child_even_under_an_alias(branch, stage):
    tree, main, folder, child, photo = branch
    stack = main.viewer.undo_stack
    if stage == "queued":
        tree._delete_path(photo)
    else:
        action = {"mode": "delete", "deleted_paths": [photo], "committing": stage == "committing"}
        if stage == "purging":
            action.update(deleted_paths=[], purging_paths=[photo], restored=True)
        stack.append(action)
    previous = stack.copy()
    tree._delete_path(os.path.join(folder, "."))
    assert stack == previous
    assert main.toast.calls == [("warning", _HELD.format(count=1))]
    assert not tree.refresh_pending_hidden.called
    if stage == "queued":
        InstantDeleteWorker.created[0].finish()
    else:
        stack.clear()
    tree._delete_paths([child, folder])
    assert len(stack) == 1 and stack[0]["deleted_paths"] == [folder]


def test_mixed_batch_skips_conflicting_parents_and_keeps_independent_selections(branch, tmp_path):
    tree, main, folder, child, photo = branch
    other = tmp_path / "Album2"
    other.mkdir()
    loose = tmp_path / "Album" / "another.txt"
    loose.touch()
    stack = main.viewer.undo_stack
    stack.append({"mode": "delete", "deleted_paths": [photo]})
    tree._delete_paths([folder, child, folder, str(other), str(loose)])
    assert [a["deleted_paths"] for a in stack] == [[photo], [str(other)]]
    assert main.toast.calls == [("warning", _HELD.format(count=2))]
    worker, = InstantDeleteWorker.created
    assert worker.paths == [str(loose)]
    worker.finish()
    assert main.toast.calls[-1] == ("info", "Moved 2 items to trash")


def test_shared_ancestor_walk_is_bounded_by_unique_directories(branch, monkeypatch):
    _, _, folder, child, _ = branch
    paths = {file_tree_paths._delete_key(os.path.join(child, f"{i}.jpg")) for i in range(2048)}
    original = file_tree_paths.os.path.dirname
    calls = Mock(wraps=original)
    with monkeypatch.context() as patch:
        patch.setattr(file_tree_paths.os.path, "dirname", calls)
        selected = file_tree_paths._delete_candidates([folder], paths)
    assert not selected
    assert calls.call_count < len(paths) + 80
