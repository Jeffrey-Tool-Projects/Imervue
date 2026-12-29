"""Characterisation test for the widgets ``ImervueMainWindow``'s constructor creates.

Pins every instance attribute on a freshly built main window: its name, its
type, and the value of flags, numbers, strings and ``None``, plus each
``QTimer``'s interval and single-shot flag. Generated before the ``_build_*``
layout methods moved to ``gui/main_window_layout.py`` (where the whole
817-widget tree was also compared once, unchanged), so a builder cannot drop,
rename or retype a widget the rest of the window relies on.
"""
from __future__ import annotations

from importlib.util import find_spec

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from _qt_skip import pytestmark  # noqa: E402,F401

_HAS_RIGORA = find_spec("rigora") is not None

_EXPECTED = {'_browse_mode': ('str', 'grid'),
 '_browse_empty_state': ('BrowserEmptyState',),
 '_browse_window': ('QMainWindow',),
 '_browse_controls': ('BrowseControls',),
 '_deep_zoom_chrome': ('DeepZoomChrome',),
 '_error_notifier': ('ErrorNotifier',),
 '_dual_active': ('bool', False),
 '_filter_menu': ('QMenu',),
 '_filter_bar': ('ImageFilterBar',),
 '_filename_row': ('QWidget',),
 '_folder_change_events': ('int', 0),
 '_folder_change_last_path': ('str', ''),
 '_folder_refresh_timer': ('QTimer', 500, True),
 '_folder_tab_shortcuts': ('list',),
 '_folder_view_sessions': ('dict',),
 '_folder_watcher': ('FolderPoller',),
 '_follows_app_state': ('bool', True),
 '_help_menu': ('QMenu',),
 '_image_issue_dock': ('QDockWidget',),
 '_image_metadata_index': ('ImageMetadataIndex',),
 '_image_tabs': ('list',),
 '_job_indicator': ('JobIndicator',),
 '_last_screen_avail': ('NoneType', None),
 '_info_dock': ('QDockWidget',),
 '_main_tabs': ('QTabWidget',),
 '_memory_pressure': ('MemoryPressureIndicator',),
 '_menu_mnemonics': ('bool', True),
 '_mode_action_grid': ('QAction',),
 '_mode_action_list': ('QAction',),
 '_modify_menu_action': ('QAction',),
 '_modify_canvas_host': ('CanvasHost',),
 '_modify_properties_dock': ('QDockWidget',),
 '_modify_tools_dock': ('QDockWidget',),
 '_modify_window': ('QMainWindow',),
 '_paint_page': ('QWidget',),
 '_palette_shortcut': ('QShortcut',),
 '_pet_page': ('NoneType', None),
 '_pet_tray': ('NoneType', None),
 '_plugin_menu': ('QMenu',),
 '_plugin_menu_entries': ('list',),
 '_pre_dual_mode': ('str', 'grid'),
 '_progress_bar': ('QProgressBar',),
 '_progress_hide_timer': ('QTimer', 800, True),
 '_puppet_page': ('NoneType', None),
 '_recent_folder_menu': ('QMenu',),
 '_recent_image_menu': ('QMenu',),
 '_recent_menu': ('QMenu',),
 '_restoring_filter_controls': ('bool', False),
 '_screen_adapt_timer': ('QTimer', 300, True),
 '_screen_signal_connected': ('bool', False),
 '_sort_menu': ('QMenu',),
 '_startup_finished': ('bool', True),
 '_startup_folder': ('str', ''),
 '_status_bar': ('QStatusBar',),
 '_status_fields': ('ViewerStatusFields',),
 '_status_info_cursor': ('QLabel',),
 '_status_info_index': ('QLabel',),
 '_status_info_label': ('QLabel',),
 '_status_info_resolution': ('QLabel',),
 '_status_info_size': ('QLabel',),
 '_status_info_zoom': ('QLabel',),
 '_status_label': ('StatusMessage',),
 '_tab_bar': ('QTabBar',),
 '_tab_switching': ('bool', False),
 '_tree_dock': ('QDockWidget',),
 '_tree_panel': ('QWidget',),
 '_video_edit': ('NoneType', None),
 '_video_page': ('QWidget',),
 '_view_menu': ('QMenu',),
 '_view_stack': ('QStackedWidget',),
 '_workspace_tab_bar': ('QTabBar',),
 'breadcrumb': ('BreadcrumbBar',),
 'clipboard_monitor': ('ClipboardMonitor',),
 'customContextMenuRequested': ('SignalInstance',),
 'date_from_filter': ('QLineEdit',),
 'date_to_filter': ('QLineEdit',),
 'destroyed': ('SignalInstance',),
 'dual_view': ('DualImageView',),
 'exif_sidebar': ('ExifSidebar',),
 'filename_label': ('ElidedLabel',),
 'icon': ('QIcon',),
 'iconSizeChanged': ('SignalInstance',),
 'icon_path': ('WindowsPath',),
 'id': ('str', 'Imervue'),
 'image_filter': ('QLineEdit',),
 'image_issue_panel': ('ImageIssuePanel',),
 'image_list_view': ('ImageListView',),
 'language_menu': ('QMenu',),
 'language_wrapper': ('LanguageWrapper',),
 'missing_batch_button': ('QPushButton',),
 'model': ('FileTreeSortProxy',),
 'modify_panel': ('DevelopPanel',),
 'objectNameChanged': ('SignalInstance',),
 'pet_workspace': ('NoneType', None),
 'plugin_manager': ('PluginManager',),
 'puppet_workspace': ('NoneType', None),
 'rating_filter': ('QComboBox',),
 'tabifiedDockWidgetActivated': ('SignalInstance',),
 'tag_filter': ('QComboBox',),
 'toast': ('ToastManager',),
 'toolButtonStyleChanged': ('SignalInstance',),
 'tree': ('_FileTreeView',),
 'tree_search': ('QLineEdit',),
 'viewer': ('GPUImageView',),
 'windowIconChanged': ('SignalInstance',),
 'windowIconTextChanged': ('SignalInstance',),
 'windowTitleChanged': ('SignalInstance',)}


