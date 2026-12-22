"""The commands the Command Palette offers beyond the menu bar, and its window shortcut.

The palette listed only menu entries, so actions bound to a key in Shortcut
Settings but missing from every menu (Pixel View, Theater Mode, Random Image,
the cull keys…) could only be found by knowing the key; it opened only while
the viewer had focus; it showed no keys; and in another language it could
only be searched in that language. This module supplies:

* :func:`keyboard_actions` — one action per Shortcut Settings command, run
  through the viewer exactly as its key would, offered while the Imervue tab
  is showing (elsewhere it says where it works).
* :func:`shortcut_text` — the key shown beside a command.
* :func:`english_label` — the English name of a translated menu path, so a
  search in English finds a command in any language.
* :func:`install_palette_shortcut` — the palette key as a window shortcut,
  following Shortcut Settings when it is rebound.
* :class:`PaletteButton` — the same palette as a button beside the main tabs.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import QToolButton, QWidget

from Imervue.gui.tool_icons import tool_icon
from Imervue.multi_language.language_wrapper import language_wrapper

PALETTE_ACTION = "command_palette"
# The second binding of a command and the palette itself are not commands of their own.
_NOT_LISTED = frozenset({"redo_alt", "search_alt", PALETTE_ACTION})
_BROWSE_TAB = 0


def _lang() -> dict:
    return language_wrapper.language_word_dict


def shortcut_text(action_id: str) -> str:
    """The key bound to Shortcut Settings command *action_id*, as shown on screen."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    key, modifiers = shortcut_manager.get_key(action_id)
    return shortcut_manager.key_to_string(key, modifiers)


def action_shortcut_text(action: QAction) -> str:
    """The key of a menu *action*, or of the Shortcut Settings command it stands for."""
    sequence = action.shortcut()
    if not sequence.isEmpty():
        return sequence.toString(QKeySequence.SequenceFormat.NativeText)
    command = action.property("shortcutAction")
    return shortcut_text(command) if isinstance(command, str) and command else ""


def english_label(parts: tuple[str, ...], keys: dict[str, str]) -> str:
    """*parts* of a menu path in English (``keys`` maps shown text to its language key)."""
    from Imervue.multi_language.english import english_word_dict
    return " > ".join(english_word_dict.get(keys.get(part, ""), part) for part in parts if part)


def _on_browse_tab(ui) -> bool:
    tabs = getattr(ui, "_main_tabs", None)
    return tabs is None or tabs.currentIndex() == _BROWSE_TAB


def keyboard_actions(ui, parent: QWidget) -> list[tuple[tuple[str, ...], QAction, str]]:
    """``(path, action, english)`` for each Shortcut Settings command of *ui*'s viewer.

    Empty when *ui* has no viewer. Off the Imervue tab the actions are disabled
    with a reason, as the viewer they act on is not showing.
    """
    viewer = getattr(ui, "viewer", None)
    run = getattr(viewer, "run_shortcut_action", None)
    if not callable(run):
        return []
    from Imervue.gui.shortcut_settings_dialog import (
        ACTION_DISPLAY_KEYS,
        ACTION_FALLBACKS,
        DEFAULT_SHORTCUTS,
    )
    lang = _lang()
    category = lang.get("command_palette_keyboard", "Keyboard")
    available = _on_browse_tab(ui)
    reason = lang.get("command_palette_browse_only", "Works on the Imervue tab")
    found = []
    for action_id in DEFAULT_SHORTCUTS:
        if action_id in _NOT_LISTED:
            continue
        fallback = ACTION_FALLBACKS.get(action_id, action_id)
        action = QAction(lang.get(ACTION_DISPLAY_KEYS.get(action_id, ""), fallback), parent)
        action.setObjectName(f"keyboard.{action_id}")
        action.setProperty("shortcutAction", action_id)
        action.triggered.connect(_runner(run, action_id))
        if not available:
            action.setEnabled(False)
            action.setProperty("disabledReason", reason)
        found.append(((category,), action, f"Keyboard > {fallback}"))
    return found


def _runner(run: Callable[[str], None], action_id: str) -> Callable[[], None]:
    return lambda *_args: run(action_id)


def _palette_sequence() -> QKeySequence:
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    key, modifiers = shortcut_manager.get_key(PALETTE_ACTION)
    return QKeySequence(modifiers | key) if key else QKeySequence()


def install_palette_shortcut(window: QWidget, open_palette: Callable[[], None]) -> QShortcut:
    """The palette key on the whole *window*, not only while the viewer has focus.

    It follows Shortcut Settings: :func:`refresh_palette_shortcut` re-reads the key.
    """
    shortcut = QShortcut(_palette_sequence(), window)
    shortcut.activated.connect(open_palette)
    return shortcut


class PaletteButton(QToolButton):
    """Opens the Command Palette from any tab; its tooltip names the key now set for it."""

    def __init__(self, open_palette: Callable[[], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("commandSearch")
        self._title = _lang().get("command_palette_title", "Command Palette")
        self.setText(self._title)
        self.setAccessibleName(self._title)
        self.setIcon(tool_icon("search"))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.clicked.connect(lambda _checked=False: open_palette())

    def event(self, event: QEvent) -> bool:
        """Read the key when the tooltip is about to show: Shortcut Settings may have changed it."""
        if event.type() == QEvent.Type.ToolTip:
            key = shortcut_text(PALETTE_ACTION)
            self.setToolTip(f"{self._title} ({key})" if key else self._title)
        return super().event(event)


def refresh_palette_shortcut(shortcut: QShortcut | None) -> None:
    """Give *shortcut* the palette key now set in Shortcut Settings."""
    if shortcut is not None:
        shortcut.setKey(_palette_sequence())
