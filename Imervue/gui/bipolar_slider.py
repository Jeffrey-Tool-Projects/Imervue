"""A slider for an adjustment that goes both ways from "unchanged".

A plain slider fills from its left end, so a photo with nothing adjusted showed
every slider half full. :class:`BipolarSlider` fills from zero to the handle:
an untouched adjustment shows no fill, and the fill says which way and how far.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent, QPalette
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider, QWidget

from Imervue.system.ui_scale import scaled_px

_GROOVE_PX = 4
_ZERO_MARK_PX = 10


def fill_span(value_x: float, zero_x: float) -> tuple[float, float]:
    """``(left, width)`` of the fill between the zero mark and the handle."""
    return min(value_x, zero_x), abs(value_x - zero_x)


class BipolarSlider(QSlider):
    """Horizontal slider that fills from zero; a double-click puts it back to zero."""

    def __init__(self, minimum: int, maximum: int, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(minimum, maximum)
        self.setValue(0)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        """Back to zero, the unchanged state."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.setValue(0)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _handle_rect(self, option: QStyleOptionSlider) -> QRectF:
        """Where the style puts (and hit-tests) the handle."""
        return QRectF(self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self))

    def _centre_of(self, value: int, option: QStyleOptionSlider) -> float:
        probe = QStyleOptionSlider(option)
        probe.sliderPosition = value
        return self._handle_rect(probe).center().x()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt override
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        group = QPalette.ColorGroup.Active if self.isEnabled() else QPalette.ColorGroup.Disabled

        def colour(role: QPalette.ColorRole):
            return self.palette().color(group, role)

        middle = self.rect().center().y() + 0.5
        half = scaled_px(_GROOVE_PX) / 2
        handle, zero = self._handle_rect(option), self._centre_of(0, option)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(colour(QPalette.ColorRole.Mid))
        painter.drawRoundedRect(QRectF(0, middle - half, self.width(), 2 * half), half, half)
        mark = scaled_px(_ZERO_MARK_PX)
        painter.drawRect(QRectF(zero - 1, middle - mark / 2, 2, mark))
        left, width = fill_span(handle.center().x(), zero)
        painter.setBrush(colour(QPalette.ColorRole.Highlight))
        painter.drawRect(QRectF(left, middle - half, width, 2 * half))
        lit = self.hasFocus() or self.isSliderDown() or self.underMouse()
        painter.setBrush(colour(QPalette.ColorRole.Highlight if lit and self.isEnabled()
                                else QPalette.ColorRole.Text))
        radius = min(handle.width(), handle.height()) / 2
        painter.drawEllipse(handle.center(), radius, radius)
        painter.end()
