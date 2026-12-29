"""
Toast 通知系統
Toast notifications: short messages stacked at the bottom of a window.

One :class:`ToastManager` per host window. Each message is a
:class:`ToastCard`; up to :data:`MAX_VISIBLE` stay on screen at once, so a new
message no longer replaces the one before it. A card may carry one action
button ("Undo", "Open", "Show in folder"), a click on the card dismisses it,
the pointer over it holds its timer, and screen readers hear it.

On a :class:`QMainWindow` the cards sit over the central widget, so they show
on every tab; the toast used to live on the GL viewer and vanished whenever
the list view or another tab was in front.
"""
from __future__ import annotations

import html
import logging
import re
from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, QRect, Qt, QTimer
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from Imervue.system.ui_scale import font_px, scaled_px

logger = logging.getLogger("Imervue.toast")

# Messages shown at the same time; an older one leaves when a newer one would exceed it.
MAX_VISIBLE = 3
# Default display time per level, in milliseconds (a card with an action stays longer).
DURATIONS_MS = {"info": 2500, "success": 2500, "warning": 4000, "error": 6000}
ACTION_EXTRA_MS = 3000
_MARGIN = 16
_GAP = 6
# Bound the shaping work on every resize, even for a pasted diagnostic.
_LAYOUT_CHARS = 4096

# Dark in every theme, and close to solid: what lies underneath must not show through the text.
_BACKGROUND = {
    "info": "rgba(50,50,50,245)",
    "success": "rgba(30,100,50,245)",
    "warning": "rgba(150,105,0,245)",
    "error": "rgba(160,30,30,245)",
}
_TEXT = "#ffffff"

Action = tuple[str, Callable[[], object]]


def display_time(level: str, *, has_action: bool, duration_ms: int | None = None) -> int:
    """How long a card stays: the caller's time, else the level's, longer with an action."""
    if duration_ms is not None:
        return int(duration_ms)
    base = DURATIONS_MS.get(level, DURATIONS_MS["info"])
    return base + (ACTION_EXTRA_MS if has_action else 0)


