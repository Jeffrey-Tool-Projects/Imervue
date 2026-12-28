"""The toast stack: several messages at once, actions, dismissal, placement."""
from __future__ import annotations

from itertools import pairwise

import pytest
from PySide6.QtCore import QRect, Qt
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
from Imervue.user_settings.user_setting_dict import user_setting_dict

_EXPORT = "Video exported: " + "holiday sea view " * 12 + "final.mp4"


@pytest.fixture
def host(qapp):
    user_setting_dict["ui_scale_percent"] = 100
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


def _assert_card_fits(card) -> None:
    assert card.parentWidget().rect().contains(card.geometry())
    if button := card.action_button:
        assert card.rect().contains(button.geometry())
        assert button.size().expandedTo(button.minimumSizeHint()) == button.size()
    label = card.label
    box = label.contentsRect()
    flags = Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextExpandTabs
    needed = label.fontMetrics().boundingRect(box, flags, label.text())
    assert needed.width() <= box.width() + 1
    assert needed.height() <= box.height()


def test_export_wraps_beside_its_action_at_the_actual_width(host):
    host.resize(390, 520)
    host.show()
    card = ToastManager(host).success(_EXPORT, action=("Show in Folder", lambda: None))
    _assert_card_fits(card)
    assert card.label.text() == _EXPORT
    assert not card.label.toolTip()


@pytest.mark.parametrize("length", [180, 50000])
def test_long_filename_keeps_its_extension_and_full_message(host, length):
    host.show()
    message = "Video exported: " + "M" * length + ".webm"
    card = ToastManager(host).success(message)
    _assert_card_fits(card)
    assert card.label.text().startswith("Video exported: M")
    assert card.label.text().endswith(".webm")
    assert "…" in card.label.text()
    assert card.accessibleName() == card.label.toolTip() == message


def test_stack_elides_then_restores_multiline_messages_on_resize(host):
    host.resize(320, 240)
    host.show()
    manager = ToastManager(host)
    messages = [f"Export\t{i}\n" + "retry\n" * 5 + "failed" for i in range(MAX_VISIBLE)]
    cards = [manager.error(message) for message in messages]
    for card, message in zip(cards, messages, strict=True):
        _assert_card_fits(card)
        assert card.label.text() != message
        assert card.accessibleName() == card.label.toolTip() == message
    for older, newer in pairwise(cards):
        assert older.geometry().bottom() + 1 < newer.y()
    host.resize(800, 800)
    for card, message in zip(cards, messages, strict=True):
        _assert_card_fits(card)
        assert card.label.text() == message
        assert not card.label.toolTip()


def test_short_cards_leave_room_for_a_multiline_message(host):
    host.show()
    manager = ToastManager(host)
    message = "Export\n" + "retry\n" * 5 + "failed"
    long = manager.error(message)
    short = manager.info("Done")
    manager.info("Saved")
    host.resize(390, long.height() + 2 * short.height() + 48)
    assert long.label.text() == message
    _assert_card_fits(long)


def test_filename_markup_stays_literal(host):
    message = "Saved <b>draft</b>.png"
    card = ToastManager(host).info(message)
    assert card.label.textFormat() == Qt.TextFormat.PlainText
    assert card.label.text() == message


def test_truncated_markup_is_literal_in_the_tooltip(host):
    from PySide6.QtGui import QTextDocument

    message = "<b>draft</b> & " + "M" * 180 + ".png"
    card = ToastManager(host).info(message)
    tooltip = QTextDocument()
    tooltip.setHtml(card.label.toolTip())
    assert tooltip.toPlainText() == card.accessibleName() == message


def test_large_ui_keeps_actions_and_filenames_inside_a_narrow_window(host):
    user_setting_dict["ui_scale_percent"] = 200
    host.resize(350, 400)
    host.show()
    manager = ToastManager(host)
    cards = [manager.success(_EXPORT, action=("Show in Folder", lambda: None))
             for _ in range(MAX_VISIBLE)]
    for card in cards:
        assert card.label.text().endswith(".mp4")
        _assert_card_fits(card)
    for older, newer in pairwise(cards):
        assert older.geometry().bottom() + 1 < newer.y()


@pytest.mark.parametrize("message", ["Deleted 2", ""])
def test_the_action_button_runs_and_dismisses(host, message):
    host.show()
    manager = ToastManager(host)
    ran: list[bool] = []
    card = manager.success(message, action=("Undo", lambda: ran.append(True)))
    _assert_card_fits(card)
    assert card.action_button is not None and card.action_button.text() == "Undo"
    card.action_button.click()
    assert ran == [True]
    assert card.closing


def test_a_click_on_the_card_dismisses_it(host):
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