def _describe(value):
    if isinstance(value, QTimer):
        return ("QTimer", value.interval(), value.isSingleShot())
    if value is None or isinstance(value, (bool, int, float, str)):
        return (type(value).__name__, value)
    return (type(value).__name__,)


@pytest.fixture
def window(qapp, monkeypatch):
    from Imervue.Imervue_main_window import ImervueMainWindow
    monkeypatch.setattr(ImervueMainWindow, "_maybe_show_whats_new", lambda self: None)
    win = ImervueMainWindow()
    win._finish_startup()  # noqa: SLF001 - plugins load just after the window shows
    yield win
    _close(win)


def test_constructed_attributes_are_unchanged(window):
    actual = {k: _describe(v) for k, v in sorted(vars(window).items()) if k != "__METAOBJECT__"}
    assert sorted(actual) == sorted(_EXPECTED)
    for name, expected in _EXPECTED.items():
        assert actual[name] == expected, name


def test_layout_builders_come_from_the_mixin():
    from Imervue.gui.main_window_layout import MainWindowLayoutMixin
    from Imervue.Imervue_main_window import ImervueMainWindow
    for name in ("_build_file_tree", "_build_viewer_column", "_build_image_tab_bar",
                 "_build_view_stack", "_build_workspace_tabs", "_build_status_bar"):
        assert getattr(ImervueMainWindow, name) is getattr(MainWindowLayoutMixin, name), name


def test_every_tab_includes_help_for_controls_and_menus(window, qapp):
    from PySide6.QtWidgets import (
        QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox,
        QKeySequenceEdit, QLineEdit, QMenu, QPlainTextEdit, QTextEdit, QWidget,
    )
    kinds = (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox,
             QKeySequenceEdit, QLineEdit, QPlainTextEdit, QTextEdit)
    window.open_puppet_tab()
    window.open_desktop_pet_tab()
    assert window._main_tabs.count() == 6
    for index in range(window._main_tabs.count()):
        window._main_tabs.setCurrentIndex(index)
        qapp.processEvents()
        page = window._main_tabs.widget(index)
        controls = [widget for widget in page.findChildren(QWidget) if isinstance(widget, kinds)]
        assert controls
        assert not [(type(widget).__name__, widget.objectName()) for widget in controls
                    if not widget.toolTip()]
        for menu in page.findChildren(QMenu):
            assert menu.toolTipsVisible()
            assert all(action.toolTip() for action in menu.actions()
                       if action.text() and not action.isSeparator())


