"""The toast stack: several messages at once, actions, dismissal, placement."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QLabel, QMainWindow, QWidget

from Imervue.gui import toast as toast_mod
from Imervue.gui.toast import (
    ACTION_EXTRA_MS,
    DURATIONS_MS,
    MAX_VISIBLE,
    ToastManager,
    ToastWidget,
    display_time,
    stack_positions,
)


@pytest.fixture
def host(qapp):
    widget = QWidget()
    widget.resize(800, 600)
    yield widget
    widget.deleteLater()


def _finish_fades(manager: ToastManager) -> None:
    for card in list(manager.cards):
        if card.closing:
            card._finish()  # noqa: SLF001 - skip the 250 ms fade


def test_display_time_by_level_and_action():
    assert display_time("error", has_action=False) == DURATIONS_MS["error"]
    assert display_time("info", has_action=True) == DURATIONS_MS["info"] + ACTION_EXTRA_MS
    assert display_time("info", has_action=True, duration_ms=900) == 900
    assert display_time("unknown", has_action=False) == DURATIONS_MS["info"]


def test_stack_positions_put_the_newest_at_the_bottom_centred():
    positions = stack_positions(QRect(0, 0, 400, 300), [30, 40], 200)
    assert [x for x, _ in positions] == [100, 100]
    (_, older_y), (_, newest_y) = positions
    assert newest_y == 300 - 16 - 40
    assert older_y == newest_y - 6 - 30


def test_a_new_message_does_not_replace_the_last_one(host):
    """One label used to be overwritten by every message, so most were never seen."""
    manager = ToastManager(host)
    manager.info("first")
    manager.success("second")
    assert [card.label.text() for card in manager.visible_cards()] == ["first", "second"]


def test_only_max_visible_cards_stay(host):
    manager = ToastManager(host)
    for i in range(MAX_VISIBLE + 2):
        manager.info(f"m{i}")
    _finish_fades(manager)
    assert len(manager.visible_cards()) == MAX_VISIBLE
    assert manager.visible_cards()[-1].label.text() == f"m{MAX_VISIBLE + 1}"


def test_the_action_button_runs_and_dismisses(host):
    manager = ToastManager(host)
    ran: list[bool] = []
    card = manager.success("Deleted 2", action=("Undo", lambda: ran.append(True)))
    assert card.action_button is not None and card.action_button.text() == "Undo"
    card.action_button.click()
    assert ran == [True]
    assert card.closing


def test_a_click_on_the_card_dismisses_it(host):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    manager = ToastManager(host)
    card = manager.info("hello")
    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    assert card.closing
    card._finish()  # noqa: SLF001
    assert manager.visible_cards() == []


def test_hover_holds_the_timer(host):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    manager = ToastManager(host)
    card = manager.info("read me")
    assert card.timer.isActive()
    card.enterEvent(QEnterEvent(QPointF(1, 1), QPointF(1, 1), QPointF(1, 1)))
    assert not card.timer.isActive()
    card.leaveEvent(QEvent(QEvent.Type.Leave))
    assert card.timer.isActive()


def test_cards_sit_over_a_main_windows_central_widget(qapp):
    """The toast lived on the GL viewer, hidden whenever another view or tab was in front."""
    window = QMainWindow()
    central = QLabel("central")
    window.setCentralWidget(central)
    window.resize(900, 700)
    window.show()
    try:
        manager = ToastManager(window)
        card = manager.warning("on top of every tab")
        area = central.geometry()
        assert area.contains(card.geometry().center())
        assert card.parentWidget() is window
    finally:
        window.close()
        window.deleteLater()


def test_the_message_is_announced(host, monkeypatch):
    announced: list = []
    monkeypatch.setattr(toast_mod, "_announce", announced.append)
    card = ToastManager(host).error("broken")
    assert announced == [card]
    assert card.accessibleName() == "broken"


def test_toast_widget_keeps_the_old_call(host):
    card = ToastWidget(host).show_message("saved", "success")
    assert card.level == "success" and card.label.text() == "saved"


@pytest.mark.parametrize("level", ["info", "success", "warning", "error", "unknown"])
@pytest.mark.parametrize("theme", ["MODERN_DARK", "MODERN_LIGHT"])
def test_the_text_is_readable_in_every_theme(qapp, theme, level):
    """The light theme's palette used to put dark text on the dark card."""
    from Imervue.gui.muted_text import contrast_ratio
    from Imervue.system import modern_theme
    colours = getattr(modern_theme, theme)
    before = qapp.palette()
    qapp.setPalette(modern_theme.build_palette(colours))
    host = QWidget()
    host.resize(600, 300)
    try:
        card = ToastManager(host).show("Saved", level, action=("Undo", lambda: None))
        host.show()
        qapp.processEvents()
        background = card.grab().toImage().pixelColor(card.width() // 2, 3).getRgb()[:3]
        for widget in (card.label, card.action_button):
            text = widget.palette().color(widget.foregroundRole()).getRgb()[:3]
            assert contrast_ratio(text, background) >= 4.5
    finally:
        qapp.setPalette(before)
        host.close()
        host.deleteLater()
