"""Return soft-deleted photos to the current folder without changing the viewed photo."""
from __future__ import annotations

import os
from bisect import bisect_left
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_FOLDER_POSITIONS = "folder_positions"


@dataclass(frozen=True, slots=True)
class RestorePhoto:
    """A deleted path's full-folder slot and its fallback in the original visible list."""

    path: str
    folder_index: int | None
    before: int


def _pending_positions(stack: list[dict]) -> dict[str, int]:
    positions = {}
    for action in stack:
        if action.get("mode") != "delete" or action.get("restored"):
            continue
        recorded = action.get(_FOLDER_POSITIONS)
        if recorded:
            positions.update((p, recorded[p]) for p in action["deleted_paths"] if p in recorded)
    return positions


def _single_rank(view, full: list[str], earlier: dict[str, int], path: str,
                 visible_index: int) -> int | None:
    """Translate a visible slot past earlier deletions in an unchanged full folder."""
    queue = getattr(view, "_tile_queue", None)
    if (queue is not None and queue.images is view.model.images
            and len(queue.positions) == len(queue.images)
            and len(full) == len(queue.images) + len(earlier) and path not in earlier):
        index = visible_index
        for gap in sorted(earlier.values()):
            if gap > index:
                break
            index += 1
        if 0 <= index < len(full) and full[index] == path:
            return index
    # A filter may hide arbitrary rows. A native search also preserves the first
    # occurrence if the list contains duplicate paths.
    try:
        return full.index(path)
    except ValueError:
        return None


def remember_positions(view: GPUImageView, action: dict) -> None:
    """Keep only the deleted paths' ranks while the full folder order is available."""
    full = getattr(view, "_unfiltered_images", None)
    if not full or action.get("mode") != "delete":
        return
    paths = action["deleted_paths"]
    if not paths:
        return
    earlier = _pending_positions(view.undo_stack)
    indices = action.get("indices", [])
    if not earlier and len(indices) == len(paths):
        direct = dict(zip(paths, indices, strict=True))
        if all(0 <= i < len(full) and full[i] == path for path, i in direct.items()):
            action[_FOLDER_POSITIONS] = direct
            return
    if (len(paths) == len(indices) == 1
            and all(0 <= i < len(full) and full[i] == path for path, i in earlier.items())):
        index = _single_rank(view, full, earlier, paths[0], indices[0])
        if index is not None:
            action[_FOLDER_POSITIONS] = {paths[0]: index}
        return
    deleted = set(paths)
    found = {}
    for index, path in enumerate(full):
        earlier.pop(path, None)
        if path in deleted:
            found.setdefault(path, index)

    # A rescan between deletions has removed earlier pending rows from this list.
    folder = Path(full[0]).parent
    absent = sorted(i for path, i in earlier.items() if Path(path).parent == folder)
    offset = 0
    for path, index in found.items():
        while offset < len(absent) and absent[offset] <= index + offset:
            offset += 1
        found[path] = index + offset
    if found:
        action[_FOLDER_POSITIONS] = found


def take_photos(action: dict, selected: Iterable[int]) -> list[RestorePhoto]:
    """Transfer selected positions from the undo action to the current restore batch."""
    indices = action.get("indices", [])
    positions = action.get(_FOLDER_POSITIONS, {})
    result = []
    for i in selected:
        path = action["deleted_paths"][i]
        # Earlier deleted siblings still occupy slots in the saved index.
        before = indices[i] - i if i < len(indices) else 0
        result.append(RestorePhoto(path, positions.pop(path, None), before))
    if not positions:
        action.pop(_FOLDER_POSITIONS, None)
    return result


def rebase_after_purge(actions: Iterable[dict], removed: dict[str, int]) -> None:
    """Close gaps left by permanent removals in the sparse full-folder positions."""
    if not removed:
        return
    gaps: dict[Path, list[int]] = {}
    for path, index in removed.items():
        gaps.setdefault(Path(path).parent, []).append(index)
    for indices in gaps.values():
        indices.sort()
    for action in actions:
        positions = action.get(_FOLDER_POSITIONS, {})
        for path, index in positions.items():
            earlier = gaps.get(Path(path).parent, ())
            positions[path] = index - bisect_left(earlier, index)


def _missing_slots(stack: list[dict], known: dict, folder: Path | None,
                   restored: dict[str, RestorePhoto]) -> dict[str, int]:
    missing = {p: row for p, row in restored.items() if p not in known}
    if not missing:
        return {}
    positions = {p: i for p, i in _pending_positions(stack).items()
                 if p not in known and Path(p).parent == folder}
    positions.update((p, row.folder_index) for p, row in missing.items()
                     if row.folder_index is not None)
    ordered = sorted(positions, key=positions.__getitem__)
    slots = {p: positions[p] - offset for offset, p in enumerate(ordered) if p in missing}
    slots.update((p, row.before) for p, row in missing.items() if row.folder_index is None)
    return slots


def _at(images: list[str], index: int) -> str | None:
    return images[index] if 0 <= index < len(images) else None


