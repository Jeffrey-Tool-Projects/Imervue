"""Keep workspace and document tabs readable as the window changes size."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QApplication, QTabBar, QWidget

from Imervue.system.ui_scale import scaled_px


class _TabFont(QObject):
    def __init__(self, bar: QTabBar, host: QWidget):
        super().__init__(bar)
        host.installEventFilter(self)
        self.resize_text(host.width())

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show,
                            QEvent.Type.ApplicationFontChange):
            self.resize_text(obj.width())
        return False

    def resize_text(self, width: int) -> None:
        # Use logical pixels. Qt already scales the widget for screen density.
        base = max(scaled_px(16), QFontInfo(QApplication.font()).pixelSize())
        size = base + max(0, min(4, (width - 800) // 240))
        bar = self.parent()
        font = bar.font()
        if font.pixelSize() != size:
            font.setPixelSize(size)
            bar.setFont(font)


def fit_tab_text(bar: QTabBar, host: QWidget) -> None:
    """Scale from the host width so a long filename cannot shrink the font."""
    if bar.findChild(_TabFont) is None:
        _TabFont(bar, host)
    bar.setUsesScrollButtons(True)
