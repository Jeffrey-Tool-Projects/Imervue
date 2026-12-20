"""The Imervue menu bar on the Paint tab.

Paint has its own menu bar inside its tab, so the window showed two menu bars
stacked, and the browse menus (Filter, Sort, Extra Tools) acted on the
viewer, not on the painting. On the Paint tab the window's menu bar is now
hidden unless the user asks for it with Paint's View > Show Imervue Menu Bar;
the first visit of a session says so in a notice with a button that brings it
back.
"""
from __future__ import annotations

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict

PAINT_TAB_INDEX = 2
SHOW_ON_PAINT_KEY = "paint_shows_main_menu"


def main_menu_on_paint() -> bool:
    """Whether the user asked to keep the Imervue menu bar on the Paint tab."""
    return user_setting_dict.get(SHOW_ON_PAINT_KEY) is True


def main_menu_visible(tab_index: int, *, theater: bool = False) -> bool:
    """Whether the window's menu bar shows on the main tab *tab_index*."""
    if theater:
        return False
    return tab_index != PAINT_TAB_INDEX or main_menu_on_paint()


def set_main_menu_on_paint(window, shown: bool) -> None:
    """Keep (or stop keeping) the Imervue menu bar on the Paint tab, and apply it now."""
    user_setting_dict[SHOW_ON_PAINT_KEY] = bool(shown)
    schedule_save()
    sync_main_menu_bar(window)


def sync_main_menu_bar(window) -> None:
    """Show or hide *window*'s menu bar for its current main tab."""
    tabs = getattr(window, "_main_tabs", None)
    menu_bar = getattr(window, "menuBar", None)
    if tabs is None or menu_bar is None:
        return
    theater = bool(getattr(window, "is_theater_mode", lambda: False)())
    menu_bar().setVisible(main_menu_visible(tabs.currentIndex(), theater=theater))


def hint_hidden_menu_once(window) -> None:
    """Say, once a session, that the menu bar is hidden on Paint and how to bring it back."""
    if main_menu_on_paint() or getattr(window, "_paint_menu_hint_shown", False):
        return
    toast = getattr(window, "toast", None)
    if toast is None:
        return
    window._paint_menu_hint_shown = True   # noqa: SLF001
    lang = language_wrapper.language_word_dict
    toast.info(
        lang.get("paint_main_menu_hidden_hint",
                 "The Imervue menu bar is hidden on the Paint tab. "
                 "Bring it back with View > Show Imervue Menu Bar."),
        action=(lang.get("paint_main_menu_show", "Show It"),
                lambda: set_main_menu_on_paint(window, True)))
