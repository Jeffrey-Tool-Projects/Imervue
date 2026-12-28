"""Qt tests for the Video Edit timeline (``video_edit.timeline_widget``)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPalette
from PySide6.QtWidgets import QApplication

from Imervue.video_edit.project import Segment
from Imervue.video_edit.timeline_widget import TimelineWidget


@pytest.fixture
def timeline(qapp):
    widget = TimelineWidget(None)
    widget.resize(101, 56)
    yield widget
    widget.deleteLater()


def _mouse(kind, x, buttons=Qt.MouseButton.LeftButton, button=Qt.MouseButton.LeftButton):
    return QMouseEvent(kind, QPointF(x, 20), QPointF(x, 20), button, buttons,
                       Qt.KeyboardModifier.NoModifier)


def test_click_and_drag_seek(timeline):
    timeline.set_state(duration_ms=1000, segments=(), selected=None, in_ms=None, out_ms=None)
    seeks = []
    timeline.seek_requested.connect(seeks.append)
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseButtonPress, 50))
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseMove, 100,
                                            button=Qt.MouseButton.NoButton))
    assert seeks == [500, 1000]


def test_right_click_and_plain_move_do_not_seek(timeline):
    timeline.set_state(duration_ms=1000, segments=(), selected=None, in_ms=None, out_ms=None)
    seeks = []
    timeline.seek_requested.connect(seeks.append)
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseButtonPress, 50,
                                            Qt.MouseButton.RightButton,
                                            Qt.MouseButton.RightButton))
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseMove, 60,
                                            Qt.MouseButton.NoButton, Qt.MouseButton.NoButton))
    assert seeks == []


def test_nothing_to_seek_without_a_length(timeline):
    seeks = []
    timeline.seek_requested.connect(seeks.append)
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseButtonPress, 50))
    assert seeks == []


def test_paints_segments_marks_and_playhead(timeline):
    palette = timeline.palette()
    palette.setColor(QPalette.ColorRole.Text, QColor("#ed14aa"))
    timeline.setPalette(palette)
    timeline.set_state(duration_ms=1000, segments=(Segment(0, 400), Segment(600, 1000)),
                       selected=1, in_ms=100, out_ms=300)
    timeline.set_position(500)
    image = QImage(timeline.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.black)
    timeline.render(image, QPoint(0, 0))
    middle = timeline.height() // 2
    assert image.pixelColor(20, middle).blue() > 200           # first segment
    assert image.pixelColor(50, middle) == timeline.palette().text().color()     # the playhead
    assert image.pixelColor(10, 2).green() > 150               # the green In mark
    assert image.pixelColor(30, 2).red() > 200                 # the red Out mark


@pytest.mark.parametrize("selected", [0, 1])
def test_overlapping_ranges_keep_the_selected_colour_on_top(timeline, selected):
    clip = Segment(100, 900)
    timeline.set_state(duration_ms=1000, segments=(clip, clip),
                       selected=selected, in_ms=None, out_ms=None)
    image = QImage(timeline.size(), QImage.Format.Format_ARGB32)
    timeline.render(image, QPoint(0, 0))
    colour = image.pixelColor(20, timeline.height() // 2)
    if selected == 0:
        assert colour.blue() > colour.green()
    else:
        assert colour.green() > colour.blue()


def test_empty_timeline_paints_only_the_track(timeline):
    image = QImage(timeline.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.black)
    timeline.render(image, QPoint(0, 0))
    assert image.pixel(50, timeline.height() // 2) == timeline.palette().mid().color().rgba()


def test_size_hint_is_wide_and_short(timeline):
    hint = timeline.sizeHint()
    assert hint.width() > hint.height() == 56