def test_foreground_tree_refresh_with_paint_and_tooltips_does_not_reenter(
    window, tmp_path, qapp, pump_until, monkeypatch,
):
    import sys
    from pathlib import Path
    from unittest.mock import MagicMock

    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QShowEvent

    (tmp_path / "album").mkdir()
    window.model.setRootPath(str(tmp_path))
    window.tree.setRootIndex(window.model.index(str(tmp_path)))
    window.watch_folder(str(tmp_path))
    window._main_tabs.setCurrentIndex(2)
    workspace = window.paint_workspace
    window.show()
    assert pump_until(lambda: window.model.rowCount(window.tree.rootIndex()) == 1)
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, error, _tb: errors.append((kind, error)))
    refresh = MagicMock(wraps=window.tree.refresh)
    monkeypatch.setattr(window.tree, "refresh", refresh)
    for _ in range(10):
        window._on_application_state_changed(Qt.ApplicationState.ApplicationInactive)
        window._main_tabs.setCurrentIndex(0)
        qapp.sendEvent(window._workspace_tab_bar, QEvent(QEvent.Type.StyleChange))
        window._on_application_state_changed(Qt.ApplicationState.ApplicationActive)
        window._main_tabs.setCurrentIndex(2)
        qapp.sendEvent(workspace._canvas_tab_bar, QEvent(QEvent.Type.StyleChange))
        qapp.sendEvent(window, QShowEvent())
        qapp.processEvents()
    assert refresh.call_count >= 10
    assert not errors
    assert Path(window.model.rootPath()) == tmp_path
    assert window._workspace_tab_bar is window._main_tabs.tabBar()
    assert workspace._canvas_tab_bar is workspace._tabs.tabBar()
    assert not qapp._imervue_tooltip_filter._handling


def test_returning_to_paint_keeps_edited_layers_dirty_state_and_undo(window, tmp_path):
    import numpy as np
    from PIL import Image

    image = tmp_path / "next.png"
    Image.new("RGBA", (6, 6), "blue").save(image)
    tabs = window._main_tabs  # noqa: SLF001
    tabs.setCurrentIndex(2)
    workspace = window.paint_workspace
    workspace.load_image(np.zeros((8, 8, 4), dtype=np.uint8))
    canvas = workspace.canvas()
    document = canvas.document()
    stack = workspace._undo_stack  # noqa: SLF001
    document.add_layer(name="extra")
    document.layer_at(0).image[2, 3] = (20, 30, 40, 255)
    workspace._on_dispatcher_commit()  # noqa: SLF001
    tabs.setCurrentIndex(0)
    window.viewer.model.images = [str(image)]
    window.viewer.current_index = 0
    tabs.setCurrentIndex(2)
    assert workspace.canvas() is canvas
    assert canvas.document() is document
    assert workspace._undo_stack is stack  # noqa: SLF001
    assert document.layer_count == 2
    assert workspace._tab_dirty[canvas] is True  # noqa: SLF001
    assert workspace._tabs.tabText(0).endswith(" *")  # noqa: SLF001
    np.testing.assert_array_equal(document.layer_at(0).image[2, 3], (20, 30, 40, 255))
    assert stack.undo() is True
    np.testing.assert_array_equal(document.layer_at(0).image[2, 3], (0, 0, 0, 0))


def test_opening_viewer_image_in_paint_keeps_the_existing_dirty_tab(window, tmp_path):
    import numpy as np
    from PIL import Image

    image = tmp_path / "source.png"
    Image.new("RGBA", (10, 6), (20, 40, 60, 255)).save(image)
    workspace = window.paint_workspace
    original = workspace.canvas()
    document = original.document()
    workspace._on_dispatcher_commit()  # noqa: SLF001
    stack = workspace._undo_stack  # noqa: SLF001
    window.viewer.model.images = [str(image)]
    window.viewer.current_index = 0
    window._bind_paint_workspace_to_current_image()  # noqa: SLF001
    assert window._main_tabs.currentIndex() == 2  # noqa: SLF001
    assert workspace.tab_count() == 2
    assert workspace.canvas() is not original
    assert workspace.canvas().document().layer_at(0).image.shape == (6, 10, 4)
    np.testing.assert_array_equal(
        workspace.canvas().document().layer_at(0).image[0, 0], (20, 40, 60, 255),
    )
    workspace._tabs.setCurrentIndex(0)  # noqa: SLF001
    assert workspace.canvas() is original
    assert original.document() is document
    assert workspace._undo_stack is stack  # noqa: SLF001
    assert workspace._tab_dirty[original] is True  # noqa: SLF001


