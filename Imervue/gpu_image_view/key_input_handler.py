"""Keyboard event handling for :class:`GPUImageView`.

The Qt ``keyPressEvent`` override stays on the QWidget subclass as a thin
forwarder; this handler holds the routing: F8 HUD toggle, F1-F5 colour
labels, Escape (exit deep-zoom / clear selection / leave fullscreen),
arrow-key navigation, and the configurable-shortcut dispatch fallback.

It reads and mutates view state directly and routes the remaining actions
through the view's :class:`KeyActionDispatcher`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent

from Imervue.gpu_image_view.actions.keyboard_actions import toggle_fullscreen
from Imervue.gpu_image_view.actions.select import (
    switch_to_next_folder,
    switch_to_next_image,
    switch_to_previous_folder,
    switch_to_previous_image,
)
from Imervue.gpu_image_view.actions.slideshow import stop_slideshow, toggle_slideshow_pause
from Imervue.gpu_image_view.review_advance import advance_enabled, mark_applied, review_position
from Imervue.gpu_image_view.tile_focus import (
    DOWN,
    LEFT,
    NO_FOCUS,
    RIGHT,
    UP,
    next_focus_index,
)
from Imervue.gpu_image_view.tile_viewport import reveal_tile, viewport_for
from Imervue.gui.image_list_values import LIST_MARK_ACTIONS

if TYPE_CHECKING:  # pragma: no cover - typing only
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

# F1-F5 → colour labels (red/yellow/green/blue/purple).
COLOR_LABEL_KEYS = {
    Qt.Key.Key_F1: "red",
    Qt.Key.Key_F2: "yellow",
    Qt.Key.Key_F3: "green",
    Qt.Key.Key_F4: "blue",
    Qt.Key.Key_F5: "purple",
}
_ARROW_KEYS = (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right)
_ARROW_DIRECTIONS = {
    Qt.Key.Key_Left: LEFT,
    Qt.Key.Key_Right: RIGHT,
    Qt.Key.Key_Up: UP,
    Qt.Key.Key_Down: DOWN,
}
_ENTER_KEYS = (Qt.Key.Key_Return, Qt.Key.Key_Enter)


def shortcut_combo(event) -> tuple[int, int]:
    """``(key, modifiers)`` of *event* as Shortcut Settings stores them.

    Qt reports Shift+Tab as ``Key_Backtab``, while the settings (and the
    Theater Mode default) say Tab with Shift: the two are made the same.
    """
    key = event.key()
    modifiers = event.modifiers()
    mods = modifiers.value if hasattr(modifiers, "value") else int(modifiers)
    key = key.value if hasattr(key, "value") else int(key)
    if key == Qt.Key.Key_Backtab.value:
        return Qt.Key.Key_Tab.value, mods | Qt.KeyboardModifier.ShiftModifier.value
    return key, mods


def shortcut_action(event: QKeyEvent) -> str | None:
    """Use the configured action, falling back to colour labels on unbound F1-F5."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    action = shortcut_manager.get_action(*shortcut_combo(event))
    if action is not None:
        return action
    if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
        return None
    color = COLOR_LABEL_KEYS.get(event.key())
    return f"label_{color}" if color else None


def consume_edit_repeat(event: QKeyEvent, action: str | None) -> bool:
    """Consume held keys that would undo a mark or delete the next photo."""
    if (action == "delete" or action in LIST_MARK_ACTIONS) and event.isAutoRepeat():
        event.accept()
        return True
    return False


def _bound_in_settings(key, modifiers) -> bool:
    """Whether Shortcut Settings binds this key combination to an action."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    return shortcut_manager.get_action(key, modifiers) is not None


def claims_tab(event) -> bool:
    """Whether a Tab / Shift+Tab press is bound to an action, so it isn't spent moving focus."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    key, mods = shortcut_combo(event)
    return key == Qt.Key.Key_Tab.value and shortcut_manager.get_action(key, mods) is not None


