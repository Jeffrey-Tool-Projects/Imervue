"""Modify-panel binding and recipe reloads of the viewer.

Mixed into :class:`GPUImageView`: opening the Modify tab on the current
image, pushing committed recipes onto the undo stack, and re-decoding the
shown image after a recipe or colour-vision view-mode change.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Imervue.image.recipe_store import RecipeChanges


def _current_photo(view) -> str | None:
    images = getattr(getattr(view, "model", None), "images", ())
    index = getattr(view, "current_index", -1)
    return images[index] if 0 <= index < len(images) else None


def _prefetch_paths(prefetch, paths: set[str], identities: set[str]) -> set[str]:
    aliases = {path for name in ("cache", "workers")
               for path, source in getattr(prefetch, name, {}).items()
               if getattr(source, "recipe_identity", None) in identities and path not in paths}
    return paths | aliases if aliases else paths


def _frame_masters(view, frame: str) -> set[str]:
    sources = [getattr(view, "deep_zoom", None)]
    if getattr(view, "_deep_zoom_loading", None) == frame:
        sources.extend((getattr(view, "active_deep_zoom_worker", None),
                        getattr(view, "active_deep_zoom_preview_worker", None)))
        if all(source is None for source in sources):
            prefetch = getattr(view, "_prefetch", None)
            sources.append(getattr(prefetch, "workers", {}).get(frame))
    return {source.recipe_identity for source in sources
            if getattr(source, "path", frame) == frame and getattr(source, "recipe_identity", None)}


def _refresh_recipes(
    view, paths: set[str], *, previews: bool, changes: RecipeChanges | None = None,
) -> None:
    current = _current_photo(view)
    frame = getattr(view, "_deep_zoom_loading", None) or getattr(view, "_deep_zoom_path", current)
    active = not getattr(view, "tile_grid_mode", False) and current == frame
    panel = getattr(view, "_develop_panel", None)
    bound = getattr(panel, "current_path", None)
    panel_path = bound() if callable(bound) else None
    if not callable(bound) and len(paths) == 1:
        panel_path = next(iter(paths))
    reload_frame = current in paths and (active or not previews)
    reload_panel = panel_path in paths
    prefetch = getattr(view, "_prefetch", None)
    neighbours = paths
    identities = changes.identities if changes else None
    if identities:
        from Imervue.image.recipe import file_identity
        neighbours = _prefetch_paths(prefetch, paths, identities)
        if panel_path and not reload_panel:
            reload_panel = file_identity(panel_path) in identities
        if active and frame and not reload_frame:
            keys = _frame_masters(view, frame)
            if keys:
                reload_frame = not keys.isdisjoint(identities)
            elif frame == panel_path:
                reload_frame = reload_panel
            else:
                reload_frame = file_identity(frame) in identities
    if hasattr(prefetch, "discard_paths"):
        prefetch.discard_paths(neighbours)
    elif prefetch is not None:
        for path in neighbours:
            prefetch.discard(path)
    if previews:
        from Imervue.gpu_image_view.tile_loader import refresh_recipe_tiles
        refresh_recipe_tiles(view, paths, identities=identities)

    if reload_frame:
        view._save_view_state()
        view._cancel_deep_zoom_worker()
        view._clear_deep_zoom()
        view.load_deep_zoom_image(current)
    reload_from_store = getattr(panel, "reload_from_store", None)
    if reload_panel and callable(reload_from_store):
        merge = getattr(panel, "merge_from_store", None)
        if changes and changes.merge_fields is not None and callable(merge):
            merge(panel_path, changes.merge_fields)
        else:
            reload_from_store(panel_path)


class ViewRecipeMixin:
    """Modify panel and recipe reload for :class:`GPUImageView`."""

    # ===========================
    # Modify panel (non-destructive editing)
    # ===========================

    @property
    def _develop_panel(self):
        """Access the modify panel from the main window (may be None in tests)."""
        return getattr(self.main_window, "modify_panel", None)

    def open_develop_panel(self, *, annotate: bool = False):
        """Switch to the Modify tab in the main QTabWidget and bind.

        *annotate* also turns its properties to the Annotate page — what E
        and Modify > Annotate open, rather than a separate editor window.
        """
        panel = self._develop_panel
        if panel is None:
            return
        images = self.model.images
        path = None
        if images and 0 <= self.current_index < len(images):
            path = images[self.current_index]
        panel.bind_to_path(path)
        # Switch to the Modify tab (index 1) in the main QTabWidget.
        main_tabs = getattr(self.main_window, "_main_tabs", None)
        if main_tabs is not None and main_tabs.count() > 1:
            main_tabs.setCurrentIndex(1)
        if annotate and hasattr(panel, "show_annotate_page"):
            panel.show_annotate_page()

    def _on_recipe_committed(self, path, old_recipe, new_recipe):
        """Panel committed a new recipe — push undo command + reload."""
        from Imervue.gpu_image_view.actions.recipe_commands import EditRecipeCommand
        cmd = EditRecipeCommand(self, path, old_recipe, new_recipe)
        self.undo_manager.push(cmd)

    def set_cvd_view_mode(self, mode: str | None) -> None:
        """Toggle the colour-vision-deficiency view mode and reload
        the current image so the change is immediately visible.

        The entire prefetch cache is dropped — every cached frame
        was rendered against the *previous* CVD mode and would
        flash the wrong colours when the user pages through it."""
        from Imervue.gpu_image_view.cvd_view_mode import set_view_mode
        set_view_mode(mode)
        # Burn the prefetch cache + cancel inflight workers; the
        # next paint reloads against the new mode.
        self._cancel_all_prefetch()
        self.reload_current_image_with_recipe()

    def reload_images_with_recipes(self, paths: Iterable[str]) -> None:
        """Refresh edited previews and any displayed frame or panel bound to the batch."""
        changed = set(paths)
        if changed:
            _refresh_recipes(self, changed, previews=True)

    def reload_recipe_changes(self, changes: RecipeChanges) -> None:
        """Update resident copies of every committed master and reconcile any draft."""
        if changes.paths:
            _refresh_recipes(self, set(changes.paths), previews=True, changes=changes)

    def reload_current_image_with_recipe(self, path: str | None = None) -> None:
        """Reload the full image for source rewrites and colour-vision changes."""
        if path is None:
            path = _current_photo(self)
        if path is not None:
            _refresh_recipes(self, {path}, previews=False)