def test_first_paint_visit_does_not_decode_the_viewer_image(window, monkeypatch):
    from Imervue.gpu_image_view.images import image_loader

    def unexpected_decode(_path):
        raise AssertionError("Visiting Paint must not decode a browse image")

    monkeypatch.setattr(image_loader, "decode_image_file", unexpected_decode)
    window.viewer.model.images = ["unreadable.png"]
    window.viewer.current_index = 0
    window._main_tabs.setCurrentIndex(2)  # noqa: SLF001
    assert window.paint_workspace.tab_count() == 1
    assert window.paint_workspace.canvas().document().layer_count == 1


def test_file_tree_shows_every_format_the_viewer_opens(window):
    """The tree used to hide HEIC, AVIF, JPEG XL and video files."""
    from Imervue.image.formats import VIEWER_EXTENSIONS
    filters = set(window.model.sourceModel().nameFilters())
    assert filters == {f"*{ext}" for ext in VIEWER_EXTENSIONS}



def test_the_modify_panel_undoes_through_the_viewers_stack(window):
    """Slider edits are pushed to the viewer's undo manager; the panel's buttons must step it."""
    assert window.modify_panel.undo_stack() is window.viewer.undo_manager


def test_the_paint_tab_is_built_on_first_use(window):
    """Building Paint cost every launch about 0.4 s, for a tab many sessions never open."""
    tabs = window._main_tabs  # noqa: SLF001
    page = window._paint_page  # noqa: SLF001
    assert window._paint is None  # noqa: SLF001
    assert tabs.widget(tabs.indexOf(page)) is page
    tabs.setCurrentIndex(tabs.indexOf(page))
    workspace = window._paint  # noqa: SLF001
    assert type(workspace).__name__ == "PaintWorkspace"
    assert workspace.parent() is page
    assert not workspace.isWindow()
    assert workspace.window() is window
    assert window.paint_workspace is workspace   # built once, then reused


def test_asking_for_the_workspace_builds_it(window):
    assert type(window.paint_workspace).__name__ == "PaintWorkspace"
    assert window._paint_page.layout().indexOf(window.paint_workspace) == 0  # noqa: SLF001


@pytest.mark.parametrize("percent", [100, 150])
@pytest.mark.parametrize("theme", ["modern_dark", "modern_light"])
@pytest.mark.parametrize("locale", ["English", "Traditional_Chinese"])
def test_modern_workspaces_fit_a_small_window_at_supported_scales(
    qapp, monkeypatch, percent, theme, locale,
):
    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.system.themes import apply_theme
    from Imervue.system.ui_scale import apply_ui_scale
    from Imervue.multi_language.language_wrapper import language_wrapper
    original_language = language_wrapper.language
    monkeypatch.setattr(ImervueMainWindow, "_maybe_show_whats_new", lambda self: None)
    apply_theme(qapp, theme)
    apply_ui_scale(qapp, percent)
    win = _build_window(language=locale, ui_scale_percent=percent, desktop_pet={},
                        paint_workspace_dock_state="",
                        window_maximized=False, window_geometry="", window_state="")
    try:
        win.resize(1280, 800)
        win.showNormal()
        win.open_puppet_tab()
        win.open_desktop_pet_tab()
        assert win._main_tabs.count() == 6
        for index in range(6):
            win._main_tabs.setCurrentIndex(index)
            qapp.processEvents()
            assert win.width() <= 1280 and win.height() <= 800
        assert not win.paint_workspace.isWindow()
        assert win.paint_workspace.window() is win
        puppet = _tab_content(win._puppet_page, win.puppet_workspace, "PuppetWorkspace")
        pet = _tab_content(win._pet_page, win.pet_workspace, "PetWorkspace")
        assert puppet.window() is win and pet.window() is win
        if _HAS_RIGORA:
            assert win.pet_workspace.pet_window() is None
    finally:
        _close(win)
        language_wrapper.reset_language(original_language)


