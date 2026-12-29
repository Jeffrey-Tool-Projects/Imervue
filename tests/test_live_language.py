"""Tests for switching the UI language while windows are open."""
import sys
import types

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDockWidget, QGroupBox, QLabel, QLineEdit, QListWidget,
    QMainWindow, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget,
    QToolBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from Imervue.gui import live_language
from Imervue.gui.live_language import retranslate_widgets, switch_language
from Imervue.multi_language.english import english_word_dict
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict
from Imervue.system.qt_translations import install_qt_translations
from Imervue.user_settings.user_setting_dict import user_setting_dict

FILE_NAME = "holiday.jpg"


def _distinct_keys(count: int) -> list[str]:
    """Keys whose English text is unique and differs in Traditional Chinese."""
    seen: dict[str, int] = {}
    for value in english_word_dict.values():
        seen[value] = seen.get(value, 0) + 1
    keys = [key for key, value in english_word_dict.items()
            if seen[value] == 1 and "{" not in value and value.strip()
            and traditional_chinese_word_dict.get(key, value) != value
            and traditional_chinese_word_dict[key] not in english_word_dict.values()]
    return keys[:count]


KEYS = _distinct_keys(24)
EN = [english_word_dict[key] for key in KEYS]
ZH = [traditional_chinese_word_dict[key] for key in KEYS]


@pytest.fixture(autouse=True)
def english_ui(qapp):
    original = language_wrapper.language
    language_wrapper.reset_language("English")
    yield
    language_wrapper.reset_language(original)
    install_qt_translations(qapp, original)


def _build_window() -> QMainWindow:
    window = QMainWindow()
    menu = window.menuBar().addMenu(EN[0])
    menu.addAction(QAction(EN[1], menu))
    loose = QAction(EN[2])
    loose.setStatusTip(EN[3])
    window.addAction(loose)
    window._loose_action = loose
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.addWidget(QLabel(f"{EN[4]}:"))
    layout.addWidget(QLabel(FILE_NAME))
    button = QPushButton(EN[5])
    button.setToolTip(EN[6])
    layout.addWidget(button)
    combo = QComboBox()
    combo.addItem(EN[7], "first")
    combo.addItem(FILE_NAME, "second")
    layout.addWidget(combo)
    box = QGroupBox(EN[8])
    layout.addWidget(box)
    edit = QLineEdit()
    edit.setPlaceholderText(EN[9])
    edit.setText(EN[10])        # user input is never translated
    layout.addWidget(edit)
    spin = QSpinBox()
    spin.setSuffix(f" {EN[11]}")
    spin.setSpecialValueText(EN[12])
    layout.addWidget(spin)
    _add_item_views(layout)
    tabs = QTabWidget()
    tabs.addTab(page, EN[13])
    tabs.setTabToolTip(0, EN[14])
    window.setCentralWidget(tabs)
    dock = QDockWidget(EN[15], window)
    window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    return window


def _add_item_views(layout) -> None:
    listing = QListWidget()
    listing.addItem(EN[16])
    layout.addWidget(listing)
    tree = QTreeWidget()
    tree.setHeaderLabels([EN[17]])
    parent = QTreeWidgetItem([EN[18]])
    parent.addChild(QTreeWidgetItem([EN[19]]))
    tree.addTopLevelItem(parent)
    layout.addWidget(tree)
    table = QTableWidget(1, 1)
    table.setHorizontalHeaderItem(0, QTableWidgetItem(EN[20]))
    table.setItem(0, 0, QTableWidgetItem(EN[21]))
    layout.addWidget(table)
    toolbox = QToolBox()
    toolbox.addItem(QWidget(), EN[22])
    layout.addWidget(toolbox)


