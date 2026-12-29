"""Keep the visible image, keyboard focus and thumbnails aligned after a soft delete."""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable
from typing import TYPE_CHECKING

from Imervue.gpu_image_view.tile_focus import NO_FOCUS
from Imervue.gpu_image_view.view_state import resolve_loaded_index

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView


def _zoom_target(view) -> str | None:
    return getattr(view, "_deep_zoom_loading", None) or getattr(view, "_deep_zoom_path", None)


def current_image_row(view: GPUImageView, *, allow_stale: bool = False) -> int | None:
    """Identify the displayed photo even when a refresh has moved its row."""
    index = getattr(view, "current_index", None)
    images = view.model.images
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(images):
        if not allow_stale:
            return None
        index = 0
    target = _zoom_target(view)
    if target and not getattr(view, "tile_grid_mode", False):
        resolved = resolve_loaded_index(images, index, target)
        if resolved is not None or not allow_stale:
            return resolved
    return index


def _surviving_row(index: int, removed: list[int], remaining: int) -> int:
    # A deleted row's slot now holds the next survivor, unless it was in the last run.
    return min(index - bisect_left(removed, index), remaining - 1)


def _current_rows(view) -> tuple[int, int]:
    focus = getattr(view, "focused_tile_index", NO_FOCUS)
    if not 0 <= focus < len(view.model.images):
        focus = NO_FOCUS
    return current_image_row(view, allow_stale=True) or 0, focus


def _reindex_rows(view, current: int, focus: int, indices: list[int], removed: set[str], *,
                  clear_selection: bool = False) -> None:
    remaining = len(view.model.images)
    view.current_index = _surviving_row(current, indices, remaining) if remaining else 0
    if remaining and focus != NO_FOCUS:
        view.focused_tile_index = _surviving_row(focus, indices, remaining)
    else:
        view.focused_tile_index = NO_FOCUS
        view.focus_ring_visible = False
    if hasattr(view, "selected_tiles"):
        if clear_selection or not remaining:
            view.selected_tiles.clear()
        else:
            view.selected_tiles.difference_update(removed)
        if not view.selected_tiles:
            view.tile_selection_mode = False
    if indices and hasattr(view, "tile_rects"):
        view.tile_rects.clear()


def _keep_focus_visible(view) -> None:
    if not hasattr(view, "grid_offset_y"):
        return
    from Imervue.gpu_image_view.tile_viewport import clamp_wall_scroll, reveal_tile
    if getattr(view, "focus_ring_visible", False) and view.focused_tile_index != NO_FOCUS:
        reveal_tile(view, view.focused_tile_index)
    clamp_wall_scroll(view)


def _drop_thumbnails(view, removed: set[str], single: tuple[int, str] | None) -> None:
    queue = getattr(view, "_tile_queue", None)
    if queue is not None:
        # A batch can cancel out an earlier append before the queue saw it.
        queue.sync(view.model.images, removed=single, verify_order=single is None)
        if hasattr(queue, "requested"):
            queue.requested.difference_update(removed)
        urgent = getattr(queue, "urgent", {})
        for path in urgent.keys() & removed:
            urgent.pop(path)
    for name in ("tile_cache", "tile_errors", "_filmstrip_thumb_cache", "_tile_load_times",
                 "_tile_requests", "_tile_file_signatures", "_tile_retry_counts",
                 "_deep_zoom_retry_counts", "_tile_recipe_identities"):
        cache = getattr(view, name, None)
        if cache:
            for path in removed:
                cache.pop(path, None)
    for name in ("offline_paths", "_filmstrip_pending", "_tile_error_toasted"):
        paths = getattr(view, name, None)
        if paths:
            paths.difference_update(removed)
    if getattr(view, "_hover_last_path", None) in removed:
        view._hover_last_path = None
        hover = getattr(view, "_hover_controller", None)
        if hover is not None:
            hover.disarm()
    if getattr(view, "_hover_tile_path", None) in removed:
        view._hover_tile_path = None
    _abort_removed_workers(view, removed)


def _abort_removed_workers(view, removed: set[str]) -> None:
    queue = getattr(view, "_tile_queue", None)
    released = False
    for worker in tuple(getattr(view, "active_tile_workers", ())):
        if worker.path in removed:
            view.active_tile_workers.discard(worker)
            if queue is not None and queue.active.get(worker.path) is worker:
                queue.active.pop(worker.path)
                released = True
            worker.abort()
    # Abort can suppress both signals, so no completion may be left to start
    # an explicit request that was waiting behind the removed photo.
    if released and (queue.urgent or getattr(view, "tile_grid_mode", False)):
        from Imervue.gpu_image_view.tile_loader import pump_thumbnail_workers
        pump_thumbnail_workers(view)


def _reset_zoom(view) -> None:
    # A delayed retry can still fire after Undo has put the same path back.
    if hasattr(view, "_deep_zoom_request_id"):
        view._deep_zoom_request_id += 1
    if hasattr(view, "_cancel_deep_zoom_worker"):
        view._cancel_deep_zoom_worker()
    if hasattr(view, "_clear_deep_zoom"):
        view._clear_deep_zoom()
    else:
        view.deep_zoom = view._deep_zoom_loading = view._deep_zoom_path = None
    view._deep_zoom_error = None
    watch = getattr(view, "_shown_file_watch", None)
    if watch is not None:
        watch.follow(None)


def _leave_zoom(view) -> None:
    _reset_zoom(view)
    if hasattr(view, "_cancel_all_prefetch"):
        view._cancel_all_prefetch()
    view.tile_grid_mode = True


def _remove_list_rows(view, paths: list[str], from_tiles: bool) -> None:
    window = getattr(view, "main_window", None)
    if getattr(window, "_browse_mode", None) != "list":
        return
    remove = getattr(getattr(window, "image_list_view", None), "remove_paths", None)
    if remove is not None:
        # delete_list_selection owns the in-place removal for a table-originated batch.
        if not from_tiles:
            remove(paths)
    elif hasattr(window, "refresh_list_view"):
        window.refresh_list_view()


def apply_image_removal(view: GPUImageView, indices: list[int], paths: list[str],
                        release_textures: Callable, *, from_tiles: bool) -> None:
    """Remove rows in original order and move only a deleted target to a neighbour."""
    images = view.model.images
    removed = set(paths)
    wall = getattr(view, "tile_grid_mode", from_tiles)
    current, focus = _current_rows(view)
    target = _zoom_target(view)
    if target is None:
        if not wall or getattr(view, "deep_zoom", None) is not None:
            target = images[current]
        else:
            error = getattr(view, "_deep_zoom_error", None)
            watch = getattr(view, "_shown_file_watch", None)
            target = error[0] if error else getattr(watch, "path", None)
    target_removed = target in removed
    if getattr(view, "_unfiltered_images", None) is images:
        view._unfiltered_images = images.copy()
    single = None
    if len(indices) == 1:
        single = (indices[0], images.pop(indices[0]))
    else:
        images[:] = [path for path in images if path not in removed]

    _reindex_rows(view, current, focus, indices, removed, clear_selection=from_tiles)
    release_textures(view, paths)
    _drop_thumbnails(view, removed, single)
    if not images or (wall and target_removed):
        _leave_zoom(view)
    elif not wall and target_removed and images[view.current_index] != target:
        view.load_deep_zoom_image(images[view.current_index])
    elif not wall and hasattr(view, "_schedule_settle_refit"):
        view._schedule_settle_refit()
    if wall:
        _keep_focus_visible(view)
    _remove_list_rows(view, paths, from_tiles)
    view.update()
