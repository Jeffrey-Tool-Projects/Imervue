"""Soft deletion in the viewer, list and file tree."""
from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.gpu_image_view.actions.delete import (
    delete_current_image, delete_selected_tiles, undo_delete,
)
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gpu_image_view.tile_viewport import viewport_for
from Imervue.gpu_image_view.view_resources import ViewResourcesMixin
from Imervue.gui import file_tree_viewer_delete as tree
from Imervue.gui.main_window_browse import MainWindowBrowseMixin


class _View(ViewResourcesMixin):
    _current_gl_context = staticmethod(nullcontext)


@pytest.fixture
def view(qapp, monkeypatch):
    viewer = _View()
    images = list("abcdefg")
    viewer.model = SimpleNamespace(images=images)
    viewer._unfiltered_images = list("abcdefg")
    viewer.current_index = 3
    viewer.focused_tile_index = 5
    viewer.focus_ring_visible = True
    viewer.selected_tiles = {"a", "c"}
    viewer.tile_selection_mode = True
    viewer.tile_grid_mode = True
    viewer.undo_stack = []
    viewer.tile_rects = {"a": 1}
    viewer.tile_cache = dict.fromkeys(images, 1)
    viewer._filmstrip_thumb_cache = viewer.tile_cache.copy()
    viewer._filmstrip_pending = set(images)
    viewer.tile_errors = {"a": "offline"}
    viewer._tile_queue = ThumbnailQueue(images, 1)
    viewer._tile_queue.request("a")
    viewer._tile_queue.request("g")
    viewer._deep_zoom_path = viewer._deep_zoom_loading = viewer.deep_zoom = None
    viewer._deep_zoom_request_id = 13
    viewer._deep_zoom_error = None
    viewer.active_deep_zoom_worker = viewer.active_deep_zoom_preview_worker = None
    viewer._animation = viewer.tile_manager = None
    viewer._shown_file_watch = Mock(path=None)
    viewer._cancel_all_prefetch = Mock()
    viewer.load_deep_zoom_image = Mock()
    viewer._schedule_settle_refit = Mock()
    viewer.update = Mock()
    viewer.release = Mock()
    monkeypatch.setattr("Imervue.gpu_image_view.tile_textures.free_tile_textures", viewer.release)
    viewer.main_window = SimpleNamespace(
        plugin_manager=Mock(), viewer=viewer, refresh_list_view=Mock(),
        image_list_view=Mock(), _browse_mode="grid",
    )
    return viewer


def _delete(viewer, route, selected):
    if route == "current":
        delete_current_image(viewer)
    elif route == "tiles":
        viewer.selected_tiles = set(selected)
        delete_selected_tiles(viewer)
    elif route == "list":
        MainWindowBrowseMixin.delete_list_selection(viewer.main_window, list(selected))
    else:
        owner = SimpleNamespace(
            _release_tile_textures=viewer.release, _notify_deleted=Mock(),
            _notify_plugins_deleted=viewer.main_window.plugin_manager.dispatch_image_deleted,
        )
        if route == "single":
            tree._delete_from_viewer_list(owner, selected, viewer, viewer.model.images)
        else:
            tree._batch_delete_from_viewer_list(owner, list(selected), viewer)


