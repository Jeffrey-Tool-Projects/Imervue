"""Apply indexed image removals to undo, caches, navigation, and plugins."""

from __future__ import annotations


def _batch_delete_from_viewer_list(self, paths: list[str], viewer) -> None:
    """Soft-delete matching viewer rows in one undo entry and one GL pass."""
    doomed = set(paths)
    indices = [i for i, path in enumerate(viewer.model.images) if path in doomed]
    if indices:
        _apply_removed_entries(self, viewer, indices)


def _delete_from_viewer_list(self, path: str, viewer, images: list[str]) -> None:
    _apply_removed_entries(self, viewer, [images.index(path)])
    self._notify_deleted(path)


def _apply_removed_entries(self, viewer, indices: list[int]) -> None:
    from Imervue.gpu_image_view.actions.delete import delete_image_rows

    action = delete_image_rows(viewer, indices, self._release_tile_textures)
    self._notify_plugins_deleted(action["deleted_paths"].copy(), viewer)


def _notify_plugins_deleted(self, paths: list[str], viewer) -> None:
    """Run the plugins' ``on_image_deleted`` for list images this tree soft-deleted."""
    manager = getattr(self._main_window, "plugin_manager", None)
    if manager is not None:
        manager.dispatch_image_deleted(paths, viewer)