def test_a_crashed_paint_session_still_gets_its_recovery_offer_at_launch(qapp, monkeypatch):
    """The autosave toast is raised while Paint is built, so pending autosaves build it at once."""
    from Imervue.gui import main_window_layout
    from Imervue.Imervue_main_window import ImervueMainWindow
    monkeypatch.setattr(main_window_layout, "_paint_autosaves_pending", lambda: True)
    win = ImervueMainWindow()
    try:
        assert type(win._paint).__name__ == "PaintWorkspace"  # noqa: SLF001
    finally:
        _close(win)


def test_pending_autosaves_are_read_from_the_paint_autosave_folder(monkeypatch):
    from Imervue.gui import main_window_layout
    from Imervue.paint import auto_save
    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", lambda: ["snap"])
    assert main_window_layout._paint_autosaves_pending() is True  # noqa: SLF001
    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", lambda: [])
    assert main_window_layout._paint_autosaves_pending() is False  # noqa: SLF001

    def unreadable():
        raise OSError("denied")

    monkeypatch.setattr(auto_save, "pending_recovery_snapshots", unreadable)
    assert main_window_layout._paint_autosaves_pending() is False  # noqa: SLF001


def test_a_saved_workspace_records_the_tree_and_viewer_split(window):
    """A workspace keeps the folder | viewer widths, and both tabs' dock layouts."""
    from Imervue.gui.workspace_dialog import capture_current_workspace
    saved = capture_current_workspace(window, "narrow tree")
    assert saved.splitter_sizes == window.browse_split_widths()
    assert len(saved.splitter_sizes) == 2
    assert saved.browse_state_b64 and saved.modify_state_b64


def test_a_workspace_restores_the_dock_layout(window):
    from Imervue.gui.workspace_dialog import apply_workspace, capture_current_workspace
    window._tree_dock.hide()  # noqa: SLF001
    saved = capture_current_workspace(window, "no tree")
    window.reset_panel_layout()
    assert not window._tree_dock.isHidden()  # noqa: SLF001
    apply_workspace(window, saved)
    assert window._tree_dock.isHidden()  # noqa: SLF001


# ---------------------------------------------------------------------------
# Docks of the Imervue and Modify tabs
# ---------------------------------------------------------------------------

def test_the_two_tabs_are_dock_hosts_with_their_panels(window):
    from PySide6.QtCore import Qt
    tabs = window._main_tabs  # noqa: SLF001
    browse, modify = window._browse_window, window._modify_window  # noqa: SLF001
    assert tabs.widget(0) is browse and tabs.widget(1) is modify
    left, right = Qt.DockWidgetArea.LeftDockWidgetArea, Qt.DockWidgetArea.RightDockWidgetArea
    assert window._tree_dock.widget() is window._tree_panel  # noqa: SLF001
    assert window._info_dock.widget() is window.exif_sidebar  # noqa: SLF001
    assert window._image_issue_dock.widget() is window.image_issue_panel  # noqa: SLF001
    assert browse.dockWidgetArea(window._tree_dock) == left  # noqa: SLF001
    assert browse.dockWidgetArea(window._info_dock) == right  # noqa: SLF001
    assert modify.dockWidgetArea(window._modify_tools_dock) == left  # noqa: SLF001
    assert modify.dockWidgetArea(window._modify_properties_dock) == right  # noqa: SLF001
    assert modify.centralWidget() is window._modify_canvas_host  # noqa: SLF001
    assert window._image_issue_dock.isHidden()  # noqa: SLF001
    # The outer window has no dock of its own left: every panel belongs to a tab.
    from PySide6.QtWidgets import QDockWidget
    assert all(d.parent() is not window for d in window.findChildren(QDockWidget)
               if d in (window._tree_dock, window._info_dock,  # noqa: SLF001
                        window._image_issue_dock))  # noqa: SLF001


def test_the_viewer_column_is_the_centre_of_the_imervue_tab(window):
    centre = window._browse_window.centralWidget()  # noqa: SLF001
    assert centre.isAncestorOf(window.viewer)
    assert centre.isAncestorOf(window.breadcrumb)
    assert not centre.isAncestorOf(window.exif_sidebar)


def test_the_view_menu_has_the_panels_entries(window):
    from PySide6.QtWidgets import QMenu
    panels = window.findChild(QMenu, "view.panels")
    texts = [a.text() for a in panels.actions() if not a.isSeparator()]
    assert texts[:5] == [d.windowTitle() for _tab, docks in window.panel_docks() for d in docks]
    assert len(texts) == 6


