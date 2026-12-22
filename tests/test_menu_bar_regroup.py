"""Tests for the Edit menu and the top-level menu mnemonics."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QMainWindow, QTabWidget, QWidget

from Imervue.gui.shortcut_settings_dialog import DEFAULT_SHORTCUTS, shortcut_manager
from Imervue.menu import edit_menu, menu_mnemonics
from Imervue.menu.menu_mnemonics import assign_mnemonics, strip_mnemonic
from Imervue.multi_language.retranslation import translate_text, without_mnemonic


@pytest.fixture
def bindings():
    saved = {action: shortcut_manager.get_key(action) for action in DEFAULT_SHORTCUTS}
    yield
    for action, (key, mods) in saved.items():
        shortcut_manager.set_key(action, key, mods)


class _Viewer:
    def __init__(self):
        self.ran = []

    def run_shortcut_action(self, action):
        self.ran.append(action)


class _Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.viewer = _Viewer()
        self._main_tabs = QTabWidget()
        for _ in range(3):
            self._main_tabs.addTab(QWidget(), "")
        self.setCentralWidget(self._main_tabs)


@pytest.fixture
def window(qapp):
    w = _Window()
    yield w
    w.deleteLater()


# ---------------------------------------------------------------------------
# Mnemonics (pure)
# ---------------------------------------------------------------------------

def test_without_mnemonic_drops_the_space_before_a_suffix():
    assert without_mnemonic("檔案  (&F)") == "檔案"
    assert without_mnemonic(" " * 50_000 + "x") == " " * 50_000 + "x"      # quick on any text


def test_without_mnemonic_drops_markers_but_keeps_a_doubled_ampersand():
    assert without_mnemonic("&File") == "File"
    assert without_mnemonic("檔案(&F)") == "檔案"
    assert without_mnemonic("Tags && Albums") == "Tags && Albums"
    assert without_mnemonic("&Tags && Albums") == "Tags && Albums"
    assert strip_mnemonic is without_mnemonic


def test_the_usual_letter_is_used_when_the_title_has_it():
    assert assign_mnemonics(["File", "Edit", "View"], ["F", "E", "V"]) == \
        ["&File", "&Edit", "&View"]


def test_a_letter_is_never_used_twice():
    titles = assign_mnemonics(["Sort", "Settings", "Filter"], ["S", "S", "I"])
    assert titles == ["&Sort", "S&ettings", "F&ilter"]


def test_a_title_without_its_letter_takes_another_of_its_own():
    assert assign_mnemonics(["Datei", "Ansicht"], ["F", "V"]) == ["&Datei", "&Ansicht"]


def test_a_title_without_latin_letters_gets_a_suffix():
    assert assign_mnemonics(["檔案", "編輯", "其他"], ["F", "E", None]) == \
        ["檔案(&F)", "編輯(&E)", "其他(&A)"]


def test_marks_are_replaced_not_stacked():
    assert assign_mnemonics(["&File"], ["F"]) == ["&File"]
    assert assign_mnemonics(["檔案(&F)"], ["F"]) == ["檔案(&F)"]


def test_a_doubled_ampersand_is_not_taken_for_a_letter():
    assert assign_mnemonics(["Tags && Albums"], ["T"]) == ["&Tags && Albums"]


def test_when_every_letter_is_taken_the_title_stays_plain():
    titles = [chr(ord("A") + i) for i in range(26)] + ["中"]
    result = assign_mnemonics(titles, [None] * 27)
    assert result[-1] == "中"


def test_a_marked_menu_title_still_translates():
    lookup = {"File": "檔案"}
    assert translate_text("&File", lookup) == "檔案"
    assert translate_text("File(&F)", lookup) == "檔案"
    assert translate_text("&Unknown", lookup) is None


# ---------------------------------------------------------------------------
# On a window
# ---------------------------------------------------------------------------

def test_apply_marks_each_top_menu_and_refresh_follows_a_language_change(window, monkeypatch):
    words = {"main_window_current_file": "File", "menu_edit_title": "Edit"}
    monkeypatch.setattr(menu_mnemonics.language_wrapper, "language_word_dict", words)
    bar = window.menuBar()
    file_menu, edit = bar.addMenu("File"), bar.addMenu("Edit")
    bar.addMenu("Extras")
    menu_mnemonics.apply_menu_mnemonics(window)
    assert [a.text() for a in bar.actions()] == ["&File", "&Edit", "E&xtras"]
    file_menu.setTitle("檔案")
    edit.setTitle("編輯")
    monkeypatch.setattr(menu_mnemonics.language_wrapper, "language_word_dict",
                        {"main_window_current_file": "檔案", "menu_edit_title": "編輯"})
    other = QMainWindow()
    try:
        assert menu_mnemonics.refresh_menu_mnemonics([window, other]) == 1
    finally:
        other.deleteLater()
    assert [a.text() for a in bar.actions()] == ["檔案(&F)", "編輯(&E)", "E&xtras"]


# ---------------------------------------------------------------------------
# The Edit menu
# ---------------------------------------------------------------------------

def test_the_edit_menu_runs_each_command_through_the_viewer(window):
    menu = edit_menu.build_edit_menu(window)
    commands = [a.property("shortcutAction") for a in menu.actions() if not a.isSeparator()]
    assert commands == [c for c, _sep in edit_menu.EDIT_COMMANDS]
    assert sum(a.isSeparator() for a in menu.actions()) == 3
    undo = next(a for a in menu.actions() if a.property("shortcutAction") == "undo")
    assert undo.text() == "Undo" and undo.objectName() == "edit.undo"
    undo.trigger()
    assert window.viewer.ran == ["undo"]


def test_the_edit_menu_shows_keys_without_taking_them_from_the_tabs(window):
    menu = edit_menu.build_edit_menu(window)
    copy = next(a for a in menu.actions() if a.property("shortcutAction") == "copy")
    assert copy.shortcut() == QKeySequence("Ctrl+C")
    assert copy.shortcutContext() == Qt.ShortcutContext.WidgetShortcut


def test_the_edit_menu_follows_a_rebind_when_it_opens(window, bindings):
    menu = edit_menu.build_edit_menu(window)
    goto = next(a for a in menu.actions() if a.property("shortcutAction") == "goto")
    shortcut_manager.set_key("goto", Qt.Key.Key_J.value, Qt.KeyboardModifier.ControlModifier.value)
    menu.aboutToShow.emit()
    assert goto.shortcut() == QKeySequence("Ctrl+J")
    shortcut_manager.set_key("goto", 0, 0)
    edit_menu.refresh_edit_menu(window, menu)
    assert goto.shortcut().isEmpty()


def test_off_the_imervue_tab_the_edit_menu_says_where_it_works(window):
    menu = edit_menu.build_edit_menu(window)
    window._main_tabs.setCurrentIndex(1)
    edit_menu.refresh_edit_menu(window, menu)
    undo = next(a for a in menu.actions() if a.property("shortcutAction") == "undo")
    assert not undo.isEnabled()
    assert undo.property("disabledReason") == "Works on the Imervue tab"
    window._main_tabs.setCurrentIndex(0)
    edit_menu.refresh_edit_menu(window, menu)
    assert undo.isEnabled() and undo.property("disabledReason") == ""


def test_the_edit_menu_without_a_viewer_does_nothing(qapp):
    window = QMainWindow()
    try:
        menu = edit_menu.build_edit_menu(window)
        menu.actions()[0].trigger()
        assert menu.actions()[0].isEnabled()
    finally:
        window.deleteLater()


# ---------------------------------------------------------------------------
# File / Edit / View / Image / Library / Tools / Plugins / Help
# ---------------------------------------------------------------------------

def test_plugins_goes_before_help(qapp):
    from Imervue.menu.plugin_menu import build_plugin_menu
    window = QMainWindow()
    try:
        window.menuBar().addMenu("Tools")
        window._help_menu = window.menuBar().addMenu("Help")
        build_plugin_menu(window)
        assert [a.text() for a in window.menuBar().actions()] == ["Tools", "Plugins", "Help"]
    finally:
        window.deleteLater()


def test_plugins_is_appended_without_a_help_menu(qapp):
    from Imervue.menu.plugin_menu import build_plugin_menu
    window = QMainWindow()
    try:
        window.menuBar().addMenu("Tools")
        build_plugin_menu(window)
        assert [a.text() for a in window.menuBar().actions()] == ["Tools", "Plugins"]
    finally:
        window.deleteLater()


def test_sort_filter_and_language_build_inside_a_parent(qapp):
    from PySide6.QtWidgets import QMenu

    from Imervue.menu.filter_menu import build_filter_menu
    from Imervue.menu.language_menu import build_language_menu
    from Imervue.menu.sort_menu import build_sort_menu
    window = QMainWindow()
    window.set_filter_condition = lambda *_a: None
    parent = QMenu("Library")
    try:
        build_sort_menu(window, parent)
        build_filter_menu(window, parent)
        build_language_menu(window, parent)
        assert window.menuBar().actions() == []
        assert [a.menu() is not None for a in parent.actions()] == [True, True, True]
        assert window.language_menu.menuAction() is parent.actions()[-1]
    finally:
        window.deleteLater()


def test_modify_goes_first_in_its_parent(qapp):
    from PySide6.QtWidgets import QMenu

    from Imervue.menu.modify_menu import build_modify_menu
    window = QMainWindow()
    image = QMenu("Image")
    image.addMenu("Develop")
    try:
        build_modify_menu(window, image)
        assert image.actions()[0] is window._modify_menu_action
        assert not window._modify_menu_action.isVisible()
        empty = QMenu("Empty")
        build_modify_menu(window, empty)
        assert empty.actions() == [window._modify_menu_action]
        build_modify_menu(window)
        assert window.menuBar().actions() == [window._modify_menu_action]
    finally:
        window.deleteLater()
