"""Workspace and document tabs: one step above the body text, at any window width."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication, QTabBar, QWidget


class _TabFont(QObject):
    def __init__(self, bar: QTabBar, host: QWidget):
        super().__init__(bar)
        host.installEventFilter(self)
        self.resize_text()

    def eventFilter(self, _obj, event):  # noqa: N802 - Qt override
        # A child widget hears of a new application font only as its own FontChange.
        if event.type() in (QEvent.Type.Show, QEvent.Type.FontChange,
                            QEvent.Type.ApplicationFontChange):
            self.resize_text()
        return False

    def resize_text(self) -> None:
        # Logical pixels: Qt already scales the widget for screen density, and
        # the application font already carries the UI scale.
        size = QFontInfo(QApplication.font()).pixelSize() + 1
        bar = self.parent()
        font = bar.font()
        if font.pixelSize() != size:
            font.setPixelSize(size)
            bar.setFont(font)


def fit_tab_text(bar: QTabBar, host: QWidget) -> None:
    """Keep the text of *bar* one pixel above the body text; long names scroll, not shrink."""
    if bar.findChild(_TabFont) is None:
        _TabFont(bar, host)
    bar.setUsesScrollButtons(True)
