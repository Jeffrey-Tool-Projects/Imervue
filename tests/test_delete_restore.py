"""Image-list restoration through the Recycle Bin and Ctrl+Z."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.gpu_image_view.actions.delete import (
    pending_deleted_paths, record_delete_undo, undo_delete,
)
from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.recycle_bin_dialog import RecycleBinDialog
from Imervue.image.browser_state import ImageFilterSpec, ImageMetadataIndex


def _paths(names, folder="album"):
    return [str(Path(folder) / f"{name}.png") for name in names]


def _deletion(names="bd", indices=(1, 3)):
    return {"mode": "delete", "deleted_paths": _paths(names), "indices": list(indices)}


@pytest.fixture
def viewer(qapp):
    model = ImageModel()
    model.set_images(_paths("ace"))
    return SimpleNamespace(
        model=model, undo_stack=[_deletion()], _unfiltered_images=_paths("abcde"),
        selected_tiles=set(_paths("e")), current_index=1, focused_tile_index=1,
        focus_ring_visible=True, tile_grid_mode=True, tile_rects=[object()],
        deep_zoom=None, _deep_zoom_path=None, _deep_zoom_loading=None,
        load_deep_zoom_image=Mock(), update=Mock(), main_window=SimpleNamespace(),
        _load_generation=4, tile_cache={}, active_tile_workers=set(), thumbnail_size=128,
        thread_pool=SimpleNamespace(start=Mock()), add_thumbnail=Mock(),
    )


@pytest.fixture
def dialog(viewer):
    window = RecycleBinDialog(viewer)
    try:
        yield window
    finally:
        window.deleteLater()


def _restore(dialog, names):
    for i in range(dialog._tree.topLevelItemCount()):
        item = dialog._tree.topLevelItem(i)
        item.setSelected(Path(item.text(1)).stem in names)
    dialog._restore_selected()


@pytest.mark.parametrize("rescanned", [False, True])
@pytest.mark.parametrize("sequence", [("bd",), ("b", "d"), ("d", "b"), ("d", "undo"), ("undo",)])
def test_full_and_partial_restore_preserve_focus_and_order(dialog, viewer, sequence, rescanned):
    if rescanned:
        viewer._unfiltered_images = _paths("ace")
    for step in sequence:
        if step == "undo":
            undo_delete(viewer)
        else:
            _restore(dialog, step)
        hidden = pending_deleted_paths(viewer.undo_stack)
        assert viewer.model.images == [p for p in _paths("abcde") if p not in hidden]
        assert viewer.model.images[viewer.current_index] == _paths("c")[0]
        assert viewer.model.images[viewer.focused_tile_index] == _paths("c")[0]
        assert viewer.selected_tiles == set(_paths("e"))
    assert not hidden
    assert viewer._unfiltered_images == _paths("abcde")
    assert not viewer.tile_rects


@pytest.mark.parametrize("undo", [False, True])
@pytest.mark.parametrize("loading", [False, True])
def test_deep_zoom_keeps_shown_or_loading_path_without_reopening(dialog, viewer, undo, loading):
    viewer.tile_grid_mode = False
    viewer.current_index = 0
    if loading:
        viewer._deep_zoom_loading = _paths("c")[0]
    else:
        viewer.deep_zoom = object()
        viewer._deep_zoom_path = _paths("c")[0]
    if undo:
        undo_delete(viewer)
    else:
        _restore(dialog, "bd")
    assert viewer.model.images[viewer.current_index] == _paths("c")[0]
    assert viewer.model.images[viewer.focused_tile_index] == _paths("c")[0]
    viewer.load_deep_zoom_image.assert_not_called()
    assert not viewer.tile_grid_mode


@pytest.mark.parametrize("undo", [False, True])
@pytest.mark.parametrize("empty", [False, True])
def test_restoring_other_folder_only_cancels_its_delete(dialog, viewer, undo, empty):
    other = _paths("" if empty else "xy", "other")
    viewer.model.set_images(other)
    viewer._unfiltered_images = other.copy()
    viewer.main_window._current_view_folder = lambda: "other"
    if undo:
        undo_delete(viewer)
    else:
        _restore(dialog, "bd")
    assert not pending_deleted_paths(viewer.undo_stack)
    assert viewer.model.images == viewer._unfiltered_images == other
    viewer.thread_pool.start.assert_not_called()
    viewer.update.assert_not_called()


def test_restore_skips_duplicates_and_paths_still_pending_in_another_action(dialog, viewer):
    viewer.model.set_images(_paths("abce"))
    viewer.undo_stack.append(_deletion("d", [3]))
    _restore(dialog, "bd")
    assert viewer.model.images == _paths("abce")
    assert pending_deleted_paths(viewer.undo_stack) == set(_paths("d"))
    viewer.thread_pool.start.assert_not_called()


def test_restore_workers_are_tracked_and_ignore_cached_images(dialog, viewer):
    viewer.tile_cache[_paths("d")[0]] = object()
    _restore(dialog, "bd")
    viewer.thread_pool.start.assert_called_once()
    worker = viewer.thread_pool.start.call_args.args[0]
    assert worker.path == _paths("b")[0]
    assert worker.generation == viewer._load_generation
    assert viewer.active_tile_workers == {worker}
    worker.signals.error.emit(worker.path, "gone", worker.generation)
    assert not viewer.active_tile_workers


def test_a_new_folder_generation_stops_remaining_restore_decodes(dialog, viewer):
    def switch_folder(_worker):
        viewer._load_generation += 1
        viewer.model.set_images(_paths("x", "other"))

    viewer.thread_pool.start.side_effect = switch_folder
    _restore(dialog, "bd")
    viewer.thread_pool.start.assert_called_once()
    assert viewer.model.images == _paths("x", "other")


def test_an_existing_queue_rebinds_without_scheduling_one_worker_per_photo(dialog, viewer):
    queue = viewer._tile_queue = ThumbnailQueue(viewer.model.images, viewer._load_generation)
    _restore(dialog, "bd")
    assert queue.positions == {path: i for i, path in enumerate(_paths("abcde"))}
    viewer.thread_pool.start.assert_not_called()


def test_partial_restore_keeps_original_slots_not_the_filtered_indices(viewer, dialog):
    viewer.model.set_images([])
    viewer.undo_stack[0]["indices"] = [0, 1]
    dialog.refresh()
    _restore(dialog, "d")
    assert viewer.model.images == _paths("d")
    undo_delete(viewer)
    assert viewer.model.images == _paths("bd")
    assert viewer._unfiltered_images == _paths("abcde")


@pytest.mark.parametrize("order", ["edcba", "daebc"])
@pytest.mark.parametrize("first", ["b", "d"])
@pytest.mark.parametrize("undo", [False, True])
def test_partial_restore_uses_the_live_folder_order_after_a_sort(
        viewer, dialog, order, first, undo):
    visible = [name for name in order if name not in "bd"]
    viewer._unfiltered_images = _paths(order)
    viewer.model.set_images(_paths(visible))
    second = "b" if first == "d" else "d"
    _restore(dialog, first)
    assert viewer.model.images == _paths(order.replace(second, ""))
    if undo:
        undo_delete(viewer)
    else:
        _restore(dialog, second)
    assert viewer.model.images == viewer._unfiltered_images == _paths(order)


@pytest.mark.parametrize("batches", [("bh", "df"), ("df", "h", "b"), ("b", "d", "f", "h")])
@pytest.mark.parametrize("steps", [("bdfh",), ("bf", "dh"), ("d", "h", "b", "f")])
@pytest.mark.parametrize("rescan_each", [False, True])
def test_after_rescan_interleaved_actions_restore_to_the_same_folder_order(
        viewer, dialog, batches, steps, rescan_each):
    original = _paths("abcdefghi")
    viewer._unfiltered_images = original.copy()
    viewer.model.set_images(original)
    viewer.undo_stack.clear()
    for batch in batches:
        indices = [viewer.model.images.index(path) for path in _paths(batch)]
        viewer.model.images[:] = [p for p in viewer.model.images if p not in _paths(batch)]
        record_delete_undo(viewer, _deletion(batch, indices))
        if rescan_each:
            viewer._unfiltered_images = viewer.model.images.copy()
    viewer._unfiltered_images = viewer.model.images.copy()
    viewer.current_index = viewer.focused_tile_index = 1
    dialog.refresh()
    for step in steps:
        _restore(dialog, step)
        pending = pending_deleted_paths(viewer.undo_stack)
        assert viewer.model.images == [p for p in original if p not in pending]
        assert viewer.model.images[viewer.current_index] == _paths("c")[0]
    assert viewer._unfiltered_images == original


def test_undo_after_filtered_delete_and_rescan_recovers_full_positions(viewer):
    viewer.undo_stack.clear()
    viewer.model.set_images(_paths("c"))
    record_delete_undo(viewer, _deletion("bd", [0, 2]))
    viewer._unfiltered_images = _paths("ace")
    undo_delete(viewer)
    assert viewer._unfiltered_images == _paths("abcde")
    assert viewer.model.images == _paths("bcd")


def test_without_a_full_list_visible_paths_still_identify_the_folder(viewer, dialog):
    del viewer._unfiltered_images
    viewer.model.set_images(_paths("xy", "other"))
    _restore(dialog, "bd")
    assert viewer.model.images == _paths("xy", "other")
    viewer.thread_pool.start.assert_not_called()


@pytest.mark.parametrize("empty", [False, True])
def test_new_folder_takes_precedence_over_previous_full_list(viewer, dialog, empty):
    other = _paths("" if empty else "xy", "other")
    viewer.model.set_images(other)
    viewer.main_window._current_view_folder = lambda: "other"
    viewer.undo_stack.append({"mode": "delete", "deleted_paths": _paths("z", "other"),
                              "indices": [2]})
    dialog.refresh()
    dialog._tree.selectAll()
    dialog._restore_selected()
    assert viewer.model.images == viewer._unfiltered_images == other + _paths("z", "other")
    viewer.thread_pool.start.assert_called_once()


def test_a_closed_folder_cancels_the_delete_without_reopening_the_folder(viewer, dialog):
    viewer.model.set_images([])
    viewer._unfiltered_images = []
    viewer.main_window._current_view_folder = lambda: ""
    _restore(dialog, "bd")
    assert not pending_deleted_paths(viewer.undo_stack)
    assert not viewer.model.images and not viewer._unfiltered_images
    viewer.thread_pool.start.assert_not_called()


def test_paths_already_in_a_mixed_collection_return_to_their_own_positions(viewer, dialog):
    other = _paths("z", "other")
    viewer._unfiltered_images = _paths("ac") + other + _paths("e")
    viewer.undo_stack = [{"mode": "delete", "deleted_paths": other, "indices": [2]}]
    dialog.refresh()
    _restore(dialog, "z")
    assert viewer.model.images == viewer._unfiltered_images


def test_restored_paths_do_not_accumulate_in_undo_position_data(viewer, dialog):
    viewer.undo_stack.clear()
    record_delete_undo(viewer, _deletion())
    dialog.refresh()
    _restore(dialog, "b")
    assert _paths("b")[0] not in viewer.undo_stack[0]["folder_positions"]
    _restore(dialog, "d")
    assert not viewer.undo_stack[0].get("folder_positions")


def test_recording_matching_folder_indices_skips_a_full_scan(viewer):
    class IndexedFolder(list):
        def __iter__(self):
            raise AssertionError("visited every unfiltered image")

    viewer.undo_stack.clear()
    viewer._unfiltered_images = IndexedFolder(_paths("abcde"))
    record_delete_undo(viewer, _deletion())
    viewer._unfiltered_images = _paths("ace")
    undo_delete(viewer)
    assert viewer.model.images == _paths("abcde")


def test_large_batch_does_not_insert_or_find_each_photo_in_the_live_list(viewer, dialog):
    class BatchOnly(list):
        def _reject(self, *_args):
            raise AssertionError("per-photo list operation")

        index = insert = _reject

    paths = _paths(range(2000))
    viewer.model.images = BatchOnly(paths[::2])
    viewer._unfiltered_images = paths[::2]
    viewer.current_index = viewer.focused_tile_index = -1
    viewer.undo_stack = [{"mode": "delete", "deleted_paths": BatchOnly(paths[1::2]),
                          "indices": list(range(1, len(paths), 2))}]
    viewer._tile_queue = ThumbnailQueue(viewer.model.images, viewer._load_generation)
    dialog.refresh()
    dialog._tree.selectAll()
    dialog._restore_selected()
    assert viewer.model.images == viewer._unfiltered_images == paths
    viewer.thread_pool.start.assert_not_called()


def test_wall_filter_runs_once_for_a_batch_and_keeps_non_matches_hidden(dialog, viewer, monkeypatch):
    from Imervue.gpu_image_view import tile_loader

    window = MainWindowFilterMixin()
    viewer.main_window = window
    window.viewer = viewer
    window._image_metadata_index = ImageMetadataIndex()
    window._current_filter_spec = lambda: ImageFilterSpec(filename="b")
    window._update_filter_results = Mock()
    window.refresh_list_view = Mock()
    viewer._current_path = lambda: None
    viewer.model.set_images([])
    viewer._unfiltered_images = _paths("ace")
    sync = Mock(side_effect=lambda v, paths, *, rename_map: v.model.set_images(paths))
    monkeypatch.setattr(tile_loader, "sync_tile_grid_incremental", sync)
    _restore(dialog, "bd")
    assert viewer.model.images == _paths("b")
    assert viewer._unfiltered_images == _paths("abcde")
    sync.assert_called_once()
    window.refresh_list_view.assert_called_once()
    viewer.thread_pool.start.assert_not_called()


def test_deep_zoom_preserves_explicitly_opened_non_match_and_active_filter(viewer):
    window = MainWindowFilterMixin()
    viewer.main_window = window
    window.viewer = viewer
    window._image_metadata_index = ImageMetadataIndex()
    window._current_filter_spec = lambda: ImageFilterSpec(filename="b")
    window.refresh_list_view = Mock()
    viewer.tile_grid_mode = False
    viewer._deep_zoom_loading = _paths("c")[0]
    viewer._current_path = lambda: viewer.model.images[viewer.current_index]
    queue = viewer._tile_queue = ThumbnailQueue(viewer.model.images, viewer._load_generation)
    undo_delete(viewer)
    assert viewer.model.images == _paths("bc")
    assert viewer.model.images[viewer.current_index] == viewer._deep_zoom_loading
    assert queue.images is viewer.model.images
    assert queue.positions == {path: i for i, path in enumerate(viewer.model.images)}
    viewer.load_deep_zoom_image.assert_not_called()
    viewer.thread_pool.start.assert_not_called()