@pytest.mark.parametrize(("route", "removed", "current", "focus"), [
    ("single", "a", "d", "f"),
    ("batch", "ad", "e", "f"),
    ("batch", "bdfg", "e", "e"),
    ("tiles", "ab", "d", "f"),
    ("tiles", "adf", "e", "g"),
    ("tiles", "adefg", "c", "c"),
])
def test_wall_retains_positions_and_removes_only_deleted_tiles(view, route, removed, current, focus):
    original = view.model.images
    _delete(view, route, removed)

    left = [p for p in "abcdefg" if p not in removed]
    assert view.model.images is original
    assert original == left
    assert left[view.current_index] == current
    assert left[view.focused_tile_index] == focus
    assert view.focus_ring_visible
    assert view.tile_grid_mode
    assert view.selected_tiles == (set() if route == "tiles" else {"a", "c"} - set(removed))
    assert view.tile_selection_mode == bool(view.selected_tiles)
    assert not view.tile_rects
    assert view._unfiltered_images == list("abcdefg")
    assert view.undo_stack[0]["deleted_paths"] == list(removed)
    assert view.undo_stack[0]["indices"] == ["abcdefg".index(p) for p in removed]
    view.release.assert_called_once_with(view, list(removed))
    view.main_window.plugin_manager.dispatch_image_deleted.assert_called_once_with(list(removed), view)
    view.load_deep_zoom_image.assert_not_called()
    assert set(view.tile_cache) == set(view._filmstrip_thumb_cache) == set(left)
    assert view._filmstrip_pending == set(left)
    assert set(view.tile_errors).isdisjoint(removed)
    assert view._tile_queue.positions == {p: i for i, p in enumerate(left)}
    assert set(view._tile_queue.urgent) == {"a", "g"} - set(removed)
    undo_delete(view)
    assert view.model.images == list("abcdefg")
    assert view.model.images[view.current_index] == current


@pytest.mark.parametrize("loading", [False, True])
@pytest.mark.parametrize(("route", "removed", "target"), [
    ("single", "a", "e"), ("batch", "ad", "e"), ("batch", "aef", "g"),
    ("batch", "aefg", "d"), ("current", "e", "f"),
])
def test_zoom_target_has_priority_over_a_stale_row(view, route, removed, target, loading):
    view.tile_grid_mode = False
    view._deep_zoom_path = "e"
    if loading:
        view._deep_zoom_loading = "e"
    else:
        view.deep_zoom = object()

    _delete(view, route, removed)

    assert view.model.images == [p for p in "abcdefg" if p not in removed]
    assert view.model.images[view.current_index] == target
    assert not view.tile_grid_mode
    assert set(view.tile_cache).isdisjoint(removed)
    if target == "e":
        view.load_deep_zoom_image.assert_not_called()
        assert view._deep_zoom_path == "e"
    else:
        view.load_deep_zoom_image.assert_called_once_with(target)


@pytest.mark.parametrize(("route", "retained"), [
    ("current", False), ("single", False), ("batch", False),
    ("tiles", False), ("tiles", True), ("batch", True),
])
def test_last_or_retained_zoom_releases_workers_and_playback(view, route, retained):
    view.tile_grid_mode = retained or route == "tiles"
    if not retained:
        view.model.images[:] = ["d"]
        view.current_index = view.focused_tile_index = 0
    view._deep_zoom_loading = view._deep_zoom_path = view._shown_file_watch.path = "d"
    view.deep_zoom = object()
    view._deep_zoom_error = ("d", "retry")
    view._video_player = Mock(is_active=True)
    animation = view._animation = Mock()
    full = view.active_deep_zoom_worker = Mock()
    preview = view.active_deep_zoom_preview_worker = Mock()

    _delete(view, route, "d")

    assert view._deep_zoom_loading is view._deep_zoom_path is view.deep_zoom is None
    assert view._deep_zoom_error is None
    assert view._deep_zoom_request_id != 13
    view._shown_file_watch.follow.assert_called_once_with(None)
    view._cancel_all_prefetch.assert_called_once_with()
    full.abort.assert_called_once_with()
    preview.abort.assert_called_once_with()
    animation.stop.assert_called_once_with()
    view._video_player.stop.assert_called_once_with()
    assert view.tile_grid_mode
    view.load_deep_zoom_image.assert_not_called()
    if not retained:
        assert not view.model.images and view.current_index == 0
        assert view.focused_tile_index == -1 and not view.focus_ring_visible
        assert not view.selected_tiles and not view.tile_selection_mode


