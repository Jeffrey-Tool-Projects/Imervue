"""The main window's Edit menu.

Undo, Redo, Copy, Paste, Select All, Delete, Search and Go To worked only as
keys pressed over the viewer: no menu named them, so they could not be found
by browsing the menus, and the menus never showed their keys. Each entry here
runs the Shortcut Settings command exactly as its key does and shows the key
it is bound to now. The key is only displayed: the action's shortcut is
limited to the menu itself, so it never competes with the same key on the
Modify or Paint tab. Off the Imervue tab the entries are disabled with a reason.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenu

from Imervue.multi_language.language_wrapper import language_wrapper

# (Shortcut Settings command, whether a separator comes before it)
EDIT_COMMANDS: tuple[tuple[str, bool], ...] = (
    ("undo", False), ("redo", False),
    ("copy", True), ("paste", False),
    ("select_all", True), ("toggle_selection", False), ("delete", False),
    ("search", True), ("goto", False),
)
_BROWSE_TAB = 0


def build_edit_menu(window) -> QMenu:
    """Add the Edit menu to *window*'s menu bar and return it."""
    from Imervue.gui.shortcut_settings_dialog import ACTION_DISPLAY_KEYS, ACTION_FALLBACKS
    lang = language_wrapper.language_word_dict
    menu = window.menuBar().addMenu(lang.get("menu_edit_title", "Edit"))
    menu.setObjectName("menu.edit")
    for command, separated in EDIT_COMMANDS:
        if separated:
            menu.addSeparator()
        action = menu.addAction(lang.get(ACTION_DISPLAY_KEYS[command], ACTION_FALLBACKS[command]))
        action.setObjectName(f"edit.{command}")
        action.setProperty("shortcutAction", command)
        # Shown in the menu, active only inside it: the tabs keep their own keys.
        action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        action.triggered.connect(_runner(window, command))
    menu.aboutToShow.connect(lambda: refresh_edit_menu(window, menu))
    refresh_edit_menu(window, menu)
    return menu


def _runner(window, command: str):
    def run(*_args) -> None:
        viewer = getattr(window, "viewer", None)
        run_action = getattr(viewer, "run_shortcut_action", None)
        if callable(run_action):
            run_action(command)
    return run


def _on_browse_tab(window) -> bool:
    tabs = getattr(window, "_main_tabs", None)
    return tabs is None or tabs.currentIndex() == _BROWSE_TAB


def refresh_edit_menu(window, menu: QMenu) -> None:
    """Show each entry's current key; enable the entries only on the Imervue tab."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    available = _on_browse_tab(window)
    reason = language_wrapper.language_word_dict.get(
        "command_palette_browse_only", "Works on the Imervue tab")
    for action in menu.actions():
        command = action.property("shortcutAction")
        if not isinstance(command, str) or not isinstance(action, QAction):
            continue
        key, modifiers = shortcut_manager.get_key(command)
        action.setShortcut(QKeySequence(modifiers | key) if key else QKeySequence())
        action.setEnabled(available)
        action.setProperty("disabledReason", "" if available else reason)
