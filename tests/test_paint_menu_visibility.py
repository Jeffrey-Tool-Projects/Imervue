"""The Imervue menu bar hides on the Paint tab, and the user can bring it back."""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtWidgets import QMainWindow, QTabWidget, QWidget

from Imervue.gui import paint_menu_visibility as pmv
from Imervue.user_settings.user_setting_dict import user_setting_dict


def test_the_menu_bar_hides_only_on_the_paint_tab():
    assert pmv.main_menu_visible(0) and pmv.main_menu_visible(1) and pmv.main_menu_visible(3)
    assert not pmv.main_menu_visible(pmv.PAINT_TAB_INDEX)
    assert not pmv.main_menu_visible(0, theater=True)


def test_the_user_can_keep_it_on_paint():
    user_setting_dict[pmv.SHOW_ON_PAINT_KEY] = True
    assert pmv.main_menu_visible(pmv.PAINT_TAB_INDEX)
    user_setting_dict[pmv.SHOW_ON_PAINT_KEY] = "yes"     # malformed reads as not kept
    assert not pmv.main_menu_visible(pmv.PAINT_TAB_INDEX)


class _Spy:
    def __init__(self):
        self.calls = []

    def info(self, text, action=None):
        self.calls.append((text, action))


def _window(qapp):
    window = QMainWindow()
    window.menuBar().addMenu("File")
    window._main_tabs = QTabWidget()
    for name in ("Imervue", "Modify", "Paint"):
        window._main_tabs.addTab(QWidget(), name)
    window.toast = _Spy()
    return window


def test_switching_to_paint_hides_it_and_the_notice_brings_it_back(qapp):
    window = _window(qapp)
    try:
        window._main_tabs.setCurrentIndex(2)
        pmv.sync_main_menu_bar(window)
        assert window.menuBar().isHidden()
        pmv.hint_hidden_menu_once(window)
        pmv.hint_hidden_menu_once(window)             # once a session
        (text, (label, show_it)), = window.toast.calls
        assert "View > Show Imervue Menu Bar" in text and label == "Show It"
        show_it()
        assert not window.menuBar().isHidden()
        assert user_setting_dict[pmv.SHOW_ON_PAINT_KEY] is True
        pmv.set_main_menu_on_paint(window, False)
        assert window.menuBar().isHidden()
        window._main_tabs.setCurrentIndex(0)
        pmv.sync_main_menu_bar(window)
        assert not window.menuBar().isHidden()
    finally:
        window.deleteLater()


def test_no_notice_when_the_user_keeps_the_menu_bar(qapp):
    window = _window(qapp)
    try:
        user_setting_dict[pmv.SHOW_ON_PAINT_KEY] = True
        pmv.hint_hidden_menu_once(window)
        assert window.toast.calls == []
    finally:
        window.deleteLater()


def test_a_window_without_main_tabs_is_left_alone():
    pmv.sync_main_menu_bar(SimpleNamespace())    # a standalone Paint window