@pytest.mark.parametrize("route", ["list", "single", "batch", "current"])
def test_visible_list_drops_rows_once_without_resetting(view, route):
    view.main_window._browse_mode = "list"
    view.tile_grid_mode = route != "current"
    removed = "d" if route in ("single", "current") else "ad"

    _delete(view, route, removed)

    view.main_window.image_list_view.remove_paths.assert_called_once_with(list(removed))
    view.main_window.refresh_list_view.assert_not_called()


def test_unfiltered_alias_survives_delete_and_undo(view):
    view._unfiltered_images = view.model.images
    _delete(view, "batch", "ad")
    assert view._unfiltered_images == list("abcdefg")
    undo_delete(view)
    assert view.model.images == list("abcdefg")


def test_unlisted_active_image_cannot_delete_the_photo_at_its_old_index(view):
    view.tile_grid_mode = False
    view._deep_zoom_path = "absent"
    delete_current_image(view)
    assert view.model.images == list("abcdefg")
    assert not view.undo_stack
    view.release.assert_not_called()


@pytest.mark.parametrize(("removed", "after"), [("ac", "f"), ("adf", "g")])
def test_loading_target_survives_tree_edits_when_prior_index_is_out_of_range(view, removed, after):
    view.tile_grid_mode = False
    view._deep_zoom_loading, view._deep_zoom_path = "f", "d"
    view.current_index = 10

    _delete(view, "batch", removed)

    assert view.model.images[view.current_index] == after
    if after == "f":
        view.load_deep_zoom_image.assert_not_called()
    else:
        view.load_deep_zoom_image.assert_called_once_with(after)


def test_removing_a_closed_image_stops_its_watch_and_dismisses_the_preview(view):
    view._shown_file_watch.path = view._hover_last_path = view._hover_tile_path = "a"
    view._hover_controller = Mock()
    view._deep_zoom_error = ("a", "offline")
    view._deep_zoom_retry_counts = {"a": 2, "c": 1}

    _delete(view, "single", "a")

    view._shown_file_watch.follow.assert_called_once_with(None)
    view._hover_controller.disarm.assert_called_once_with()
    assert view._hover_last_path is view._hover_tile_path is None
    assert view._deep_zoom_error is None
    assert view._deep_zoom_retry_counts == {"c": 1}
    assert view._deep_zoom_request_id != 13
    view.load_deep_zoom_image.assert_not_called()


def test_surviving_zoom_behind_the_grid_keeps_its_own_load_and_watch(view):
    view._deep_zoom_loading = view._shown_file_watch.path = "f"
    worker = view.active_deep_zoom_worker = Mock()
    _delete(view, "batch", "ad")
    worker.abort.assert_not_called()
    view._shown_file_watch.follow.assert_not_called()
    assert view._deep_zoom_loading == "f"
    assert view.model.images[view.current_index] == "e"
    assert view.tile_grid_mode
    view.load_deep_zoom_image.assert_not_called()


def test_surviving_second_occurrence_does_not_reopen_its_decoder(view):
    view.tile_grid_mode = False
    view.deep_zoom = object()
    view.model.images[0] = view._deep_zoom_path = "d"
    _delete(view, "single", "d")
    assert view.current_index == 2
    assert view.model.images[view.current_index] == "d"
    view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("route", ["current", "tiles", "single", "batch"])
def test_plugin_mutation_cannot_expand_the_pending_deletion(view, route):
    def observe(paths, viewer):
        paths.append("unselected")

    view.main_window.plugin_manager.dispatch_image_deleted.side_effect = observe
    _delete(view, route, "d")
    assert view.undo_stack[0]["deleted_paths"] == ["d"]


def test_bulk_removal_keeps_keyboard_focus_on_screen(view):
    view.width = lambda: 300
    view.height = lambda: 400
    view.thumbnail_size = 256
    view._tile_max_dimensions = (256, 256)
    view.grid_offset_y = -5 * viewport_for(view).pitch
    assert view.focused_tile_index in viewport_for(view).indices(buffer=0)

    _delete(view, "tiles", "abcde")

    assert view.focused_tile_index == 0
    assert view.focused_tile_index in viewport_for(view).indices(buffer=0)
