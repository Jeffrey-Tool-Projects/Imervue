"""The Language menu names each language in its own script and ticks the one in use."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMainWindow

from Imervue.menu import language_menu as lm
from Imervue.multi_language.language_wrapper import language_wrapper


@pytest.mark.parametrize(("code", "translated", "expected"), [
    ("Japanese", "Japanese", "日本語 (Japanese)"),
    ("Japanese", "日本語", "日本語"),                 # the UI is Japanese already
    ("English", "英語", "English (英語)"),
    ("Korean", None, "한국어"),
    ("Spanish", "Español", "Español"),               # a plugin language: its own label
    ("Spanish", None, "Spanish"),
])
def test_language_label(code, translated, expected):
    assert lm.language_label(code, translated) == expected


def test_the_menu_shows_native_names_and_ticks_the_current_language(qapp, monkeypatch):
    window = QMainWindow()
    try:
        monkeypatch.setattr(language_wrapper, "language", "Korean")
        menu = lm.build_language_menu(window)
        actions = {action.data(): action for action in menu.actions()}
        assert list(actions) == [code for code, _key in lm.BUILTIN_LANGUAGES]
        assert actions["Korean"].isChecked()
        assert not actions["English"].isChecked()
        assert actions["Japanese"].text().startswith("日本語")
        monkeypatch.setattr(language_wrapper, "language", "English")
        menu.aboutToShow.emit()
        assert actions["English"].isChecked() and not actions["Korean"].isChecked()
    finally:
        window.deleteLater()


def test_unlabelled_actions_are_left_alone(qapp):
    window = QMainWindow()
    try:
        menu = lm.build_language_menu(window)
        separator = menu.addSeparator()
        lm.sync_language_menu(menu)
        assert not separator.isChecked()
    finally:
        window.deleteLater()
