from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction

from Imervue.gui.live_language import switch_language
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow


# Object name of the Language menu; plugin init finds the menu by it rather
# than through a cached wrapper (see Imervue/gui/menu_tree.py).
LANGUAGE_MENU_OBJECT_NAME = "language_menu"

# Built-in languages: (code, label key) in menu order, and each one's own name.
BUILTIN_LANGUAGES = (
    ("English", "language_menu_bar_english"),
    ("Traditional_Chinese", "language_menu_bar_traditional_chinese"),
    ("Chinese", "language_menu_bar_chinese"),
    ("Korean", "language_menu_bar_koren"),
    ("Japanese", "language_menu_bar_japanese"),
)
NATIVE_LANGUAGE_NAMES = {
    "English": "English",
    "Traditional_Chinese": "繁體中文",
    "Chinese": "简体中文",
    "Korean": "한국어",
    "Japanese": "日本語",
}


def language_label(code: str, translated: str | None) -> str:
    """A language's menu text: its own name, then the UI language's name for it.

    The entries were named only in the current UI language, so someone who
    switched to a language they cannot read could not find their way back.
    """
    native = NATIVE_LANGUAGE_NAMES.get(code)
    if native is None:
        return translated or code
    if not translated or translated == native:
        return native
    return f"{native} ({translated})"


def sync_language_menu(menu) -> None:
    """Relabel the built-in entries and tick the language in use (run as the menu opens)."""
    words = language_wrapper.language_word_dict
    keys = dict(BUILTIN_LANGUAGES)
    for action in menu.actions():
        code = action.data()
        if not isinstance(code, str) or not code:
            continue
        if code in keys:
            action.setText(language_label(code, words.get(keys[code])))
        action.setChecked(code == language_wrapper.language)


def build_language_menu(ui_we_want_to_set: ImervueMainWindow, parent=None):
    """
    建立語言選單
    Build the language menu: on the menu bar, or inside *parent* (the window puts it in View)
    """
    owner = parent if parent is not None else ui_we_want_to_set.menuBar()
    language_menu = owner.addMenu(
        language_wrapper.language_word_dict.get("menu_bar_language")
    )
    language_menu.setObjectName(LANGUAGE_MENU_OBJECT_NAME)
    ui_we_want_to_set.language_menu = language_menu

    for lang_code, _label_key in BUILTIN_LANGUAGES:
        action = QAction(lang_code, language_menu)
        action.setData(lang_code)
        action.setCheckable(True)
        action.triggered.connect(lambda _, code=lang_code: set_language(code, ui_we_want_to_set))
        language_menu.addAction(action)
    sync_language_menu(language_menu)
    language_menu.aboutToShow.connect(lambda: sync_language_menu(language_menu))

    return language_menu


def set_language(language: str, ui_we_want_to_set: ImervueMainWindow) -> None:
    """
    設定語言並立即套用到所有開著的視窗，不必重新啟動
    Switch the application language at once in every open window; no restart.

    ``ui_we_want_to_set`` is the window whose menu was used; the switch itself
    covers every window, so it is kept only for the menu builders' signature.
    """
    switch_language(language)
