"""The slider that fills from zero to its handle."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPalette
from PySide6.QtTest import QTest

from Imervue.gui.bipolar_slider import BipolarSlider, fill_span

FILL, GROOVE = QColor("#00ff00"), QColor("#0000ff")


@pytest.fixture
def slider(qapp):
    widget = BipolarSlider(-100, 100)
    palette = QPalette(widget.palette())
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        palette.setColor(group, QPalette.ColorRole.Highlight, FILL)
        palette.setColor(group, QPalette.ColorRole.Mid, GROOVE)
        palette.setColor(group, QPalette.ColorRole.Text, QColor("#ffffff"))
    widget.setPalette(palette)
    widget.resize(400, 24)
    yield widget
    widget.deleteLater()


def _row(widget) -> list[str]:
    """Colours along the groove, left to right."""
    image = QImage(widget.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.black)
    widget.render(image, QPoint())
    y = widget.rect().center().y()
    return [image.pixelColor(x, y).name() for x in range(widget.width())]


@pytest.mark.parametrize(("value", "zero", "expected"), [
    (50.0, 50.0, (50.0, 0.0)), (80.0, 50.0, (50.0, 30.0)), (10.0, 50.0, (10.0, 40.0))])
def test_the_fill_runs_between_zero_and_the_handle(value, zero, expected):
    assert fill_span(value, zero) == expected


def test_it_starts_at_zero_within_its_range(slider):
    assert (slider.minimum(), slider.value(), slider.maximum()) == (-100, 0, 100)
    assert slider.orientation() == Qt.Orientation.Horizontal


def test_an_unchanged_adjustment_shows_no_fill(slider):
    row = _row(slider)
    assert FILL.name() not in row
    assert GROOVE.name() in row


@pytest.mark.parametrize(("value", "filled", "empty"), [(60, 240, 160), (-60, 160, 240)])
def test_the_fill_is_on_the_side_of_the_change(slider, value, filled, empty):
    slider.setValue(value)
    row = _row(slider)
    assert row[filled] == FILL.name()
    assert row[empty] == GROOVE.name()


def test_a_double_click_puts_it_back_to_zero_once(slider):
    slider.setValue(40)
    seen = []
    slider.valueChanged.connect(seen.append)
    QTest.mouseDClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(20, 12))
    assert slider.value() == 0
    assert seen[-1] == 0


def test_another_button_does_not_reset(slider):
    slider.setValue(40)
    QTest.mouseDClick(slider, Qt.MouseButton.RightButton, pos=QPoint(20, 12))
    assert slider.value() == 40


def test_a_disabled_slider_still_paints_and_ignores_the_mouse(slider):
    slider.setValue(40)
    slider.setEnabled(False)
    assert FILL.name() not in _row(slider)
    QTest.mouseDClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(20, 12))
    assert slider.value() == 40