def _merge_missing(base: list[str], missing: dict[str, int]) -> list[str]:
    """Merge by the number of surviving photos before each deletion."""
    if not missing:
        return base
    gaps: dict[int, list[str]] = {}
    for path, before in missing.items():
        gaps.setdefault(max(0, min(before, len(base))), []).append(path)
    result = []
    for index, path in enumerate(base):
        result.extend(gaps.get(index, ()))
        result.append(path)
    result.extend(gaps.get(len(base), ()))
    return result


def _folder_contents(view) -> tuple[Path | None, dict[str, None]] | None:
    images = view.model.images
    base = getattr(view, "_unfiltered_images", None) or images
    current = getattr(getattr(view, "main_window", None), "_current_view_folder", None)
    directory = current() if callable(current) else None
    if not directory and not base and callable(current):
        return None
    folder = Path(directory) if directory else None
    if folder is None and base:
        folder = Path((images or base)[0]).parent
    known = dict.fromkeys(base)
    if (base and Path(base[0]).parent != folder
            and (not images or images[0] not in known)):
        # The active folder changed before its first scan replaced the old list.
        known = dict.fromkeys(images)
    return folder, known


def reload_thumbnail(view: GPUImageView, path: str) -> None:
    """Track a direct restore decode when the viewer has no viewport queue."""
    if not hasattr(view, "active_tile_workers") or not hasattr(view, "thread_pool"):
        return
    from Imervue.gpu_image_view.images.load_thumbnail_worker import LoadThumbnailWorker
    from Imervue.gpu_image_view.tile_loader import track_tile_worker

    worker = LoadThumbnailWorker(path, view.thumbnail_size, view._load_generation)
    worker.signals.finished.connect(view.add_thumbnail)
    track_tile_worker(view, worker)
    view.thread_pool.start(worker)


def _refresh_visible(view, previous: set[str], reload: Callable[[str], None]) -> None:
    images = view.model.images
    if getattr(view, "_tile_queue", None) is None:
        generation = getattr(view, "_load_generation", None)
        cached = getattr(view, "tile_cache", {})
        active = {worker.path for worker in getattr(view, "active_tile_workers", ())}
        for path in images:
            if (view.model.images is not images
                    or getattr(view, "_load_generation", None) != generation):
                return
            if path not in previous and path not in cached and path not in active:
                reload(path)
    refresh = getattr(getattr(view, "main_window", None), "refresh_list_view", None)
    if callable(refresh):
        refresh()
    if hasattr(view, "update"):
        view.update()


def _restore_positions(view, current: str | None, focus: str | None) -> None:
    visible = view.model.images
    queue = getattr(view, "_tile_queue", None)
    if queue is not None:
        queue.sync(visible)
    if current in visible:
        view.current_index = visible.index(current)
    if focus in visible:
        view.focused_tile_index = visible.index(focus)
    if hasattr(view, "selected_tiles"):
        view.selected_tiles.intersection_update(visible)
    if hasattr(view, "tile_rects"):
        view.tile_rects.clear()


def restore_images(view: GPUImageView, rows: list[RestorePhoto], *,
                   reload: Callable[[str], None] | None = None) -> None:
    """Apply one batch to the active folder, retaining its current sort and filter."""
    from Imervue.gpu_image_view.actions.delete import pending_deleted_paths

    if not rows:
        return
    contents = _folder_contents(view)
    if contents is None:
        return
    folder, known = contents
    directory = str(folder)
    images = view.model.images
    pending = pending_deleted_paths(view.undo_stack)
    restored = {row.path: row for row in rows
                if row.path not in pending and (
                    row.path in known or folder is None or os.path.dirname(row.path) == directory
                    or Path(row.path).parent == folder)}
    if not restored:
        return
    current = _at(images, getattr(view, "current_index", -1))
    focus = _at(images, getattr(view, "focused_tile_index", -1))
    wall = getattr(view, "tile_grid_mode", True)
    if not wall:
        current = (getattr(view, "_deep_zoom_loading", None)
                   or getattr(view, "_deep_zoom_path", None) or current)
        if current in images:
            view.current_index = images.index(current)

    # A folder rescan strips pending paths. Until then the original unfiltered
    # list still knows their exact positions, including gaps hidden by a filter.
    missing = _missing_slots(view.undo_stack, known, folder, restored)
    full = _merge_missing(list(known), missing)
    window = getattr(view, "main_window", None)
    apply_filter = getattr(window, "_apply_image_filter", None)
    if not wall:
        apply_filter = getattr(window, "_reapply_filter_preserving_current", apply_filter)
    if hasattr(view, "_unfiltered_images") or callable(apply_filter):
        view._unfiltered_images = full
    if callable(apply_filter):
        apply_filter()
    else:
        allowed = set(images).union(restored).difference(pending)
        visible = [path for path in full if path in allowed]
        if visible == images:
            return
        view.model.images = visible

    _restore_positions(view, current, focus)
    if not callable(apply_filter):
        _refresh_visible(view, set(images), reload or partial(reload_thumbnail, view))
