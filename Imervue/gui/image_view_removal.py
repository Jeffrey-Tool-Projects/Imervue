"""Forget paths in the browser without deleting files or changing saved photo data."""
from __future__ import annotations

from typing import TYPE_CHECKING

from Imervue.gpu_image_view.actions.delete import pending_deleted_paths
from Imervue.gpu_image_view.actions.delete_view import (
    _current_rows,
    _drop_thumbnails,
    _keep_focus_visible,
    _reindex_rows,
    _reset_zoom,
    _zoom_target,
)
from Imervue.gpu_image_view.view_state import resolve_loaded_index

if TYPE_CHECKING:
    from Imervue.gui.image_issue_panel import ImageIssuePanel
    from Imervue.Imervue_main_window import ImervueMainWindow


def discard_view_paths(window: ImervueMainWindow, removed: set[str]) -> None:
    """Release thumbnails, metadata and prefetches belonging to the old paths."""
    view = window.viewer
    _drop_thumbnails(view, removed, single=None)
    queue = getattr(view, "_tile_queue", None)
    for worker in tuple(getattr(view, "active_tile_workers", ())):
        if worker.path in removed:
            worker.abort()
            view.active_tile_workers.discard(worker)
            if queue is not None:
                queue.active.pop(worker.path, None)
    if getattr(view, "tile_textures", None):
        from Imervue.gpu_image_view.tile_textures import free_tile_textures
        free_tile_textures(view, removed)
    index = getattr(window, "_image_metadata_index", None)
    if index is not None:
        for path in removed:
            index.discard(path)
    prefetch = getattr(view, "_prefetch", None)
    if prefetch is not None:
        prefetch.discard_paths(removed)


def _detach_zoom(view, current: int, removed: set[str]) -> tuple[int, str | None]:
    """Identify the open photo before resetting a removed load or failed preview."""
    wall = getattr(view, "tile_grid_mode", False)
    error = getattr(view, "_deep_zoom_error", None)
    target = _zoom_target(view)
    if not target and getattr(view, "deep_zoom", None) is not None and view.model.images:
        target = view.model.images[current]
    if not target and error:
        target = error[0]
        if not wall:
            row = resolve_loaded_index(view.model.images, current, target)
            if row is not None:
                current = row
    watch = getattr(view, "_shown_file_watch", None)
    if target in removed or (not target and getattr(watch, "path", None) in removed):
        _reset_zoom(view)
        return current, None if wall else target
    # A newer load owns the request id even if an older error is still displayed.
    if error and error[0] in removed:
        view._deep_zoom_error = None
    if getattr(view, "_deep_zoom_path", None) in removed:
        view._deep_zoom_path = target
    if getattr(watch, "path", None) in removed:
        watch.follow(target)
    return current, None if wall else target


def _remove_visible_rows(view, removed: set[str]) -> str | None:
    before = view.model.images
    indices = [i for i, path in enumerate(before) if path in removed]
    current, focus = _current_rows(view)
    current, target = _detach_zoom(view, current, removed)
    view.model.set_images([path for path in before if path not in removed])
    _reindex_rows(view, current, focus, indices, removed)
    if getattr(view, "_selection_anchor", None) in removed:
        view._selection_anchor = None
    return target


def _refresh_results(window, target: str | None, pending: set[str]) -> None:
    """Advanced filters and saved queries store their result only in the visible rows."""
    view = window.viewer
    if not hasattr(window, "_update_filter_results"):
        window._apply_image_filter()
        return
    base = view._unfiltered_images
    if pending:
        base = [path for path in base if path not in pending]
    visible = view.model.images
    retained = getattr(window, "_retained_filter_path", "")
    if retained and retained in visible:
        matches = [path for path in visible if path != retained]
        window._update_filter_results(base, matches, current=retained)
        bar = getattr(window, "_filter_bar", None)
        if bar is not None:
            bar.retained.setVisible(retained == view._current_path())
    else:
        window._update_filter_results(base, visible)
    window.refresh_list_view()
    if (target and visible and visible[view.current_index] == target
            and (getattr(view, "deep_zoom", None) is not None
                 or getattr(view, "_deep_zoom_loading", None))):
        view._schedule_settle_refit()
    if hasattr(view, "update"):
        view.update()


def remove_from_view(window: ImervueMainWindow, paths: set[str],
                     panel: ImageIssuePanel | None) -> int:
    """Remove all occurrences of the given paths and return the number of rows removed."""
    view = window.viewer
    pending = pending_deleted_paths(getattr(view, "undo_stack", []))
    removed = paths - pending
    if not removed:
        return 0
    base = getattr(view, "_unfiltered_images", None) or view.model.images
    hidden = removed | pending
    target = _remove_visible_rows(view, hidden)
    view._unfiltered_images = [path for path in base if path not in removed]
    discard_view_paths(window, removed)
    if panel is not None:
        panel.clear_issues(removed)
    _refresh_results(window, target, pending)
    if not view.model.images:
        # A failed direct open can still be relinked even when its folder has no rows.
        view.tile_grid_mode = not target or target in hidden
    elif target in hidden:
        view.load_deep_zoom_image(view.model.images[view.current_index])
    if getattr(view, "tile_grid_mode", False):
        _keep_focus_visible(view)
    return len(base) - len(view._unfiltered_images)
