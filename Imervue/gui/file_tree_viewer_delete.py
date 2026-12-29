"""Apply indexed image removals to undo, caches, navigation, and plugins."""

from __future__ import annotations

from collections import Counter


def _batch_delete_from_viewer_list(self, paths: list[str], viewer) -> None:
    """Record visible and filtered photos in one undo entry and one GL pass."""
    doomed = set(paths)
    indices = [i for i, path in enumerate(viewer.model.images) if path in doomed]
    _apply_removed_entries(self, viewer, indices, doomed)


def _delete_from_viewer_list(self, path: str, viewer, images: list[str]) -> None:
    indices = [images.index(path)] if path in images else []
    _apply_removed_entries(self, viewer, indices, {path})
    self._notify_deleted(path)


def _apply_removed_entries(self, viewer, indices: list[int], requested: set[str]) -> None:
    from Imervue.gpu_image_view.actions.delete import delete_image_rows, record_delete_undo
    from Imervue.gpu_image_view.actions.delete_view import apply_image_removal

    visible = [viewer.model.images[i] for i in indices]
    hidden = requested.difference(visible)
    if hidden:
        # The full folder still owns filtered photos. Snapshot their positions
        # together with the visible rows before changing the viewer.
        rows = _folder_rows(viewer, indices, visible, hidden)
        if not rows:
            return
        action = {
            "mode": "delete",
            "deleted_paths": [path for _, path in rows],
            "indices": [i for i, _ in rows],
            "restored": False,
        }
        record_delete_undo(viewer, action)
        if indices:
            apply_image_removal(
                viewer, indices, visible, self._release_tile_textures, from_tiles=False,
            )
    elif indices:
        action = delete_image_rows(viewer, indices, self._release_tile_textures)
    else:
        return

    self._notify_plugins_deleted(action["deleted_paths"].copy(), viewer)


def _folder_rows(
    viewer, indices: list[int], visible: list[str], hidden: set[str],
) -> list[tuple[int, str]]:
    """Keep selected occurrences in folder order, including rows newer than the scan."""
    needed = Counter(visible)
    needed.update(hidden)
    rows = []
    for i, path in enumerate(getattr(viewer, "_unfiltered_images", None) or ()):
        if needed[path]:
            rows.append((i, path))
            needed[path] -= 1
    for index, path in zip(indices, visible, strict=True):
        if needed[path]:
            rows.append((index, path))
            needed[path] -= 1
    return rows


def _notify_plugins_deleted(self, paths: list[str], viewer) -> None:
    """Run the plugins' ``on_image_deleted`` for list images this tree soft-deleted."""
    manager = getattr(self._main_window, "plugin_manager", None)
    if manager is not None:
        manager.dispatch_image_deleted(paths, viewer)
