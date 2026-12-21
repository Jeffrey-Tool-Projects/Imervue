"""Tests for the zoomable picture under the Healing Brush and the Clone Stamp."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QPixmap, QWheelEvent
from PySide6.QtTest import QTest

from Imervue.gui.zoom_canvas import MAX_ZOOM, ViewTransform, ZoomCanvas


# ---------------------------------------------------------------------------
# ViewTransform
# ---------------------------------------------------------------------------

def test_the_picture_fits_and_maps_both_ways():
    view = ViewTransform((400, 200), (200, 200))
    assert view.fit_scale() == pytest.approx(0.5)
    assert view.to_view(0, 0) == pytest.approx((0, 50))
    assert view.to_view(400, 200) == pytest.approx((200, 150))
    assert view.to_image(*view.to_view(123, 45)) == pytest.approx((123, 45))


def test_zoom_keeps_the_point_under_the_cursor():
    view = ViewTransform((400, 200), (200, 200))
    before = view.to_image(150, 80)
    view.zoom_at(2.0, 150, 80)
    assert view.zoom == pytest.approx(2.0)
    assert view.to_image(150, 80) == pytest.approx(before)


def test_zoom_stays_between_fit_and_the_maximum():
    view = ViewTransform((100, 100), (100, 100))
    view.zoom_at(0.5, 50, 50)
    assert view.zoom == pytest.approx(1.0)
    for _ in range(40):
        view.zoom_at(2.0, 50, 50)
    assert view.zoom == pytest.approx(MAX_ZOOM)


def test_pan_moves_the_picture_and_cannot_lose_it():
    view = ViewTransform((100, 100), (100, 100), zoom=4.0)
    view.pan(40, 0)                              # drag right: the picture follows
    assert view.centre[0] == pytest.approx(40)
    view.pan(100_000, -100_000)
    assert view.centre == pytest.approx((0, 100))
    view.fit()
    assert (view.zoom, view.centre) == (1.0, (50.0, 50.0))


# ---------------------------------------------------------------------------
# ZoomCanvas
# ---------------------------------------------------------------------------

class _Recording(ZoomCanvas):
    def __init__(self, *args):
        super().__init__(*args)
        self.clicks = []

    def image_press(self, x, y, event):
        self.clicks.append((x, y))


@pytest.fixture
def canvas(qapp):
    pixmap = QPixmap(400, 200)
    pixmap.fill(QColor("grey"))
    widget = _Recording(pixmap, (2000, 1000))
    widget.resize(400, 200)                                # at least the minimum size
    widget.show()
    qapp.processEvents()
    yield widget
    widget.deleteLater()


def _wheel(widget, steps, pos):
    event = QWheelEvent(QPointF(pos), QPointF(widget.mapToGlobal(pos)), QPoint(0, 0),
                        QPoint(0, 120 * steps), Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    widget.wheelEvent(event)


def test_clicks_arrive_in_image_pixels_also_when_zoomed(canvas):
    middle = canvas.rect().center()
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=middle)
    assert canvas.clicks[-1] == pytest.approx((1000, 500), abs=6)   # half a screen pixel
    _wheel(canvas, 3, middle)
    assert canvas.view.zoom > 1.9
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=middle)
    assert canvas.clicks[-1] == pytest.approx((1000, 500), abs=6)   # it stays under the cursor
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=middle + QPoint(10, 0))
    assert 1000 < canvas.clicks[-1][0] < 1050             # finer steps when zoomed


def test_middle_drag_pans_without_clicking(canvas):
    _wheel(canvas, 4, QPoint(200, 100))
    before = canvas.view.centre
    QTest.mousePress(canvas, Qt.MouseButton.MiddleButton, pos=QPoint(200, 100))
    QTest.mouseMove(canvas, QPoint(240, 100))
    QTest.mouseRelease(canvas, Qt.MouseButton.MiddleButton, pos=QPoint(240, 100))
    assert canvas.clicks == []
    assert canvas.view.centre[0] < before[0]


def test_space_drag_pans_and_double_click_fits(canvas):
    _wheel(canvas, 4, QPoint(200, 100))
    QTest.keyPress(canvas, Qt.Key.Key_Space)
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=QPoint(200, 100))
    QTest.mouseMove(canvas, QPoint(160, 100))
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=QPoint(160, 100))
    QTest.keyRelease(canvas, Qt.Key.Key_Space)
    assert canvas.clicks == []
    QTest.mouseDClick(canvas, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert canvas.view.zoom == pytest.approx(1.0)


def test_the_healing_and_clone_canvases_place_marks_in_image_pixels(qapp):
    from Imervue.gui.clone_stamp_dialog import _StampCanvas
    from Imervue.gui.healing_brush_dialog import _SpotCanvas
    pixmap = QPixmap(100, 100)
    heal = _SpotCanvas(pixmap, (1000, 1000))
    stamp = _StampCanvas(pixmap, (1000, 1000), None)
    try:
        for widget in (heal, stamp):
            widget.resize(400, 400)
        QTest.mouseClick(heal, Qt.MouseButton.LeftButton, pos=QPoint(200, 200))
        assert (heal.spots()[0].x, heal.spots()[0].y) == pytest.approx((500, 500), abs=3)
        QTest.mouseClick(heal, Qt.MouseButton.RightButton, pos=QPoint(200, 200))
        assert heal.spots() == []
        QTest.mouseClick(stamp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                         QPoint(40, 40))
        QTest.mouseClick(stamp, Qt.MouseButton.LeftButton, pos=QPoint(360, 360))
        only = stamp.stamps()[0]
        assert (only.sx, only.sy, only.dx, only.dy) == pytest.approx((100, 100, 900, 900), abs=3)
        heal.grab()                                       # draws the picture and the marks
        stamp.grab()
    finally:
        heal.deleteLater()
        stamp.deleteLater()