def stack_positions(anchor: QRect, heights: list[int], width: int) -> list[tuple[int, int]]:
    """Top-left corners for cards of *heights*, newest last at the bottom, centred in *anchor*."""
    x = anchor.x() + max(0, (anchor.width() - width) // 2)
    y = anchor.y() + anchor.height() - _MARGIN
    positions: list[tuple[int, int]] = []
    for height in reversed(heights):
        y -= height
        positions.append((x, max(anchor.y() + _MARGIN, y)))
        y -= _GAP
    return list(reversed(positions))


def _fit_message(text: str, metrics: QFontMetrics, width: int, height: int) -> str:
    """Wrap first, then shorten unbreakable words and, if necessary, the message."""
    if len(text) > _LAYOUT_CHARS:
        half = _LAYOUT_CHARS // 2
        text = text[:half] + "…" + text[-half:]
    box = QRect(0, 0, width, height)
    flags = Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextExpandTabs

    def bounds(value: str) -> QRect:
        return metrics.boundingRect(box, flags, value)

    def elide(value: str, lines: int = 1) -> str:
        return metrics.elidedText(value, Qt.TextElideMode.ElideMiddle, lines * max(1, width - 2))

    needed = bounds(text)
    if needed.width() > width:
        text = re.sub(r"\S+", lambda match: elide(match[0]), text)
        needed = bounds(text)
    if needed.height() <= height and needed.width() <= width:
        return text

    text = " ".join(text.split())
    lines = height // metrics.lineSpacing()
    while lines > 1:
        candidate = elide(text, lines)
        needed = bounds(candidate)
        if needed.height() <= height and needed.width() <= width:
            return candidate
        lines //= 2
    return elide(text)


class ToastCard(QFrame):
    """One message: text, an optional action button; click to dismiss."""

    def __init__(self, parent: QWidget, text: str, level: str, action: Action | None,
                 on_close: Callable[[ToastCard], None]):
        super().__init__(parent)
        self.level = level
        self._on_close = on_close
        self._closing = False
        self._remaining = -1
        self.setObjectName("toastCard")
        self.setAccessibleName(text)
        self.setStyleSheet(
            f"QFrame#toastCard {{background: {_BACKGROUND.get(level, _BACKGROUND['info'])};"
            f" border-radius: 6px;}}"
            # The colour is set on the text itself: the theme's palette wins over the card's.
            f" QLabel {{background: transparent; color: {_TEXT}; {font_px(13)}}}"
            f" QPushButton {{{font_px(13)} font-weight: bold; color: {_TEXT};"
            f" background: rgba(255,255,255,45); border: none; border-radius: 4px;"
            f" padding: {scaled_px(3)}px {scaled_px(10)}px;}}")
        row = QHBoxLayout(self)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.label.setWordWrap(True)
        row.addWidget(self.label, 1)
        self.action_button: QPushButton | None = None
        if action is not None:
            label, callback = action
            self.action_button = QPushButton(label)
            self.action_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.action_button.clicked.connect(lambda: self._run_action(callback))
            row.addWidget(self.action_button)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.dismiss)
        self._anim: QPropertyAnimation | None = None

    def fit(self, width: int, height: int) -> None:
        """Fit the message around the polished action button within this card's share."""
        self.ensurePolished()
        row = self.layout()
        metrics = self.label.fontMetrics()
        left, right = scaled_px(14), scaled_px(10)
        available = width - left - right
        extra = 0
        if self.action_button is not None:
            button = self.action_button.sizeHint()
            beside = available - button.width() - row.spacing()
            if beside < scaled_px(100):
                row.setDirection(QBoxLayout.Direction.TopToBottom)
                extra = button.height() + row.spacing()
                if button.width() > available:
                    left = right = max(0, (width - button.width()) // 2)
                    available = width - left - right
            else:
                row.setDirection(QBoxLayout.Direction.LeftToRight)
                available = beside
        padding = max(0, min(scaled_px(8), (height - extra - metrics.height()) // 2))
        row.setContentsMargins(left, padding, right, padding)
        full = self.accessibleName()
        shown = _fit_message(full, metrics, max(1, available),
                             max(metrics.height(), height - extra - 2 * padding))
        self.label.setText(shown)
        tip = full if shown != full else ""
        if "<" in tip:
            tip = "<qt>" + html.escape(tip).replace("\n", "<br>") + "</qt>"
        self.label.setToolTip(tip)
        self.setFixedSize(width, max(row.minimumSize().height(), row.heightForWidth(width)))
        row.activate()

    @property
    def closing(self) -> bool:
        """Whether the card is fading out (or gone)."""
        return self._closing

    def _run_action(self, callback: Callable[[], object]) -> None:
        try:
            callback()
        finally:
            self.dismiss()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        """A click anywhere on the card (but its button) dismisses it."""
        self.dismiss()
        event.accept()

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt naming
        """Hold the timer while the pointer rests on the card, so it can be read."""
        if self.timer.isActive():
            self._remaining = self.timer.remainingTime()
            self.timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if not self._closing and self._remaining >= 0:
            self.timer.start(max(self._remaining, 1200))
        super().leaveEvent(event)

    def dismiss(self) -> None:
        """Fade the card out, then tell the stack it is gone."""
        if self._closing:
            return
        self._closing = True
        self.timer.stop()
        self._anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._anim.setDuration(250)
        self._anim.setStartValue(self._opacity.opacity())
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InQuad)
        self._anim.finished.connect(self._finish)
        self._anim.start()

    def _finish(self) -> None:
        self.hide()
        self._on_close(self)
        self.deleteLater()


class _ResizeWatcher(QObject):
    """Restacks the cards when the host changes size."""

    def __init__(self, manager: ToastManager):
        super().__init__(manager.host)
        self._manager = manager

    def eventFilter(self, _obj, event) -> bool:  # noqa: N802 - Qt naming
        if event.type() == QEvent.Type.Resize:
            self._manager.restack()
        return False


class ToastManager:
    """Per-window toast stack: ``info`` / ``success`` / ``warning`` / ``error``."""

    def __init__(self, host: QWidget):
        self.host = host
        self.cards: list[ToastCard] = []
        self._watcher = _ResizeWatcher(self)
        host.installEventFilter(self._watcher)

    def _anchor(self) -> QRect:
        """The area the cards sit in: a main window's central widget, else the host."""
        if isinstance(self.host, QMainWindow) and self.host.centralWidget() is not None:
            return self.host.centralWidget().geometry()
        return self.host.rect()

    def show(self, text: str, level: str = "info", duration_ms: int | None = None, *,
             action: Action | None = None) -> ToastCard:
        """Show *text*; returns the card (its ``action_button`` runs *action*)."""
        card = ToastCard(self.host, text, level, action, self._forget)
        self.cards.append(card)
        live = [c for c in self.cards if not c.closing]
        for old in live[:-MAX_VISIBLE]:
            old.dismiss()
        card.timer.start(display_time(level, has_action=action is not None,
                                      duration_ms=duration_ms))
        card.show()
        self.restack()
        _announce(card)
        logger.debug("toast %s: %s", level, text)
        return card

    def _forget(self, card: ToastCard) -> None:
        if card in self.cards:
            self.cards.remove(card)
        self.restack()

    def visible_cards(self) -> list[ToastCard]:
        """The cards still on screen (not fading out), oldest first."""
        return [card for card in self.cards if not card.closing]

    def restack(self) -> None:
        """Lay the visible cards out from the bottom of the anchor area."""
        cards = self.visible_cards()
        anchor = self._anchor()
        width = max(1, min(scaled_px(520), anchor.width() - 2 * _MARGIN))
        remaining = anchor.height() - 2 * _MARGIN - _GAP * (len(cards) - 1)
        for card in cards:
            card.fit(width, remaining)
        # Short messages leave the rest of their share for longer ones.
        for i, card in enumerate(sorted(cards, key=ToastCard.height)):
            share = remaining // (len(cards) - i)
            if card.height() > share:
                card.fit(width, share)
            remaining -= card.height()
        heights = [card.height() for card in cards]
        for card, (x, y) in zip(cards, stack_positions(anchor, heights, width), strict=True):
            card.move(x, y)
            card.raise_()

    def info(self, text: str, duration_ms: int | None = None, *,
             action: Action | None = None) -> ToastCard:
        return self.show(text, "info", duration_ms, action=action)

    def success(self, text: str, duration_ms: int | None = None, *,
                action: Action | None = None) -> ToastCard:
        return self.show(text, "success", duration_ms, action=action)

    def warning(self, text: str, duration_ms: int | None = None, *,
                action: Action | None = None) -> ToastCard:
        return self.show(text, "warning", duration_ms, action=action)

    def error(self, text: str, duration_ms: int | None = None, *,
              action: Action | None = None) -> ToastCard:
        return self.show(text, "error", duration_ms, action=action)


class ToastWidget:
    """A one-host toast with the old ``show_message`` call, for code that owns no manager."""

    def __init__(self, parent: QWidget):
        self._manager = ToastManager(parent)

    def show_message(self, text: str, level: str = "info",
                     duration_ms: int | None = None) -> ToastCard:
        return self._manager.show(text, level, duration_ms)


def _announce(card: ToastCard) -> None:
    """Tell assistive technology about the new message."""
    from PySide6.QtGui import QAccessible, QAccessibleEvent
    QAccessible.updateAccessibility(QAccessibleEvent(card, QAccessible.Event.Alert))
