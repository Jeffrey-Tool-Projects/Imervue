"""The on-demand workspace tabs (``gui.main_window_feature_tabs``), without the GL main window.

The mixin's methods run on a stand-in window holding a real ``QTabWidget``,
so these run on headless CI where the window tests are skipped.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QTabBar, QTabWidget, QToolButton, QWidget

from Imervue.gui import main_window_feature_tabs as ft
from Imervue.gui import optional_tabs


class _Window(ft.MainWindowFeatureTabsMixin):
    """Just enough of ImervueMainWindow: the tab widget, the viewer and stub builders."""

    def __init__(self, *, images=(), index=-1, grid=False):
        self._main_tabs = QTabWidget()
        for title in ("Imervue", "Modify", "Paint"):
            self._main_tabs.addTab(QWidget(), title)
        self.viewer = SimpleNamespace(model=SimpleNamespace(images=list(images)),
                                      current_index=index, tile_grid_mode=grid)
        self.built: list[str] = []

    def _build_puppet_workspace(self):
        self.built.append("puppet")
        self.puppet_workspace = "puppet workspace"

    def _build_pet_workspace(self):
        self.built.append("pet")
        self.pet_workspace = "pet workspace"


@pytest.fixture
def window(qapp, monkeypatch):
    monkeypatch.setattr(optional_tabs, "pet_shows_on_launch", lambda: False)
    win = _Window()
    win._build_feature_tabs()
    yield win
    win._main_tabs.deleteLater()


def _titles(win):
    return [win._main_tabs.tabText(i) for i in range(win._main_tabs.count())]


def test_only_video_edit_is_added_at_startup(window):
    assert _titles(window) == ["Imervue", "Modify", "Paint", "Video Edit"]
    assert window._puppet_page is None and window._pet_page is None
    assert window.puppet_workspace is None and window.pet_workspace is None
    assert window._video_edit is None and window.built == []


def test_a_pet_shown_on_launch_is_built_without_a_tab(qapp, monkeypatch):
    monkeypatch.setattr(optional_tabs, "pet_shows_on_launch", lambda: True)
    win = _Window()
    try:
        win._build_feature_tabs()
        assert win.built == ["pet"]
        assert win._pet_page is not None and win._main_tabs.indexOf(win._pet_page) == -1
        win.open_desktop_pet_tab()
        assert win.built == ["pet"]                     # not built twice
        assert win._main_tabs.currentWidget() is win._pet_page
    finally:
        win._main_tabs.deleteLater()


@pytest.mark.parametrize(("opener", "page", "title", "kind"), [
    ("open_puppet_tab", "_puppet_page", "Puppet", "puppet"),
    ("open_desktop_pet_tab", "_pet_page", "Desktop Pet", "pet"),
])
def test_opening_adds_a_closable_tab_once(window, opener, page, title, kind):
    getattr(window, opener)()
    getattr(window, opener)()
    widget = getattr(window, page)
    tabs = window._main_tabs
    assert _titles(window).count(title) == 1
    assert tabs.currentWidget() is widget
    assert window.built == [kind]
    button = tabs.tabBar().tabButton(tabs.indexOf(widget), QTabBar.ButtonPosition.RightSide)
    assert isinstance(button, QToolButton)
    assert button.objectName() == ft.CLOSE_BUTTON_NAME and button.toolTip()
    button.click()
    assert tabs.indexOf(widget) == -1
    assert getattr(window, page) is widget             # the page and workspace stay
    getattr(window, opener)()
    assert tabs.currentWidget() is widget and window.built == [kind]


def test_the_core_tabs_have_no_close_button(window):
    bar = window._main_tabs.tabBar()
    assert all(bar.tabButton(i, QTabBar.ButtonPosition.RightSide) is None for i in range(4))


def test_closing_a_tab_that_is_not_open_does_nothing(window):
    window.close_feature_tab(None)
    window.close_feature_tab(QWidget())
    assert len(_titles(window)) == 4


def test_tab_switches_build_and_pause(window, monkeypatch):
    shown, paused = [], []
    monkeypatch.setattr(window, "_on_video_tab_shown", lambda: shown.append(1))
    monkeypatch.setattr(window, "_pause_video_edit", lambda: paused.append(1))
    window._build_optional_tab_on_open(3)
    assert shown == [1] and paused == []
    window._build_optional_tab_on_open(0)
    assert paused == [1]
    window._build_optional_tab_on_open(42)               # no such tab
    assert shown == [1] and paused == [1]


def test_a_puppet_page_whose_workspace_failed_builds_again_when_shown(window):
    window.open_puppet_tab()
    window.puppet_workspace = None                       # e.g. Rigora was missing
    window._build_optional_tab_on_open(window._main_tabs.indexOf(window._puppet_page))
    assert window.built == ["puppet", "puppet"]


@pytest.mark.parametrize(("images", "index", "grid", "expected"), [
    (["a.mp4", "b.jpg"], 0, False, "a.mp4"),
    (["a.mp4"], 0, True, None),          # the thumbnail wall
    (["a.mp4"], 3, False, None),         # index out of range
    ([], -1, False, None),
])
def test_viewer_current_path(qapp, images, index, grid, expected):
    win = _Window(images=images, index=index, grid=grid)
    try:
        assert win._viewer_current_path() == expected
    finally:
        win._main_tabs.deleteLater()


def test_the_video_tab_builds_its_workspace_and_picks_up_the_viewer_video(qapp, monkeypatch):
    monkeypatch.setattr(optional_tabs, "pet_shows_on_launch", lambda: False)
    from Imervue.video_edit import workspace as vw
    loaded = []
    monkeypatch.setattr(vw.VideoEditWorkspace, "load", lambda self, path: loaded.append(path))
    win = _Window(images=["photo.jpg", "clip.webm"], index=1)
    try:
        win._build_feature_tabs()
        win._on_video_tab_shown()
        workspace = win.video_edit_workspace
        assert isinstance(workspace, vw.VideoEditWorkspace)
        assert workspace.parent() is win._video_page
        assert loaded == ["clip.webm"]
        win.viewer.current_index = 0
        win._pause_video_edit()
        win._on_video_tab_shown()                         # a still: nothing more is loaded
        assert loaded == ["clip.webm"]
        assert win.video_edit_workspace is workspace
        workspace.shutdown()
    finally:
        win._main_tabs.deleteLater()


def test_pausing_before_the_workspace_exists_is_harmless(window):
    window._pause_video_edit()
    assert window._video_edit is None


def test_edit_video_shows_the_tab_and_retries_only_a_failed_or_stale_source(
        window, monkeypatch, tmp_path):
    """Right-click "Edit Video" and drops on Video Edit go through edit_video."""
    from Imervue.video_edit.file_state import file_state
    from Imervue.video_edit.workers import ProbeResult, ProbeWorker
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"original")
    clip = str(source)
    window.viewer.model.images = [clip]
    window.viewer.current_index = 0
    probe = ProbeResult(3000, 160, 120, 25, True, True, source_state=file_state(clip))
    workspace = window.video_edit_workspace
    loaded = []
    monkeypatch.setattr(workspace._player, "open", lambda *_a, **_kw: None)
    monkeypatch.setattr(ProbeWorker, "start", lambda worker: loaded.append(worker))
    try:
        assert not window.video_tab_is_current()
        window.edit_video(clip)
        window.edit_video(clip)
        assert window.video_tab_is_current() and workspace.source == clip
        assert len(loaded) == 1
        loaded[0].done.emit(clip, None, "read failed")
        window.edit_video(clip)
        assert len(loaded) == 2
        loaded[1].done.emit(clip, probe, "")
        window.edit_video(clip)
        assert len(loaded) == 2
        source.write_bytes(b"changed")
        window._on_video_tab_shown()
        assert len(loaded) == 2
        window.edit_video(clip)
        assert len(loaded) == 3
    finally:
        workspace.shutdown()


def test_the_context_menu_offers_edit_video_only_for_a_video(qapp, monkeypatch):
    from types import SimpleNamespace

    from PySide6.QtWidgets import QMenu

    from Imervue.menu import right_click_current as rc
    opened: list = []
    window = SimpleNamespace(edit_video=opened.append, _viewer_current_path=lambda: "clip.mp4")
    gui = SimpleNamespace(main_window=window)
    monkeypatch.setattr(rc, "_current_image_path", lambda _gui: None)
    menu = QMenu()
    try:
        rc._edit_video_action(gui, menu)
        (action,) = menu.actions()
        assert action.text() == "Edit Video"
        action.trigger()
        assert opened == ["clip.mp4"]
        window._viewer_current_path = lambda: "photo.png"
        assert rc.video_to_edit(gui) is None
    finally:
        menu.deleteLater()