def _texts(window: QMainWindow) -> dict:
    menu = window.menuBar().actions()[0].menu()
    page = window.centralWidget().widget(0)
    labels = page.findChildren(QLabel)
    combo = page.findChild(QComboBox)
    tree = page.findChild(QTreeWidget)
    table = page.findChild(QTableWidget)
    return {
        "menu": menu.title(), "menu_action": menu.actions()[0].text(),
        "loose": window._loose_action.text(), "loose_tip": window._loose_action.statusTip(),
        "label": labels[0].text(), "file_label": labels[1].text(),
        "button": page.findChild(QPushButton).text(),
        "button_tip": page.findChild(QPushButton).toolTip(),
        "combo": combo.itemText(0), "combo_file": combo.itemText(1),
        "combo_data": combo.itemData(0),
        "group": page.findChild(QGroupBox).title(),
        "placeholder": page.findChild(QLineEdit).placeholderText(),
        "typed": page.findChild(QLineEdit).text(),
        "suffix": page.findChild(QSpinBox).suffix(),
        "special": page.findChild(QSpinBox).specialValueText(),
        "list": page.findChild(QListWidget).item(0).text(),
        "tree_header": tree.headerItem().text(0),
        "tree_parent": tree.topLevelItem(0).text(0),
        "tree_child": tree.topLevelItem(0).child(0).text(0),
        "table_header": table.horizontalHeaderItem(0).text(),
        "table_cell": table.item(0, 0).text(),
        "toolbox": page.findChild(QToolBox).itemText(0),
        "tab": window.centralWidget().tabText(0),
        "tab_tip": window.centralWidget().tabToolTip(0),
        "dock": window.findChild(QDockWidget).windowTitle(),
    }


def _expected(words: list[str]) -> dict:
    return {
        "menu": words[0], "menu_action": words[1], "loose": words[2],
        "loose_tip": words[3], "label": f"{words[4]}:", "file_label": FILE_NAME,
        "button": words[5], "button_tip": words[6], "combo": words[7],
        "combo_file": FILE_NAME, "combo_data": "first", "group": words[8],
        "placeholder": words[9], "typed": EN[10], "suffix": f" {words[11]}",
        "special": words[12], "list": words[16], "tree_header": words[17],
        "tree_parent": words[18], "tree_child": words[19], "table_header": words[20],
        "table_cell": words[21], "toolbox": words[22], "tab": words[13],
        "tab_tip": words[14], "dock": words[15],
    }


def test_switch_retranslates_an_open_window_and_back(qapp):
    window = _build_window()
    try:
        assert _texts(window) == _expected(EN)
        assert switch_language("Traditional_Chinese") is True
        assert language_wrapper.language == "Traditional_Chinese"
        assert user_setting_dict["language"] == "Traditional_Chinese"
        assert _texts(window) == _expected(ZH)
        assert switch_language("English") is True
        assert _texts(window) == _expected(EN)
    finally:
        window.deleteLater()


def test_language_switch_preserves_custom_preset_names_and_selection(qapp, monkeypatch):
    from Imervue.gui.develop_presets_dialog import DevelopPresetsDialog
    from Imervue.gui.watch_folder_dialog import WatchFolderDialog

    names = ["Delete", "刪除"]
    monkeypatch.setitem(user_setting_dict, "develop_presets", {
        names[0]: {"exposure": -1}, names[1]: {"exposure": 0.9},
    })
    develop = DevelopPresetsDialog(None)
    watch = WatchFolderDialog(None)
    try:
        listing, combo = develop._list, watch._preset_combo
        listing.setCurrentRow(0)
        for widget in (listing, combo):
            widget.setToolTip(EN[6])
        assert switch_language("Traditional_Chinese")
        assert listing.toolTip() == combo.toolTip() == ZH[6]
        assert develop.windowTitle() == "顯影預設集"
        assert [listing.item(i).text() for i in range(listing.count())] == names
        assert [combo.itemText(i) for i in range(combo.count())] == names
        assert develop._selected_recipe().exposure == -1
        assert watch._preset_store.get(combo.currentText()).exposure == -1
    finally:
        develop.deleteLater()
        watch.deleteLater()


