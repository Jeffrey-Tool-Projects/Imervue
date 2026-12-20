"""Alt-key mnemonics for the main window's top-level menus.

The menu bar had none, so Alt+F (and the rest) opened nothing and the menus
could not be reached from the keyboard. :func:`assign_mnemonics` picks one
letter per menu — the usual one (File F, Edit E, View V …) where the title has
it, else another letter of the title, else ``(&X)`` after a title without Latin
letters, as Chinese, Japanese and Korean menus show it — never the same letter
twice. :func:`apply_menu_mnemonics` puts them on a window's menu bar; it runs
after the menus are built, after the Plugins menu joins, and after a live
language switch (whose retranslation strips them first).
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.retranslation import without_mnemonic

# The usual letter of each top-level menu, by its language key.
PREFERRED = {
    "main_window_current_file": "F",
    "menu_edit_title": "E",
    "menu_view_title": "V",
    "sort_menu_title": "S",
    "filter_menu_title": "I",
    "extra_tools_menu": "T",
    "menu_bar_language": "L",
    "plugin_menu_title": "P",
    "main_window_tip_menu": "H",
    "modify_menu_title": "M",
}
_MARKED = "_menu_mnemonics"
_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
strip_mnemonic = without_mnemonic


def _with_letter(title: str, letter: str) -> str | None:
    """*title* with ``&`` before its first *letter* (any case), or None when it has none."""
    escaped = title.replace("&&", "\0\0")
    index = escaped.lower().find(letter.lower())
    if index < 0:
        return None
    return title[:index] + "&" + title[index:]


def assign_mnemonics(titles: list[str], preferred: list[str | None]) -> list[str]:
    """Each title with a mnemonic, no letter used twice.

    The preferred letter when the title has it; else the title's first unused
    Latin letter; else ``(&X)`` appended with the preferred (or first unused) letter.
    """
    used: set[str] = set()
    marked: list[str] = []
    for title, wish in zip(titles, preferred, strict=True):
        plain = strip_mnemonic(title)
        result = None
        candidates = ([wish] if wish else []) + [c for c in plain.upper() if c in _LETTERS]
        for letter in candidates:
            if letter.upper() in used:
                continue
            result = _with_letter(plain, letter)
            if result is not None:
                used.add(letter.upper())
                break
        if result is None:
            spare = next((c for c in ([wish] if wish else []) + list(_LETTERS)
                          if c.upper() not in used), None)
            if spare is None:
                marked.append(plain)
                continue
            used.add(spare.upper())
            result = f"{plain}(&{spare.upper()})"
        marked.append(result)
    return marked


def _preferred_letter(title: str) -> str | None:
    words = language_wrapper.language_word_dict
    plain = strip_mnemonic(title)
    for key, letter in PREFERRED.items():
        if words.get(key) == plain:
            return letter
    return None


def apply_menu_mnemonics(window: QWidget) -> None:
    """Give each top-level menu of *window*'s menu bar its mnemonic."""
    bar = window.menuBar()
    actions = [action for action in bar.actions() if action.text()]
    titles = [action.text() for action in actions]
    marked = assign_mnemonics(titles, [_preferred_letter(title) for title in titles])
    for action, title in zip(actions, marked, strict=True):
        action.setText(title)
    setattr(window, _MARKED, True)


def refresh_menu_mnemonics(windows) -> int:
    """Re-apply the mnemonics on every window that had them; return how many."""
    count = 0
    for window in windows:
        if getattr(window, _MARKED, False):
            apply_menu_mnemonics(window)
            count += 1
    return count