def test_theater_mode_hides_and_restores_the_docks(window):
    window.show()
    try:
        window._info_dock.hide()  # noqa: SLF001
        window.toggle_theater_mode()
        assert window._tree_dock.isHidden() and window._info_dock.isHidden()  # noqa: SLF001
        window.toggle_theater_mode()
        assert not window._tree_dock.isHidden()  # noqa: SLF001
        assert window._info_dock.isHidden()      # was hidden before  # noqa: SLF001
    finally:
        window.hide()


def test_opening_modify_puts_the_canvas_in_the_centre(window, tmp_path):
    from PIL import Image
    image = tmp_path / "pic.png"
    Image.new("RGB", (16, 12), "red").save(image)
    host = window._modify_canvas_host  # noqa: SLF001
    assert host.shows_hint()
    window.viewer.model.images = [str(image)]
    window.viewer.current_index = 0
    window._main_tabs.setCurrentIndex(1)  # noqa: SLF001
    assert host.currentWidget() is window.modify_panel.canvas()
    window.modify_panel.bind_to_path(None)
    assert host.shows_hint()


def test_the_dock_layout_is_saved_on_close_and_restored_at_launch(window, qapp):
    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.gui.main_window_docks import BROWSE_DOCK_STATE_KEY
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    window._tree_dock.hide()  # noqa: SLF001
    window._save_dock_layouts()  # noqa: SLF001
    assert user_setting_dict[BROWSE_DOCK_STATE_KEY]
    second = ImervueMainWindow()
    try:
        assert second._tree_dock.isHidden()  # noqa: SLF001
    finally:
        _close(second)


# ---------------------------------------------------------------------------
# Optional tabs: Puppet and Desktop Pet
# ---------------------------------------------------------------------------

def _tab_titles(win):
    tabs = win._main_tabs  # noqa: SLF001
    return [tabs.tabText(i) for i in range(tabs.count())]


def _tab_content(page, workspace, kind):
    panels = page.findChildren(QWidget, "rigoraMissingPanel")
    if _HAS_RIGORA:
        assert not panels
        assert type(workspace).__name__ == kind and workspace.parent() is page
        return workspace
    assert workspace is None
    panel, = panels
    notice, = panel.findChildren(QLabel, "rigoraMissingNotice")
    button, = panel.findChildren(QPushButton, "rigoraInstallButton")
    assert "Rigora" in notice.text() and button.isEnabled()
    return panel


def test_the_default_tabs_end_with_video_edit(window):
    assert _tab_titles(window) == ["Imervue", "Modify", "Paint", "Video Edit"]
    assert window._puppet_page is None and window._pet_page is None  # noqa: SLF001
    assert window.puppet_workspace is None and window.pet_workspace is None


def test_the_video_edit_tab_is_built_on_first_use(window):
    tabs = window._main_tabs  # noqa: SLF001
    assert window._video_edit is None  # noqa: SLF001
    tabs.setCurrentIndex(3)
    workspace = window.video_edit_workspace
    assert type(workspace).__name__ == "VideoEditWorkspace"
    assert workspace.parent() is window._video_page  # noqa: SLF001
    assert workspace.source is None           # the viewer shows no video
    tabs.setCurrentIndex(0)
    tabs.setCurrentIndex(3)
    assert window.video_edit_workspace is workspace      # built once


def test_the_video_edit_tab_picks_up_the_viewer_video(window, monkeypatch, tmp_path):
    clip = str(tmp_path / "clip.mp4")
    loaded = []
    monkeypatch.setattr(window, "_viewer_current_path", lambda: clip)
    workspace = window.video_edit_workspace
    monkeypatch.setattr(workspace, "load", loaded.append)
    window._main_tabs.setCurrentIndex(3)  # noqa: SLF001
    assert loaded == [clip]