class KeyInputHandler:
    """Route key presses to viewer behaviour."""

    def __init__(self, view: GPUImageView) -> None:
        self._view = view

    def handle(self, event) -> None:
        view = self._view
        key = event.key()
        modifiers = event.modifiers()

        if (hasattr(view.main_window, "plugin_manager")
                and view.main_window.plugin_manager.dispatch_key_press(
                    key, modifiers, view)):
            return

        if self._handle_builtin(key, modifiers):
            return

        action = shortcut_action(event)
        if action is None or consume_edit_repeat(event, action):
            return
        if action.startswith("label_"):
            view._apply_color_label(action.removeprefix("label_"))
            return
        if advance_enabled(action):
            self._review_mark(action)
            return
        view._key_dispatch.dispatch(action)

    def _review_mark(self, action: str) -> None:
        """Mark the visible photo, then move only if the same neighbour is still next."""
        view = self._view
        position = review_position(view)
        if position is None and not view.tile_grid_mode:
            return
        view._key_dispatch.dispatch(action)
        if (position is None or position.following is None
                or position != review_position(view) or not mark_applied(action, position.path)):
            return
        if position.wall:
            self._move_grid_focus(Qt.Key.Key_Right)
        else:
            switch_to_next_image(main_gui=view)

    def _handle_builtin(self, key, modifiers) -> bool:
        """Handle the hard-wired keys; returns True when consumed."""
        if key == Qt.Key.Key_F8 and not _bound_in_settings(key, modifiers):
            self._toggle_hud(modifiers)
            return True
        if key == Qt.Key.Key_Escape and self._handle_escape():
            return True
        if (key == Qt.Key.Key_Space and not modifiers
                and toggle_slideshow_pause(self._view)):
            return True
        if key in _ENTER_KEYS and self._activate_focused_tile():
            return True
        if key not in _ARROW_KEYS or _bound_in_settings(key, modifiers):
            # An arrow chord bound in Shortcut Settings (Alt+Left = History Back)
            # goes to its action; the wall / image movement took every arrow.
            return False
        shift = modifiers & Qt.KeyboardModifier.ShiftModifier
        return self._handle_arrow_keys(key, modifiers, shift)

    def _toggle_hud(self, modifiers) -> None:
        view = self._view
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            view._show_debug_hud = not view._show_debug_hud
        else:
            view._show_osd = not view._show_osd
        view.update()

    def _handle_escape(self) -> bool:
        """Returns True if Escape was handled."""
        view = self._view
        if getattr(view, "_slideshow", None) and view._slideshow.running:
            stop_slideshow(view)
            return True
        if view.main_window.isFullScreen():
            toggle_fullscreen(view)
            return True
        is_theater = getattr(view.main_window, "is_theater_mode", None)
        if callable(is_theater) and is_theater():
            # The menu bar is hidden there, so Esc is the way out the user tries.
            view.main_window.toggle_theater_mode()
            return True
        if view.tile_grid_mode and view.selected_tiles:
            view.tile_selection_mode = False
            view.selected_tiles.clear()
            view.update()
            return True
        # A failed decode can leave just an error on screen. Pending loads can
        # still be cancelled while the wall is visible, even before a preview.
        showing_zoom = not view.tile_grid_mode and (
            view.deep_zoom or getattr(view, "_deep_zoom_error", None))
        if (showing_zoom or view.active_deep_zoom_worker
                or getattr(view, "_deep_zoom_loading", None)
                or getattr(view, "active_deep_zoom_preview_worker", None)):
            self.exit_deep_zoom_to_grid()
            return True
        return False

    def exit_deep_zoom_to_grid(self) -> None:
        view = self._view
        if not view.tile_grid_mode and getattr(view, "_deep_zoom_error", None):
            # The failed worker has already finished, but its retry can still fire.
            if hasattr(view, "_deep_zoom_request_id"):
                view._deep_zoom_request_id += 1
            view._deep_zoom_error = None
        view._cancel_deep_zoom_worker()
        view._cancel_all_prefetch()
        # Thumbnail size changed while zoomed in → the cached tiles are the
        # old size, so rebuild the grid at the new size instead of restoring
        # the stale layout (which would mismatch the new cell metrics).
        if view._tile_size_dirty and view.model.images:
            view._tile_size_dirty = False
            view._saved_tile_state = None
            view.clear_tile_grid()
            view.load_tile_grid_async(image_paths=view.model.images)
        else:
            self._restore_grid_state()
        # 回到縮圖牆時，把游標標在剛才檢視的那張，讓使用者保留瀏覽位置
        self._focus_current_if_valid()
        # 若使用者偏好清單瀏覽，Esc 後切回 list 而非 tile grid
        if hasattr(view.main_window, "after_deep_zoom_escape"):
            view.main_window.after_deep_zoom_escape()
        view.update()

    def _restore_grid_state(self) -> None:
        from Imervue.gpu_image_view.tile_loader import tile_grid_needs_reload
        view = self._view
        # A deep zoom reached through a cache-clearing route (open file, recent
        # image, bookmark, drag-drop) leaves the tile cache cold, so restoring
        # the saved grid state would show a wall of blank placeholders. Reload
        # Managed viewport loading refills missing tiles; keep its warm cache
        # and saved offsets instead of testing every unvisited library path.
        queue = getattr(view, "_tile_queue", None)
        managed = (queue is not None and queue.images is view.model.images
                   and queue.generation == getattr(view, "_load_generation", None))
        if not managed and tile_grid_needs_reload(view.tile_cache, view.model.images):
            view._saved_tile_state = None
            view.load_tile_grid_async(image_paths=view.model.images)
            return
        view._clear_deep_zoom()
        view.tile_grid_mode = True
        saved = view._saved_tile_state
        if saved:
            view.grid_offset_x = saved["grid_offset_x"]
            view.grid_offset_y = saved["grid_offset_y"]
            view.tile_scale = saved["tile_scale"]
            view._saved_tile_state = None

    def _handle_arrow_keys(self, key, modifiers, shift) -> bool:
        view = self._view
        ctrl = modifiers & Qt.KeyboardModifier.ControlModifier
        if ctrl and shift and self._handle_folder_jump(key):
            return True
        if view.tile_grid_mode:
            self._move_grid_focus(key)
            return True
        if view.deep_zoom:
            return self._switch_image_by_arrow(key)
        return False

    def _handle_folder_jump(self, key) -> bool:
        """Ctrl+Shift+Left/Right → jump to sibling folder. Returns True on hit."""
        view = self._view
        if key == Qt.Key.Key_Right:
            switch_to_next_folder(main_gui=view)
            return True
        if key == Qt.Key.Key_Left:
            switch_to_previous_folder(main_gui=view)
            return True
        return False

    def _move_grid_focus(self, key) -> None:
        """Arrow keys move the keyboard focus cursor across the thumbnail wall,
        scrolling the wall so the focused tile stays fully visible."""
        view = self._view
        count = len(view.model.images)
        if count == 0:
            return
        view.focused_tile_index = next_focus_index(
            view.focused_tile_index, _ARROW_DIRECTIONS[key], viewport_for(view).cols, count,
        )
        # 只有方向鍵瀏覽才顯示焦點框；進入 tile 模式或滑鼠操作都不顯示。
        view.focus_ring_visible = True
        reveal_tile(view, view.focused_tile_index)
        view.update()

    def _activate_focused_tile(self) -> bool:
        """Enter on the thumbnail wall opens the focused tile (or toggles its
        selection while in selection mode). Returns True when a tile was acted on."""
        view = self._view
        if not view.tile_grid_mode:
            return False
        images = view.model.images
        idx = view.focused_tile_index
        if not 0 <= idx < len(images):
            return False
        path = images[idx]
        if view.tile_selection_mode:
            view._input.toggle_tile_selection(path)
        else:
            view._input.enter_deep_zoom(path)
        return True

    def _focus_current_if_valid(self) -> None:
        """Remember the tile we were just viewing after leaving deep zoom.

        Only the *index* is kept (so the first arrow press continues from
        there); the amber ring stays hidden until the user actually starts
        arrow-key browsing."""
        view = self._view
        count = len(view.model.images)
        view.focused_tile_index = (
            view.current_index if 0 <= view.current_index < count else NO_FOCUS
        )
        view.focus_ring_visible = False

    def _switch_image_by_arrow(self, key) -> bool:
        """Left / Right → previous / next image in deep zoom. True on hit."""
        view = self._view
        if key == Qt.Key.Key_Right:
            switch_to_next_image(main_gui=view)
            return True
        if key == Qt.Key.Key_Left:
            switch_to_previous_image(main_gui=view)
            return True
        return False
