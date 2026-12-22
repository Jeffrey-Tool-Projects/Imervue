"""Tests for the commands the Command Palette offers beyond the menu bar."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMainWindow, QTabWidget, QWidget

from Imervue.gui import command_palette as cp
from Imervue.gui import commands
from Imervue.gui.shortcut_settings_dialog import DEFAULT_SHORTCUTS, shortcut_manager


@pytest.fixture(autouse=True)
def _quiet_history(monkeypatch):
    monkeypatch.setitem(cp.settings.user_setting_dict, cp._HISTORY_KEY, {})
    monkeypatch.setattr(cp.settings, "schedule_save", lambda: None)


@pytest.fixture
def bindings():
    saved = {action: shortcut_manager.get_key(action) for action in DEFAULT_SHORTCUTS}
    yield
    for action, (key, mods) in saved.items():
        shortcut_manager.set_key(action, key, mods)


class _Window(QMainWindow):
    def __init__(self, tab=0):
        super().__init__()
        self.ran = []
        self.viewer = SimpleNamespace(run_shortcut_action=self.ran.append)
        self._main_tabs = QTabWidget()
        for _ in range(3):
            self._main_tabs.addTab(QWidget(), "")
        self._main_tabs.setCurrentIndex(tab)
        self.setCentralWidget(self._main_tabs)


def test_shortcut_text_shows_the_bound_key(qapp):
    assert commands.shortcut_text("zoom_in") == shortcut_manager.key_to_string(
        *shortcut_manager.get_key("zoom_in"))
    assert commands.shortcut_text("no_such_command") == ""


def test_action_shortcut_text_prefers_the_actions_own_key(qapp):
    action = QAction("Open")
    action.setShortcut(QKeySequence("Ctrl+O"))
    assert commands.action_shortcut_text(action) == QKeySequence("Ctrl+O").toString(
        QKeySequence.SequenceFormat.NativeText)
    plain = QAction("Zoom")
    assert commands.action_shortcut_text(plain) == ""
    plain.setProperty("shortcutAction", "zoom_in")
    assert commands.action_shortcut_text(plain) == commands.shortcut_text("zoom_in")


def test_english_label_translates_each_part():
    from Imervue.multi_language.english import english_word_dict
    key = next(k for k, v in english_word_dict.items() if v == "Command Palette")
    assert commands.english_label(("命令面板", "Other"), {"命令面板": key}) == \
        "Command Palette > Other"
    assert commands.english_label(("", "Plain"), {}) == "Plain"


def test_keyboard_actions_need_a_viewer(qapp):
    owner = QDialog()
    try:
        assert commands.keyboard_actions(QMainWindow(), owner) == []
    finally:
        owner.deleteLater()


def test_keyboard_actions_run_through_the_viewer(qapp):
    window = _Window()
    owner = QDialog()
    try:
        found = commands.keyboard_actions(window, owner)
        ids = [action.property("shortcutAction") for _path, action, _english in found]
        assert "pixel_view" in ids and "theater" in ids
        assert not {"redo_alt", "search_alt", "command_palette"} & set(ids)
        path, action, english = next(f for f in found if f[1].property("shortcutAction") == "random_image")
        assert path == ("Keyboard",) and english == "Keyboard > Random Image"
        assert action.objectName() == "keyboard.random_image" and action.isEnabled()
        action.trigger()
        assert window.ran == ["random_image"]
    finally:
        owner.deleteLater()
        window.deleteLater()


def test_keyboard_actions_off_the_imervue_tab_say_where_they_work(qapp):
    window = _Window(tab=1)
    owner = QDialog()
    try:
        _path, action, _english = commands.keyboard_actions(window, owner)[0]
        assert not action.isEnabled()
        assert action.property("disabledReason") == "Works on the Imervue tab"
    finally:
        owner.deleteLater()
        window.deleteLater()


def test_the_palette_lists_keyboard_commands_with_their_keys(qapp):
    window = _Window()
    dialog = cp.CommandPaletteDialog(window)
    try:
        dialog.show()
        dialog._input.setText("Pixel View")
        item = dialog._list.item(0)
        assert item.text().startswith("Keyboard > Pixel View")
        assert commands.shortcut_text("pixel_view") in item.text()
        QTest.keyClick(dialog._input, Qt.Key.Key_Return)
        assert window.ran == ["pixel_view"]
        assert "keyboard.pixel_view" in cp._history()
    finally:
        dialog.close()
        window.deleteLater()


def test_the_palette_finds_a_translated_command_by_its_english_name(qapp, monkeypatch):
    from Imervue.multi_language.english import english_word_dict
    key = next(k for k, v in english_word_dict.items() if v == "Command Palette")
    monkeypatch.setattr(cp.language_wrapper, "language_word_dict", {key: "命令面板"})
    window = QMainWindow()
    window.menuBar().addMenu("命令面板").addAction("命令面板")
    dialog = cp.CommandPaletteDialog(window)
    try:
        dialog._input.setText("command palette")
        assert dialog._list.count() == 1
        assert dialog._list.item(0).text() == "命令面板 > 命令面板"
        dialog._input.setText("zzzz")
        assert dialog._list.count() == 0
    finally:
        dialog.close()
        window.deleteLater()


def test_the_window_shortcut_opens_the_palette_and_follows_a_rebind(qapp, bindings):
    window = QWidget()
    opened = []
    shortcut = commands.install_palette_shortcut(window, lambda: opened.append(True))
    try:
        assert shortcut.key() == QKeySequence("Ctrl+Shift+P")
        shortcut.activated.emit()
        assert opened == [True]
        shortcut_manager.set_key("command_palette", Qt.Key.Key_K.value,
                                 Qt.KeyboardModifier.ControlModifier.value)
        commands.refresh_palette_shortcut(shortcut)
        assert shortcut.key() == QKeySequence("Ctrl+K")
        shortcut_manager.set_key("command_palette", 0, 0)
        commands.refresh_palette_shortcut(shortcut)
        assert shortcut.key().isEmpty()
        commands.refresh_palette_shortcut(None)
    finally:
        window.deleteLater()


def test_closing_shortcut_settings_refreshes_the_palette_key(monkeypatch):
    from Imervue.gui import shortcut_settings_dialog as mod
    refreshed = []
    monkeypatch.setattr(mod, "ShortcutSettingsDialog",
                        lambda parent: SimpleNamespace(exec=lambda: 0))
    monkeypatch.setattr(commands, "refresh_palette_shortcut", refreshed.append)
    mod.open_shortcut_settings(SimpleNamespace(_palette_shortcut="the shortcut"))
    mod.open_shortcut_settings(SimpleNamespace())
    assert refreshed == ["the shortcut", None]


def test_the_palette_button_opens_it_and_names_the_key_in_force(qapp, monkeypatch):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    opened = []
    button = commands.PaletteButton(lambda: opened.append(True))
    try:
        assert button.text() == button.accessibleName() != ""
        button.click()
        assert opened == [True]
        for key, tip in (("F9", f"{button.text()} (F9)"), ("", button.text())):
            monkeypatch.setattr(commands, "shortcut_text", lambda _action, key=key: key)
            qapp.sendEvent(button, QHelpEvent(QEvent.Type.ToolTip, QPoint(1, 1), QPoint(1, 1)))
            assert button.toolTip() == tip
    finally:
        button.deleteLater()
