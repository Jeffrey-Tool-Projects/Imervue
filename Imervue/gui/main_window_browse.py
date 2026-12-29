"""Browse modes of the main window.

Switching between the thumbnail wall and the list view, activating an image
from the list, returning from deep zoom, and the tile size / padding
settings. ``ImervueMainWindow`` mixes these methods in.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QItemSelectionModel

from Imervue.gpu_image_view.view_state import resolve_loaded_index
from Imervue.user_settings.user_setting_dict import user_setting_dict


def open_listed_image(window, path: str) -> None:
    """Show a listed photo, keeping its current occurrence and the Esc return mode."""
    if not path:
        return
    viewer = window.viewer
    images = getattr(getattr(viewer, "model", None), "images", [])
    row = resolve_loaded_index(images, getattr(viewer, "current_index", -1), path)
    # A stale row would start a load whose completion the viewer must discard.
    if row is None:
        return
    viewer.current_index = row
    stack = getattr(window, "_view_stack", None)
    if stack is not None:
        stack.setCurrentIndex(0)
    viewer.tile_grid_mode = False
    viewer.load_deep_zoom_image(path)


class MainWindowBrowseMixin:
    """Browse modes of the main window."""

    def preview_search_result(self, path: str) -> None:
        """Open a search result through the same path as a tree click."""
        if Path(path).is_file():
            self._view_stack.setCurrentIndex(0)
        self.navigate_to_path(path)

    def is_list_mode(self) -> bool:
        return self._browse_mode == "list"

    def set_browse_mode(self, mode: str) -> None:
        """Switch between tile grid (mode='grid') and the QTableView list."""
        if mode not in ("grid", "list"):
            return
        if mode == self._browse_mode:
            return
        self._browse_mode = mode
        if mode == "list":
            # Sync list view with whatever the viewer currently knows about
            self.refresh_list_view()
            self._view_stack.setCurrentIndex(1)
        else:
            self._view_stack.setCurrentIndex(0)
            # If viewer was sitting on tile grid, re-render it fresh. The wall
            # renders straight from the tile cache with no per-tile lazy refill,
            # so reload it whenever the cache no longer covers the folder
            # (otherwise it would show blank placeholders).
            if self.viewer.model.images and not self.viewer.deep_zoom:
                from Imervue.gpu_image_view.tile_loader import tile_grid_needs_reload
                if tile_grid_needs_reload(self.viewer.tile_cache, self.viewer.model.images):
                    self.viewer.load_tile_grid_async(list(self.viewer.model.images))
                else:
                    self.viewer.tile_grid_mode = True
                    self.viewer.update()

        # Sync View menu radio buttons with the current mode
        grid_action = getattr(self, "_mode_action_grid", None)
        list_action = getattr(self, "_mode_action_list", None)
        if grid_action is not None:
            grid_action.setChecked(mode == "grid")
        if list_action is not None:
            list_action.setChecked(mode == "list")
        controls = getattr(self, "_browse_controls", None)
        if controls is not None:
            controls.show_mode(mode)

    def toggle_browse_mode(self) -> None:
        self.set_browse_mode("list" if self._browse_mode == "grid" else "grid")

    def refresh_list_view(self) -> None:
        """Populate the list only when used; a hidden table must not read the whole folder."""
        if self._browse_mode != "list":
            return
        self.image_list_view.set_paths(
            self.viewer.model.images,
            metadata_index=getattr(self, "_image_metadata_index", None),
            incremental=True,
        )

    def refetch_list_rows(self, paths, *, missing=(), recovered=()) -> None:
        """Forget changed versions before the list or the next filter sees them."""
        changed = set(paths)
        index = getattr(self, "_image_metadata_index", None)
        if index is not None:
            # An offline photo may be the source of a rename still to be matched.
            read = index.begin_refresh(changed.difference(missing, recovered), recovered)
            submit = getattr(self, "_submit_metadata_prime", None)
            if read is not None and submit is not None:
                submit(read)
        self.image_list_view.refetch(changed)

    def refetch_offline_rows(self, rewritten, recovered, missing) -> None:
        """Separate confirmed changes from missing sources before refetching one batch."""
        self.refetch_list_rows(rewritten | recovered | missing, missing=missing,
                               recovered=recovered - rewritten)

    def delete_list_selection(self, paths: list[str]) -> None:
        """Delete the list's selected rows as Delete does on the wall: undoable, trashed later."""
        from Imervue.gpu_image_view.actions import delete
        self.viewer.selected_tiles.clear()
        self.viewer.selected_tiles.update(paths)
        delete.delete_selected_tiles(self.viewer)
        if self._browse_mode == "list":
            self.image_list_view.remove_paths(paths)

    def mark_list_selection(self, action: str, paths: list[str]) -> None:
        """Rate, favourite, cull-flag or colour-label the list's selected rows, as on the wall."""
        from Imervue.gpu_image_view.actions.keyboard_actions import (
            rate_current_image,
            toggle_favorite,
        )
        from Imervue.gpu_image_view.cull_actions import apply_color_label, apply_cull_state
        from Imervue.gpu_image_view.key_action_dispatcher import cull_state_for
        viewer = self.viewer
        if action.startswith("rate_"):
            rate_current_image(viewer, int(action[-1]), targets=paths)
        elif action == "favorite":
            toggle_favorite(viewer, targets=paths)
        elif action.startswith("label_"):
            apply_color_label(viewer, action.removeprefix("label_"), targets=paths)
        elif cull_state_for(action) is not None:
            apply_cull_state(viewer, cull_state_for(action), targets=paths)
        self.image_list_view.viewport().update()   # the Rating and Label columns

    def escape_from_list(self) -> None:
        """Esc in the list: leave fullscreen first, else go back to the thumbnail wall."""
        if self.isFullScreen():
            from Imervue.gpu_image_view.actions.keyboard_actions import toggle_fullscreen
            toggle_fullscreen(self.viewer)
            return
        self.set_browse_mode("grid")

    def undo_from_list(self) -> None:
        """The viewer's undo (the last edit, else the last delete), then show what came back."""
        self.viewer.run_shortcut_action("undo")
        self.refresh_list_view()

    def _on_list_activated(self, path: str) -> None:
        """Double-clicking a row opens that image in the deep-zoom viewer.

        We swap the stack back to the viewer so deep zoom is visible; Esc
        from deep zoom takes the user back to the list because
        ``_browse_mode`` is still ``"list"``.
        """
        open_listed_image(self, path)

    def after_deep_zoom_escape(self) -> None:
        """Return the cursor to the last viewed photo, keeping any multi-selection."""
        if self._browse_mode != "list":
            return
        self._view_stack.setCurrentIndex(1)
        path = self.viewer._current_path()
        if not path:
            return

        table = self.image_list_view
        target = table.model().index_for_path(path, table.currentIndex())
        if not target.isValid():
            return
        selection = table.selectionModel()
        spans = selection.selection()
        multiple = len(spans) > 1 or (len(spans) == 1 and spans[0].height() > 1)
        flags = QItemSelectionModel.SelectionFlag
        command = flags.NoUpdate if multiple else flags.ClearAndSelect | flags.Rows
        selection.setCurrentIndex(target, command)
        table.scrollTo(table.currentIndex())

    def change_tile_size(self, size):
        # Delegate to the viewer, which keeps the user in deep zoom (instead of
        # dropping back to the wall and wiping the status bar) when a size is
        # picked mid-zoom. See ``GPUImageView.set_thumbnail_size``.
        self.viewer.set_thumbnail_size(size)
        controls = getattr(self, "_browse_controls", None)
        if controls is not None:
            controls.show_size(self.viewer.thumbnail_size)

    def change_tile_padding(self, padding: int) -> None:
        """Set thumbnail-grid padding and persist — 0 compact, 8 standard, 16 relaxed."""
        padding = int(max(0, min(64, padding)))
        self.viewer.tile_padding = padding
        user_setting_dict["tile_padding"] = padding
        if self.viewer.tile_grid_mode:
            self.viewer.update()