def test_switch_updates_active_watch_and_pending_status_without_scanning(
        qapp, tmp_path, monkeypatch, pump_until):
    from Imervue.gui.watch_folder_dialog import WatchFolderDialog

    monkeypatch.setitem(user_setting_dict, "develop_presets", {"Warm": {"exposure": 1}})
    watch = WatchFolderDialog(None)
    watch.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    service = watch._service
    monkeypatch.setattr(service, "_start_observer", lambda _: True)
    try:
        watch._folder_edit.setText(str(tmp_path))
        watch.show()
        watch._toggle.click()
        (tmp_path / "waiting.png").touch()
        service.recheck()
        pending, generation = watch._pending, service._generation
        assert pending is not None and watch._retry.isVisible()
        monkeypatch.setattr(service, "_snapshot", lambda _: pytest.fail("unexpected rescan"))
        assert switch_language("Traditional_Chinese")
        zh = traditional_chinese_word_dict
        assert pump_until(lambda: zh["annotation_save_failed"] in watch._status.text())
        assert "監看中" in watch._status.text() and zh["jobs_pending"] in watch._status.text()
        assert watch._retry.text() == zh["image_issues_retry"]
        assert watch._pending is pending and service._generation == generation
        assert service.root == str(tmp_path) and not watch._preset_combo.isEnabled()
    finally:
        watch.close()
        watch.deleteLater()


def test_switch_to_the_active_language_changes_nothing(qapp):
    window = _build_window()
    try:
        user_setting_dict["language"] = "Japanese"
        assert switch_language("English") is True
        assert user_setting_dict["language"] == "Japanese"
        assert _texts(window) == _expected(EN)
    finally:
        window.deleteLater()


def test_unknown_language_is_refused(qapp, monkeypatch):
    monkeypatch.setattr(live_language, "apply_saved_language", lambda _code: None)
    window = _build_window()
    try:
        assert switch_language("Klingon") is False
        assert language_wrapper.language == "English"
        assert _texts(window) == _expected(EN)
    finally:
        window.deleteLater()


def test_switch_without_an_application_only_changes_the_language(monkeypatch):
    monkeypatch.setattr(QApplication, "instance", staticmethod(lambda: None))
    assert switch_language("Traditional_Chinese") is True
    assert language_wrapper.language == "Traditional_Chinese"


def test_rigora_dictionaries_follow_when_imported(qapp, monkeypatch):
    class FakeWrapper:
        def __init__(self):
            self.choose_language_dict = {
                "English": {"puppet": "Puppet rig"},
                "Traditional_Chinese": {"puppet": "人偶骨架"},
            }
            self.language = "English"
            self.language_word_dict = self.choose_language_dict["English"]

        def reset_language(self, language):
            if language in self.choose_language_dict:
                self.language = language
                self.language_word_dict = self.choose_language_dict[language]

    fake = types.SimpleNamespace(language_wrapper=FakeWrapper())
    monkeypatch.setitem(sys.modules, live_language._RIGORA_LANGUAGE_MODULE, fake)
    label = QLabel("Puppet rig")
    try:
        assert switch_language("Traditional_Chinese") is True
        assert fake.language_wrapper.language == "Traditional_Chinese"
        assert label.text() == "人偶骨架"
    finally:
        label.deleteLater()


def test_retranslate_counts_changes_and_skips_deleted_roots(qapp):
    label = QLabel("Alpha")
    button = QPushButton("Unknown")
    gone = QLabel("Alpha")
    shiboken6.delete(gone)
    try:
        assert retranslate_widgets([label, button, gone], {"Alpha": "甲"}) == 1
        assert label.text() == "甲"
        assert button.text() == "Unknown"
        assert retranslate_widgets([], {"Alpha": "甲"}) == 0
    finally:
        label.deleteLater()
        button.deleteLater()


def test_each_object_is_translated_once(qapp):
    # "A" -> "B" and "B" -> "C": a second visit would turn the label into "C".
    window = QMainWindow()
    label = QLabel("A", window)
    window.setCentralWidget(label)
    try:
        assert retranslate_widgets([window, label], {"A": "B", "B": "C"}) == 1
        assert label.text() == "B"
    finally:
        window.deleteLater()
