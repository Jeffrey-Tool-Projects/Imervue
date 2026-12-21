"""Integration: a live language switch on the real main window leaves no stale UI string.

The main window builds GL widgets, so the module carries the headless-CI skip.
"""
from _qt_skip import pytestmark  # noqa: E402,F401

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QTabBar, QWidget

from Imervue.gui.live_language import switch_language
from Imervue.multi_language.english import english_word_dict
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict
from Imervue.system.qt_translations import install_qt_translations


def _english_only_texts() -> set[str]:
    """English strings that are not also the Traditional Chinese text of some key."""
    chinese = set(traditional_chinese_word_dict.values())
    return {value for key, value in english_word_dict.items()
            if value.strip() and value not in chinese
            and traditional_chinese_word_dict.get(key, value) != value}


def _shown_texts(window) -> list[str]:
    texts = [action.text() for action in window.findChildren(QAction)]
    for widget in [window, *window.findChildren(QWidget)]:
        texts.append(widget.toolTip())
        if isinstance(widget, QLabel):
            texts.append(widget.text())
        if isinstance(widget, QTabBar):
            texts.extend(widget.tabText(i) for i in range(widget.count()))
    return [text for text in texts if text]


@pytest.fixture
def window(qapp, monkeypatch):
    from Imervue.Imervue_main_window import ImervueMainWindow
    monkeypatch.setattr(ImervueMainWindow, "_maybe_show_whats_new", lambda self: None)
    original = language_wrapper.language
    language_wrapper.reset_language("English")
    win = ImervueMainWindow()
    yield win
    language_wrapper.reset_language(original)
    install_qt_translations(qapp, original)
    win._release_for_close()  # noqa: SLF001 - stops the watchdog and tree workers
    ImervueMainWindow._live_windows.discard(win)  # noqa: SLF001
    win.deleteLater()


def test_switching_retranslates_menus_tabs_and_labels(window):
    english_only = _english_only_texts()
    before = [text for text in _shown_texts(window) if text in english_only]
    assert len(before) > 100          # the window really is built in English

    assert switch_language("Traditional_Chinese") is True

    stale = sorted({text for text in _shown_texts(window) if text in english_only})
    assert stale == []
    language_title = traditional_chinese_word_dict["menu_bar_language"]
    # Language sits in View now, so it has no menu-bar mnemonic of its own;
    # the top-level menus get theirs back after the switch.
    assert window.language_menu.title() == language_title
    assert window._view_menu.title() == f"{traditional_chinese_word_dict['menu_view_title']}(&V)"


def test_the_language_menu_switches_without_a_dialog(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from Imervue.menu.language_menu import set_language

    def refuse(*_args, **_kwargs):
        raise AssertionError("no restart prompt is expected")

    monkeypatch.setattr(QMessageBox, "exec", refuse)
    set_language("Japanese", window)
    assert language_wrapper.language == "Japanese"
    set_language("English", window)
    assert language_wrapper.language == "English"
