"""Thumbnail-wall image-list changes: incremental sync and refill policies.

Updates the wall in place when the folder's list changes (keeping warm
thumbnails, migrating renamed files, carrying focus and selection over), and
holds the pure policies that decide a folder switch or a cold-cache refill.
Split from :mod:`tile_loader`, which re-exports the public names.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from Imervue.system.best_effort import best_effort
from Imervue.gpu_image_view.tile_loader_offline import file_signature

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Iterable, Mapping

    from Imervue.gpu_image_view.gpu_image_view import GPUImageView
    from Imervue.gpu_image_view.tile_loader_offline import FileAttributes, FileSignature


def tile_grid_needs_reload(tile_cache, images) -> bool:
    """Whether an unmanaged legacy cache needs an initial wall load.

    A live viewport queue bypasses this fallback and refills only missing
    candidates, keeping its warm cache and saved offsets on Escape. Direct
    file/recent/bookmark paths without a queue still need initial scheduling.
    """
    if not images:
        return False
    return any(image not in tile_cache for image in images)


def images_changed(current_images, new_image_paths) -> bool:
    """Whether ``load_tile_grid_async`` is switching to a different image set.

    A genuine folder switch replaces the list; a same-folder reload (thumbnail
    size change, cold-cache refill, grid-mode session restore) passes the
    identical paths. Only the former should reset per-folder view state. Pure so
    the policy is unit-testable without a Qt widget.
    """
    return list(current_images) != list(new_image_paths)


def reset_view_memory_on_switch(view: GPUImageView, new_image_paths) -> bool:
    """Drop per-folder deep-zoom view memory + lock on a genuine folder switch.

    ``_view_memory`` (per-image zoom/pan) and ``_user_locked_view`` (whether the
    user has taken manual zoom/pan control) are scoped to the current folder's
    browsing session. Carrying them across a folder switch strands the next
    deep-zoom open with the previous folder's zoom — the resize/show fit nets
    stay suppressed by the stale lock and the save-before-restore path seeds the
    new image with the old zoom — so it opens without fitting to the window.
    Clearing them makes every image in the new folder a fresh fit.

    Returns ``True`` when a reset happened (list changed); a same-folder reload
    keeps the remembered zoom/pan and returns ``False``.
    """
    if not images_changed(view.model.images, new_image_paths):
        return False
    view._view_memory.clear()
    view._user_locked_view = False
    return True


def needs_filmstrip_thumbnail(path, tile_cache, pending, images) -> bool:
    """Whether *path* needs a lazy thumbnail decode for the filmstrip/preview.

    The filmstrip and the deep-zoom loading preview both read their pixmaps from
    ``tile_cache``. Skip a request when the path is falsy, already cached,
    already in flight, or no longer in the live image list (a stale paint after
    the folder changed). Pure so the dedup policy is unit-testable.
    """
    if not path or path in tile_cache or path in pending:
        return False
    return path in images


def retire_folder_paths(view: GPUImageView, removed: set[str],
                        rename_map: dict[str, str]) -> None:
    """Retire decodes for departed photos and both ends of a rename in one batch."""
    changed = removed | rename_map.keys() | set(rename_map.values())
    prefetch = getattr(view, "_prefetch", None)
    if prefetch is not None:
        prefetch.discard_paths(changed)
    queue = getattr(view, "_tile_queue", None)
    if queue is not None:
        queue.requested.difference_update(changed)
        for path in queue.urgent.keys() & changed:
            queue.urgent.pop(path)
    requests = getattr(view, "_tile_requests", None)
    if requests:
        for path in requests.keys() & changed:
            requests.pop(path)
    _forget_tile_paths(view, removed)


def _forget_tile_paths(view: GPUImageView, paths: Iterable[str]) -> None:
    """Retire vanished photos, including any state left behind while zoomed in."""
    memory = getattr(view, "_view_memory", None)
    for path in paths:
        _drop_tile_path(view, path)
        if isinstance(memory, dict):
            memory.pop(path, None)


def carry_renamed_tiles(view: GPUImageView, rename_map: dict[str, str],
                        sources: set[str], listed: set[str]) -> None:
    """Keep zoom across filters, but carry previews only between visible rows."""
    from Imervue.image.browser_state import migrate_view_path_state

    _forget_tile_paths(view, rename_map.values())
    for old, new in rename_map.items():
        if old not in sources or new not in listed:
            _drop_tile_path(view, old)
    migrate_view_path_state(view, rename_map)


def _refocus(view: GPUImageView, old_images: list[str], image_paths: list[str],
             positions: Mapping[str, int] | None, rename_map: dict[str, str] | None) -> None:
    """Follow current and keyboard focus independently, falling back to their old rows."""
    from Imervue.gpu_image_view.tile_focus import NO_FOCUS

    def row(index: int) -> int:
        fallback = min(max(index, 0), len(image_paths) - 1)
        if not 0 <= index < len(old_images):
            return fallback
        path = old_images[index]
        if rename_map:
            path = rename_map.get(path, path)
        if index < len(image_paths) and image_paths[index] == path:
            return index
        if positions is not None:
            return positions.get(path, fallback)
        try:
            return image_paths.index(path)
        except ValueError:
            return fallback

    focus = getattr(view, "focused_tile_index", NO_FOCUS)
    view.focused_tile_index = row(focus) if image_paths else NO_FOCUS
    if rename_map is not None:
        view.current_index = row(view.current_index) if image_paths else 0


def _only_inserted(before: list[str], after: list[str]) -> bool:
    """Recognize one scan batch or a group restored in the middle without hashing every path."""
    added = len(after) - len(before)
    if added <= 0:
        return False
    if after[:len(before)] == before:
        return True
    for index, path in enumerate(before):
        if after[index] != path:
            return after[index + added:] == before[index:]
    return True


def sync_tile_grid_incremental(view: GPUImageView, image_paths: list[str], *,
                               rename_map: dict[str, str] | None = None) -> None:
    """Update the wall in place. Only callers without a rename decision infer one.

    A folder refresh passes the verified matches, even when empty. Filters
    always pass an empty map because changing visibility never renames a file.
    """
    if not isinstance(image_paths, list):
        image_paths = list(image_paths)
    old_images = view.model.images
    queue = getattr(view, "_tile_queue", None)
    keep_workers = queue is not None and queue.generation == view._load_generation
    unchanged = old_images == image_paths

    # A folder scan's later batches only add images. The decodes already
    # running are for images that stay listed, so let them land; cancelling
    # threw their work away and queued the same files again behind them.
    removed = []
    new_set = None
    if not unchanged and (not keep_workers or not _only_inserted(old_images, image_paths)):
        new_set = set(image_paths)
        removed = [path for path in old_images if path not in new_set]
        keep_workers = keep_workers and not removed
    if removed and rename_map is None:
        from Imervue.image.browser_state import migrate_view_path_state
        old_set = set(old_images)
        added = [path for path in image_paths if path not in old_set]
        migrate_view_path_state(view, _detect_renamed_cached_paths(view, removed, added))
    elif rename_map:
        carry_renamed_tiles(view, rename_map, set(removed), new_set or set())
    if unchanged:
        if keep_workers:
            queue.sync(old_images, verify_order=True)
        return
    if not keep_workers:
        view._cancel_tile_workers()
        view._load_generation += 1
    gen = view._load_generation

    for path in removed:
        _drop_tile_path(view, path)

    view.model.set_images(image_paths)
    positions = None
    if keep_workers:
        queue.sync(view.model.images)
        positions = queue.positions
    if new_set is not None:
        view.selected_tiles.intersection_update(new_set)
    else:
        stale = [path for path in view.selected_tiles if path not in positions]
        view.selected_tiles.difference_update(stale)
    _refocus(view, old_images, image_paths, positions, rename_map)
    view.tile_grid_mode = True
    # Worker spawning lives in tile_loader, which imports this module.
    from Imervue.gpu_image_view.tile_loader import (
        _spawn_thumbnail_workers, pump_thumbnail_workers, start_offline_sweep,
    )
    if keep_workers:
        pump_thumbnail_workers(view)
    else:
        _spawn_thumbnail_workers(view, gen)
    start_offline_sweep(view)
    if hasattr(view.main_window, "refresh_list_view"):
        with best_effort("refresh the list view"):
            view.main_window.refresh_list_view()
    view.update()


def _drop_tile_path(view: GPUImageView, path: str) -> None:
    for name in ("tile_cache", "tile_errors", "_filmstrip_thumb_cache", "_tile_load_times",
                 "_tile_file_signatures", "_tile_requests", "_tile_retry_counts",
                 "_tile_recipe_identities"):
        cache = getattr(view, name, None)
        if cache:
            cache.pop(path, None)
    for name in ("selected_tiles", "_tile_error_toasted", "offline_paths", "_filmstrip_pending"):
        paths = getattr(view, name, None)
        if paths:
            paths.discard(path)
    # Free under the widget's GL context and keep the VRAM accounting in sync —
    # a bare glDeleteTextures here (off paintGL) is silently dropped and leaks.
    if path in getattr(view, "tile_textures", {}):
        from Imervue.gpu_image_view.tile_textures import free_tile_textures
        free_tile_textures(view, (path,))


def _detect_renamed_cached_paths(view: GPUImageView, old_only: list[str],
                                 new_only: list[str]) -> dict[str, str]:
    signatures = getattr(view, "_tile_file_signatures", {})
    if not new_only or not isinstance(signatures, dict):
        return {}
    sources = {p: signatures.get(p) or file_signature(p) for p in dict.fromkeys(old_only)}
    by_sig: dict[FileSignature, list[str]] = {}
    # Reverse each group so pop() takes the first unmatched row in listing order.
    for old, sig in reversed(sources.items()):
        if sig is not None:
            by_sig.setdefault(sig, []).append(old)
    out: dict[str, str] = {}
    # A destination without an ID must not consume a later destination's exact match.
    unidentified: dict[FileAttributes, list[str]] = {}
    for new in dict.fromkeys(new_only):
        sig = file_signature(new)
        if sig is None:
            continue
        if len(sig) == 3:
            unidentified.setdefault(sig, []).append(new)
        elif candidates := by_sig.get(sig) or by_sig.get(sig[:3]):
            out[candidates.pop()] = new
    if unidentified:
        for targets in unidentified.values():
            targets.reverse()
        for old, sig in sources.items():
            if sig is not None and old not in out and (targets := unidentified.get(sig[:3])):
                out[old] = targets.pop()
    return out