@pytest.mark.parametrize(("opener", "page_name", "attribute", "kind", "title"), [
    ("open_puppet_tab", "_puppet_page", "puppet_workspace", "PuppetWorkspace", "Puppet"),
    ("open_desktop_pet_tab", "_pet_page", "pet_workspace", "PetWorkspace", "Desktop Pet"),
])
def test_a_workspace_opens_from_the_menu_closes_and_comes_back(
        window, opener, page_name, attribute, kind, title):
    from PySide6.QtWidgets import QTabBar, QToolButton
    tabs = window._main_tabs  # noqa: SLF001
    getattr(window, opener)()
    page = getattr(window, page_name)
    workspace = getattr(window, attribute)
    content = _tab_content(page, workspace, kind)
    assert tabs.currentWidget() is page and _tab_titles(window)[-1] == title
    close = tabs.tabBar().tabButton(tabs.indexOf(page), QTabBar.ButtonPosition.RightSide)
    assert isinstance(close, QToolButton)
    close.click()
    assert tabs.indexOf(page) == -1 and len(_tab_titles(window)) == 4
    assert getattr(window, attribute) is workspace        # kept, not destroyed
    getattr(window, opener)()
    getattr(window, opener)()                             # a second call adds nothing
    assert tabs.currentWidget() is page and tabs.count() == 5
    assert _tab_content(page, getattr(window, attribute), kind) is content


def test_plugins_connect_pet_hooks_only_when_the_workspace_exists(window):
    assert window.plugin_manager._pet_hook_connected is False  # noqa: SLF001
    window.open_desktop_pet_tab()
    assert window.plugin_manager._pet_hook_connected is _HAS_RIGORA


def _build_window(**settings):
    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    user_setting_dict.update(settings)
    return ImervueMainWindow()


def _release(win):
    if win in win._live_windows:
        win._release_for_close()
        win._live_windows.discard(win)


def _close(win):
    _release(win)
    win.deleteLater()


def test_starting_with_a_pet_requires_its_workspace(qapp, monkeypatch):
    from Imervue.gui import optional_tabs
    if _HAS_RIGORA:
        monkeypatch.setattr(optional_tabs, "pet_shows_on_launch", lambda: True)
        win = _build_window()
    else:
        win = _build_window(desktop_pet={"show_on_launch": True})
    try:
        assert win.puppet_workspace is None
        if _HAS_RIGORA:
            assert type(win.pet_workspace).__name__ == "PetWorkspace"
            assert win._main_tabs.indexOf(win._pet_page) == -1
        else:
            assert win._pet_page is None and win.pet_workspace is None
        win.open_desktop_pet_tab()
        assert win._main_tabs.currentWidget() is win._pet_page
        _tab_content(win._pet_page, win.pet_workspace, "PetWorkspace")
    finally:
        _close(win)


def test_the_folder_tree_holds_no_change_notification_handles(window):
    """A watched folder's parents cannot be renamed on Windows, so the tree's model does not watch."""
    from PySide6.QtWidgets import QFileSystemModel
    source = window.model.sourceModel()
    assert source.testOption(QFileSystemModel.Option.DontWatchForChanges)


def test_deep_zoom_folds_the_side_panels_and_filter_row(window, qapp, sample_png, pump_until):
    """Opening an image folds Folders, Image Info and the filters; leaving restores them."""
    window.show()
    qapp.processEvents()
    try:
        panels = (window._tree_dock, window._info_dock, window._filter_bar)  # noqa: SLF001
        chrome = window._deep_zoom_chrome  # noqa: SLF001
        before = [panel.isHidden() for panel in panels]
        window.viewer.load_deep_zoom_image(sample_png)
        pump_until(lambda: chrome.collapsed)
        assert all(panel.isHidden() for panel in panels)
        assert all(not button.isHidden() for button in chrome.buttons.values())
        window.viewer._clear_deep_zoom()  # noqa: SLF001 - what returning to the grid runs
        pump_until(lambda: not chrome.collapsed)
        assert [panel.isHidden() for panel in panels] == before
        assert all(button.isHidden() for button in chrome.buttons.values())
    finally:
        window.hide()


