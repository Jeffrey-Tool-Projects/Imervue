"""Hook dispatch for :class:`Imervue.plugin.plugin_manager.PluginManager`.

Each hook reaches the loaded plugins in load order; a plugin whose hook raises
is logged and the next plugin still runs.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMenu
    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView
    from Imervue.plugin.plugin_base import ImervuePlugin

logger = logging.getLogger("Imervue.plugin")


MENU_SECTIONS = ("develop", "effects", "retouch", "batch", "library", "views", "workflow",
                 "export", "multi_image")


def section_menu(window, section: str):
    """The tool submenu (in Image, Library or Tools) for *section* on *window*.

    ``None`` when the section is unknown or not built.
    """
    if window is None or section not in MENU_SECTIONS:
        return None
    from PySide6.QtWidgets import QMenu

    from Imervue.menu.extra_tools_menu import submenu_object_name
    return window.findChild(QMenu, submenu_object_name(f"{section}_submenu"))


class PluginDispatchMixin:
    """The ``dispatch_*`` hooks and the Desktop Pet hook wiring of the plugin manager."""

    main_window: ImervueMainWindow
    _plugins: list[ImervuePlugin]
    _pet_hook_connected: bool

    def dispatch_build_menu_bar(self, plugin_menu) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_build_menu_bar(self._menu_for(plugin, plugin_menu))
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_build_menu_bar error: {e}")

    def _menu_for(self, plugin, plugin_menu):
        """The menu *plugin*'s entries go in: its ``menu_section`` submenu, else Plugins."""
        return section_menu(getattr(self, "main_window", None),
                            getattr(plugin, "menu_section", "")) or plugin_menu

    def dispatch_build_context_menu(self, menu: QMenu, viewer: GPUImageView) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_build_context_menu(menu, viewer)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_build_context_menu error: {e}")

    def dispatch_image_loaded(self, image_path: str, viewer: GPUImageView) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_image_loaded(image_path, viewer)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_image_loaded error: {e}")

    def dispatch_folder_opened(
        self, folder_path: str, image_paths: list[str], viewer: GPUImageView,
    ) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_folder_opened(folder_path, image_paths, viewer)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_folder_opened error: {e}")

    def dispatch_image_switched(self, image_path: str, viewer: GPUImageView) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_image_switched(image_path, viewer)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_image_switched error: {e}")

    def dispatch_image_deleted(self, deleted_paths: list[str], viewer: GPUImageView) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_image_deleted(deleted_paths, viewer)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_image_deleted error: {e}")

    def dispatch_key_press(
        self, key: int, modifiers: Qt.KeyboardModifier, viewer: GPUImageView,
    ) -> bool:
        """Dispatch key press to plugins. Returns True if any plugin consumed the event."""
        for plugin in self._plugins:
            try:
                if plugin.on_key_press(key, modifiers, viewer):
                    return True
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_key_press error: {e}")
        return False

    def dispatch_pet_created(self, pet) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_pet_created(pet)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_pet_created error: {e}")

    def connect_pet_hooks(self) -> None:
        """Send ``on_pet_created`` for the pet that exists now and each one created later.

        Called after the plugins load and again after Reload Plugins; the
        connection to the Desktop Pet tab is made once. A window without the
        tab (or a test double) is left alone.
        """
        workspace = getattr(self.main_window, "pet_workspace", None)
        if workspace is None:
            return
        if not self._pet_hook_connected:
            workspace.pet_created.connect(self.dispatch_pet_created)
            self._pet_hook_connected = True
        pet = workspace.pet_window()
        if pet is not None:
            self.dispatch_pet_created(pet)

    def dispatch_app_closing(self, main_window: ImervueMainWindow) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_app_closing(main_window)
            except Exception as e:
                logger.exception(f"[{plugin.plugin_name}] on_app_closing error: {e}")
