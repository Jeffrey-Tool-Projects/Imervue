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


def build_language_menu(ui_we_want_to_set: ImervueMainWindow):
    """
    建立語言選單
    Build the language menu for the main UI
    """
    language_menu = ui_we_want_to_set.menuBar().addMenu(
        language_wrapper.language_word_dict.get("menu_bar_language")
    )
    language_menu.setObjectName(LANGUAGE_MENU_OBJECT_NAME)
    ui_we_want_to_set.language_menu = language_menu

    # 內建語言清單 (label_key, 語言代碼)
    builtin_languages = [
        ("language_menu_bar_english", "English"),
        ("language_menu_bar_traditional_chinese", "Traditional_Chinese"),
        ("language_menu_bar_chinese", "Chinese"),
        ("language_menu_bar_koren", "Korean"),
        ("language_menu_bar_japanese", "Japanese"),
    ]

    # 動態建立內建語言 QAction
    for label_key, lang_code in builtin_languages:
        action = QAction(language_wrapper.language_word_dict.get(label_key), language_menu)
        action.triggered.connect(lambda _, code=lang_code: set_language(code, ui_we_want_to_set))
        language_menu.addAction(action)

    return language_menu


def set_language(language: str, ui_we_want_to_set: ImervueMainWindow) -> None:
    """
    設定語言並立即套用到所有開著的視窗，不必重新啟動
    Switch the application language at once in every open window; no restart.

    ``ui_we_want_to_set`` is the window whose menu was used; the switch itself
    covers every window, so it is kept only for the menu builders' signature.
    """
    switch_language(language)
