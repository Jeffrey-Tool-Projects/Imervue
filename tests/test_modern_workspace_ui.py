"""Modern navigation, scalable tool icons and constrained, scrollable workspace controls."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import (
    QDockWidget, QLabel, QMainWindow, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from Imervue.gui.browser_empty_state import BrowserEmptyState
from Imervue.gui.panel_scroll import PanelScrollArea, scroll_dock_content
from Imervue.paint import tool_state as ts
from Imervue.paint.tool_bar import PaintToolBar
from Imervue.paint.tool_icons import TOOL_GLYPHS, tool_icon
from Imervue.system.modern_theme import MODERN_DARK, MODERN_LIGHT, build_palette


@pytest.mark.parametrize("tool", sorted(ts.TOOLS))
def test_every_tool_has_a_visible_scalable_icon(qapp, tool):
    assert set(TOOL_GLYPHS) == set(ts.TOOLS)
    for size in (24, 48):
        image = tool_icon(tool).pixmap(size, size).toImage()
        assert not image.isNull()
        assert any(image.pixelColor(x, y).alpha() for x in range(size) for y in range(size))


def test_existing_icons_follow_dark_and_light_palette_changes(qapp):
    icon = tool_icon("brush")
    qapp.setPalette(build_palette(MODERN_DARK))
    dark = icon.pixmap(24, 24).toImage()
    qapp.setPalette(build_palette(MODERN_LIGHT))
    light = icon.pixmap(24, 24).toImage()
    assert dark != light


def test_no_button_uses_an_icon_of_qts_own():
    """Those are black, whatever the theme: invisible on the dark ones."""
    from pathlib import Path

    import Imervue
    root = Path(Imervue.__file__).parent
    users = [str(path.relative_to(root)) for path in root.rglob("*.py")
             if ".standardIcon(" in path.read_text(encoding="utf-8")]
    assert users == [], "use Imervue.gui.tool_icons.tool_icon instead"


def test_a_quiet_icon_keeps_the_text_colour_when_checked(qapp):
    from PySide6.QtGui import QIcon
    from Imervue.gui.tool_icons import tool_icon as icon_for
    qapp.setPalette(build_palette(MODERN_DARK))

    def ink(icon, state):
        return icon.pixmap(QSize(24, 24), QIcon.Mode.Normal, state).toImage()

    off, on = QIcon.State.Off, QIcon.State.On
    quiet, loud = icon_for("grid", quiet=True), icon_for("grid")
    assert ink(quiet, on) == ink(quiet, off) == ink(loud, off)
    assert ink(loud, on) != ink(loud, off)


@pytest.mark.parametrize("area", [Qt.ToolBarArea.LeftToolBarArea, Qt.ToolBarArea.TopToolBarArea])
@pytest.mark.parametrize("percent", [80, 100, 150])
def test_tool_palette_reflows_and_scrolls_to_every_action(qapp, monkeypatch, area, percent):
    from Imervue.system.ui_scale import apply_ui_scale, scaled_px
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", percent)
    apply_ui_scale(qapp, percent)
    host = QMainWindow()
    host.setCentralWidget(QLabel("canvas"))
    bar = PaintToolBar(ts.ToolState(), host)
    host.addToolBar(area, bar)
    host.resize(400, 300)
    host.show()
    try:
        qapp.processEvents()
        buttons = {b.defaultAction(): b for b in bar.findChildren(QToolButton)
                   if b.property("paintTool")}
        assert set(buttons) == {bar.action_for(tool) for tool in ts.TOOLS}
        brush, eraser = (buttons[bar.action_for(tool)] for tool in ("brush", "eraser"))
        if area == Qt.ToolBarArea.LeftToolBarArea:
            assert brush.y() == eraser.y() and brush.x() < eraser.x()
        else:
            assert brush.x() == eraser.x() and brush.y() < eraser.y()
        for tool in ts.TOOLS:
            button = buttons[bar.action_for(tool)]
            assert button.accessibleName() and button.toolTip()
            assert min(button.iconSize().toTuple()) >= scaled_px(28)
            assert min(button.size().toTuple()) >= scaled_px(42)
            bar._palette.ensureWidgetVisible(button)
            qapp.processEvents()
            centre = button.mapTo(bar._palette.viewport(), button.rect().center())
            assert bar._palette.viewport().rect().contains(centre)
            assert bar._palette.viewport().rect().contains(
                button.mapTo(bar._palette.viewport(), button.rect().topLeft()))
            assert bar._palette.viewport().rect().contains(
                button.mapTo(bar._palette.viewport(), button.rect().bottomRight()))
            button.click()
            assert bar._state.tool == tool
            assert bar.action_for(tool).isChecked()
        assert host.height() == 300
    finally:
        host.deleteLater()


def test_tall_dock_content_scrolls_without_enlarging_the_window(qapp):
    host = QMainWindow()
    host.setCentralWidget(QLabel("canvas"))
    dock = QDockWidget("Panel", host)
    body = QWidget()
    body.setMinimumHeight(1600)
    layout = QVBoxLayout(body)
    layout.addStretch()
    button = QPushButton("Last control")
    layout.addWidget(button)
    dock.setWidget(body)
    scroll_dock_content(dock)
    host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    host.resize(600, 400)
    host.show()
    try:
        qapp.processEvents()
        scroll = dock.widget()
        assert isinstance(scroll, PanelScrollArea)
        assert scroll.widget() is body and host.height() == 400
        assert scroll.verticalScrollBar().maximum() > 0
        scroll.ensureWidgetVisible(button)
        qapp.processEvents()
        assert scroll.viewport().rect().contains(button.mapTo(scroll.viewport(), button.rect().center()))
        seen = []
        button.clicked.connect(lambda: seen.append(True))
        button.click()
        assert seen == [True]
        scroll_dock_content(dock)
        assert dock.widget() is scroll  # No nested scroll containers on repeated setup.
    finally:
        host.deleteLater()


def test_browse_empty_states_and_recovery_actions(qapp):
    viewer = QWidget()
    viewer.model = SimpleNamespace(images=[])
    viewer._folder_scan_active = False
    state = {"filtered": False, "folder": False}
    calls = []
    card = BrowserEmptyState(viewer, open_folder=lambda: calls.append("open"),
                             clear_filters=lambda: calls.append("clear"),
                             filter_active=lambda: state["filtered"],
                             folder_open=lambda: state["folder"])
    viewer.resize(640, 400)
    viewer.show()
    try:
        qapp.processEvents()
        assert card.isVisible() and card._clear.isHidden()
        assert card._open.property("primary") is True
        start_title = card._title.text()
        card._open.click()
        assert calls == ["open"]
        state["folder"] = True
        card.refresh()
        assert card._title.text() != start_title
        state["filtered"] = True
        card.refresh()
        assert not card._clear.isHidden()
        assert card._clear.property("primary") is True
        assert card._open.property("primary") is False
        card._clear.click()
        assert calls == ["open", "clear"]
        viewer.model.images = ["image.png"]
        viewer.update()
        qapp.processEvents()
        assert card.isHidden()
        viewer.model.images = []
        viewer._folder_scan_active = True
        card.refresh()
        assert card.isHidden()
        viewer._folder_scan_active = False
        viewer.resize(560, 350)
        qapp.processEvents()
        assert card.isVisible() and viewer.rect().contains(card.geometry())
    finally:
        viewer.deleteLater()


@pytest.mark.parametrize("percent", [100, 150])
def test_tab_text_is_one_step_above_the_body_text_at_any_width(qapp, monkeypatch, percent):
    from PySide6.QtWidgets import QTabWidget
    from Imervue.gui.tab_sizing import fit_tab_text
    from Imervue.user_settings.user_setting_dict import user_setting_dict

    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", percent)
    viewport = QWidget()
    viewport.resize(760, 360)
    host = QTabWidget(viewport)
    bar = host.tabBar()
    fit_tab_text(bar, host)
    host.setTabsClosable(True)
    for i in range(8):
        host.addTab(QWidget(), f"long-name-for-image-{i}.png")
    try:
        host.resize(760, 360)
        viewport.show()
        qapp.processEvents()
        body = QFontInfo(qapp.font()).pixelSize()
        assert bar.font().pixelSize() == body + 1
        assert bar.usesScrollButtons()
        host.resize(1840, 480)
        qapp.processEvents()
        assert host.width() == 1840
        assert bar.font().pixelSize() == body + 1
        assert bar.tabRect(0).height() >= bar.fontMetrics().height()
        larger = qapp.font()
        larger.setPixelSize(body + 6)               # the UI scale enlarges the application font
        qapp.setFont(larger)
        qapp.processEvents()
        assert bar.font().pixelSize() == body + 7
    finally:
        viewport.close()
        viewport.deleteLater()


@pytest.mark.parametrize(("scale", "width", "height"), [(100, 520, 470), (150, 302, 405),
                                                       (200, 370, 322)])
def test_welcome_keeps_primary_actions_visible_with_long_recent_names(
        qapp, monkeypatch, scale, width, height):
    from Imervue.paint.welcome_overlay import WelcomeHint
    from Imervue.system.modern_theme import build_stylesheet
    from Imervue.system.ui_scale import scaled_px
    from Imervue.user_settings.user_setting_dict import user_setting_dict

    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", scale)
    host = QWidget()
    host.resize(width, height)
    font = host.font()
    font.setPixelSize(scaled_px(14))
    host.setFont(font)
    host.setStyleSheet(build_stylesheet(MODERN_DARK))
    hint = WelcomeHint(host)
    paths = ["D:/pics/" + "very_long_image_name_" * 6 + str(i) + ".png" for i in range(3)]
    hint.set_recent_paths(paths)
    host.show()
    hint.show()
    try:
        qapp.processEvents()
        hint.position_centred(width, height)
        qapp.processEvents()
        assert host.rect().contains(hint.geometry())
        assert hint._title.font().pixelSize() > font.pixelSize()
        for button in (hint._open_btn, hint._new_btn):
            assert button.isVisible() and hint.rect().contains(button.geometry())
            assert button.height() >= button.sizeHint().height()
        if scale == 100:
            assert hint._recent_buttons[0].isVisible()
            assert hint._recent_buttons[0].text().endswith("0.png")
            assert hint._recent_buttons[0].toolTip() == paths[0]
    finally:
        host.close()
        host.deleteLater()


def test_options_remain_reachable_in_narrow_window(qapp):
    from Imervue.paint.tool_bar import PaintOptionsBar
    from Imervue.system.modern_theme import build_stylesheet

    host = QMainWindow()
    host.setStyleSheet(build_stylesheet(MODERN_LIGHT))
    state = ts.ToolState()
    bar = PaintOptionsBar(state, host)
    host.addToolBar(bar)
    host.resize(390, 300)
    host.show()
    try:
        qapp.processEvents()
        assert bar._stack.isVisible()
        scroll = bar._scroll
        assert scroll.horizontalScrollBar().maximum() > 0
        scroll.ensureWidgetVisible(bar._snap_to_panel)
        qapp.processEvents()
        assert not bar._snap_to_panel.visibleRegion().isEmpty()
        state.set_brush(opacity=0.34, hardness=0.55)
        labels = {label.text() for label in bar._stack.currentWidget().findChildren(QLabel)}
        assert {"34%", "55%"} <= labels
        state.set_tool("fill")
        qapp.processEvents()
        assert scroll.horizontalScrollBar().value() == 0
        assert bar._fill_tolerance.isVisible()
    finally:
        host.close()
        host.deleteLater()
