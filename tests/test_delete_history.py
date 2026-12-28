"""Ctrl+Z and delete notifications share the same live deletion history."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QUndoCommand, QUndoStack

from Imervue.gpu_image_view.actions.delete import (
    delete_current_image,
    delete_is_latest,
    delete_selected_tiles,
    record_delete_undo,
    undo_delete,
)
from Imervue.gpu_image_view.key_action_dispatcher import KeyActionDispatcher
from Imervue.gui.recycle_bin_dialog import remove_path_from_action


@pytest.fixture
def viewer(qapp, monkeypatch):
    release = Mock()
    monkeypatch.setattr("Imervue.gpu_image_view.tile_textures.free_tile_textures", release)
    return SimpleNamespace(
        model=SimpleNamespace(images=["a", "b", "c", "d"]), current_index=0,
        selected_tiles=set(), tile_cache={}, tile_rects=[], tile_grid_mode=True,
        update=Mock(), load_deep_zoom_image=Mock(), release=release,
        main_window=SimpleNamespace(tree=Mock(), toast=Mock(), plugin_manager=Mock()),
        undo_stack=[], undo_manager=QUndoStack(),
        _paste_image_from_clipboard=Mock(), jump_to_random_image=Mock(),
    )


def _delete(view, *paths):
    view.selected_tiles = set(paths)
    delete_selected_tiles(view)
    return view.main_window.toast.success.call_args.kwargs["action"][1]


@pytest.mark.parametrize("inactive", [
    {"deleted_paths": []},
    {"restored": True},
    {"committing": True},
    {"purging_paths": ("locked",)},
    {"mode": "unrelated"},
])
def test_ctrl_z_uses_live_delete_stamp_and_preserves_skipped_entries(viewer, inactive):
    manager = viewer.undo_manager
    manager.push(QUndoCommand("rotate"))
    _delete(viewer, "b")
    manager.push(QUndoCommand("develop"))
    skipped = {"mode": "delete", "deleted_paths": ["other"], **inactive}
    record_delete_undo(viewer, skipped)
    original = deepcopy(skipped)
    dispatcher = KeyActionDispatcher(viewer)

    dispatcher.dispatch("undo")
    assert manager.index() == 1
    assert viewer.model.images == ["a", "c", "d"]
    dispatcher.dispatch("undo")
    assert manager.index() == 1
    assert viewer.model.images == ["a", "b", "c", "d"]
    dispatcher.dispatch("undo")
    assert manager.index() == 0
    assert not delete_is_latest(viewer)
    undo_delete(viewer)
    assert viewer.undo_stack == [original]
    assert viewer.undo_stack[0] is skipped


def test_ctrl_z_restores_external_tree_below_fully_restored_delete(viewer):
    record_delete_undo(viewer, {"mode": "delete_external", "deleted_paths": ["folder"]})
    _delete(viewer, "b")
    restored = viewer.undo_stack[-1]
    remove_path_from_action(restored, 0)
    viewer.model.images.insert(1, "b")

    KeyActionDispatcher(viewer).dispatch("undo")

    viewer.main_window.tree.refresh_pending_hidden.assert_called_once_with()
    assert viewer.model.images == ["a", "b", "c", "d"]
    assert viewer.undo_stack == [restored]


def test_toast_undo_restores_remaining_paths_below_a_restored_delete(viewer):
    undo = _delete(viewer, "b", "d")
    partial = viewer.undo_stack[-1]
    remove_path_from_action(partial, 0)
    viewer.model.images.insert(1, "b")
    _delete(viewer, "c")
    restored = viewer.undo_stack[-1]
    remove_path_from_action(restored, 0)
    viewer.model.images.insert(2, "c")

    undo()

    assert viewer.model.images == ["a", "b", "c", "d"]
    assert viewer.undo_stack == [restored]


@pytest.mark.parametrize("state", ["newer", "replaced", "restored", "committing", "purging_paths"])
def test_expired_toast_undo_cannot_touch_another_delete(viewer, state):
    _delete(viewer, "d")
    undo = _delete(viewer, "b")
    target = viewer.undo_stack[-1]
    if state == "newer":
        _delete(viewer, "c")
    elif state == "replaced":
        viewer.undo_stack[-1] = deepcopy(target)
    elif state == "restored":
        remove_path_from_action(target, 0)
        viewer.model.images.insert(1, "b")
    elif state == "purging_paths":
        target["purging_paths"] = ("other",)
    else:
        target["committing"] = True
    before = deepcopy(viewer.undo_stack)
    visible = viewer.model.images.copy()

    undo()

    assert viewer.undo_stack == before
    assert viewer.model.images == visible


def test_undo_pops_the_newest_of_two_equal_deletes_by_identity(viewer):
    _delete(viewer, "d")
    first = viewer.undo_stack[-1]
    second = deepcopy(first)
    viewer.undo_stack.append(second)

    undo_delete(viewer)

    assert len(viewer.undo_stack) == 1
    assert viewer.undo_stack[0] is first
    assert viewer.model.images == ["a", "b", "c"]
    undo_delete(viewer)
    assert viewer.model.images == ["a", "b", "c", "d"]


def test_empty_view_without_a_current_index_ignores_delete(viewer):
    viewer.model.images.clear()
    del viewer.current_index

    delete_current_image(viewer)

    assert viewer.undo_stack == []
    viewer.update.assert_not_called()


@pytest.mark.parametrize("index", [-1, 4, None, False, "stale-tiles"])
def test_invalid_index_or_stale_tiles_have_no_delete_side_effects(viewer, index):
    if index == "stale-tiles":
        viewer.selected_tiles = {"missing"}
        delete_selected_tiles(viewer)
    else:
        viewer.current_index = index
        delete_current_image(viewer)

    assert viewer.model.images == ["a", "b", "c", "d"]
    assert viewer.undo_stack == []
    viewer.main_window.plugin_manager.dispatch_image_deleted.assert_not_called()
    viewer.main_window.toast.success.assert_not_called()
    viewer.release.assert_not_called()
    viewer.load_deep_zoom_image.assert_not_called()
    viewer.update.assert_not_called()