def test_closing_in_deep_zoom_saves_the_unfolded_panels(window, qapp, sample_png, pump_until):
    """Regression: a session closed in Deep Zoom reopened without the folder tree."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    window.show()
    qapp.processEvents()
    try:
        window.viewer.load_deep_zoom_image(sample_png)
        assert pump_until(lambda: window._deep_zoom_chrome.collapsed)
        _release(window)
        window._save_dock_layouts()  # noqa: SLF001
        window._tree_dock.hide()  # noqa: SLF001
        window._info_dock.hide()  # noqa: SLF001
        window.apply_dock_layout_states(user_setting_dict)
        assert not window._tree_dock.isHidden()  # noqa: SLF001
        assert not window._info_dock.isHidden()  # noqa: SLF001
    finally:
        window.hide()


def test_the_menu_bar_reads_file_edit_view_image_library_tools_plugins_help(window):
    from PySide6.QtWidgets import QMenu

    from Imervue.menu.menu_mnemonics import strip_mnemonic
    from Imervue.menu.plugin_menu import PLUGIN_MENU_OBJECT_NAME, build_plugin_menu
    from Imervue.multi_language.language_wrapper import language_wrapper
    lang = language_wrapper.language_word_dict
    if window.findChild(QMenu, PLUGIN_MENU_OBJECT_NAME) is None:
        build_plugin_menu(window)      # built after the plugins load; it goes before Help
    titles = [strip_mnemonic(a.text()) for a in window.menuBar().actions() if a.menu()]
    keys = ["main_window_current_file", "menu_edit_title", "menu_view_title", "menu_image_title",
            "menu_library_title", "menu_tools_title", "plugin_menu_title", "menu_help_title"]
    assert titles == [lang[key] for key in keys]
    # Language closes View; Modify opens Image; Collections, Sort and Filter open Library.
    assert window.language_menu.menuAction() is window._view_menu.actions()[-1]
    image = window.findChild(QMenu, "menu.image")
    assert image.actions()[0] is window._modify_menu_action  # noqa: SLF001
    library = window.findChild(QMenu, "menu.library")
    heads = [a.menu().title() for a in library.actions()[:3]]
    assert heads == [lang["collections_menu"], lang["sort_menu_title"], lang["filter_menu_title"]]


# ---------------------------------------------------------------------------
# The location row
# ---------------------------------------------------------------------------

def test_the_location_row_holds_path_name_and_controls(window):
    row = window._filename_row  # noqa: SLF001
    for widget in (window.breadcrumb, window.filename_label, window._browse_controls):  # noqa: SLF001
        assert widget.parentWidget() is row
    assert window.filename_label.text() == ""      # no photo is open


def test_thumbnail_size_stays_in_step_everywhere(window):
    slider = window._browse_controls.size_slider  # noqa: SLF001
    slider.setValue(2)
    assert window.viewer.thumbnail_size == 512
    window.change_tile_size(128)                   # the View menu and Ctrl+wheel
    assert slider.value() == 0
    window.change_tile_size("None")
    assert window.viewer.thumbnail_size is None and slider.value() == 4


def test_grid_and_list_stay_in_step_with_the_menu(window):
    controls = window._browse_controls  # noqa: SLF001
    controls.mode_buttons["list"].click()
    assert window.is_list_mode() and window._mode_action_list.isChecked()  # noqa: SLF001
    window.toggle_browse_mode()
    assert controls.mode_buttons["grid"].isChecked()


def test_deep_zoom_swaps_the_controls_for_the_photo_name(window):
    controls, label = window._browse_controls, window.filename_label  # noqa: SLF001
    window._show_photo_caption("a.png")  # noqa: SLF001
    window._on_deep_zoom_folded(True)  # noqa: SLF001
    assert controls.isHidden() and label.text() == "a.png"
    window._status_original_caption = "a.png"      # a rating message is showing  # noqa: SLF001
    window._on_deep_zoom_folded(False)  # noqa: SLF001
    assert not controls.isHidden() and label.text() == ""
    assert window._status_original_caption == ""  # noqa: SLF001


def test_the_photo_name_returns_after_the_side_by_side_view(window, monkeypatch):
    monkeypatch.setattr(window.viewer, "_current_path", lambda: "D:/photos/b.png")
    window._on_deep_zoom_folded(True)  # noqa: SLF001
    assert window.filename_label.text() == "b.png"


def test_the_command_palette_is_offered_beside_the_tabs(window):
    from PySide6.QtCore import Qt
    button = window._main_tabs.cornerWidget(Qt.Corner.TopRightCorner)  # noqa: SLF001
    assert button.objectName() == "commandSearch" and button.text()


def test_the_folder_list_is_as_wide_as_its_panel(window, qapp, tmp_path):
    """A fixed 400 px column kept a scroll bar under every folder list."""
    (tmp_path / ("a long folder name " * 6).strip()).mkdir()
    window.tree.set_root_path(str(tmp_path))
    window.show()
    for width in (180, 420):
        window.tree.setFixedWidth(width)
        qapp.processEvents()
        assert window.tree.columnWidth(0) == window.tree.viewport().width()
        assert window.tree.horizontalScrollBar().maximum() == 0
