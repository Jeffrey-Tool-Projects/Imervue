"""Qt tests for the Video Edit timeline (``video_edit.timeline_widget``)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QHelpEvent, QImage, QMouseEvent, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QToolTip

from Imervue.video_edit.project import Segment
from Imervue.video_edit.timeline_widget import TimelineWidget


@pytest.fixture
def timeline(qapp):
    widget = TimelineWidget(None)
    # Some native themes use translucent text, which blends with the track.
    palette = widget.palette()
    palette.setColor(QPalette.ColorRole.Text, QColor("#ed14aa"))
    palette.setColor(QPalette.ColorRole.Mid, QColor("#484848"))
    widget.setPalette(palette)
    widget.resize(101, 56)
    yield widget
    widget.deleteLater()


def _mouse(kind, x, buttons=Qt.MouseButton.LeftButton, button=Qt.MouseButton.LeftButton):
    return QMouseEvent(kind, QPointF(x, 20), QPointF(x, 20), button, buttons,
                       Qt.KeyboardModifier.NoModifier)


def _render(timeline):
    image = QImage(timeline.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.black)
    timeline.render(image, QPoint(0, 0))
    return image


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
    timeline.set_state(duration_ms=1000, segments=(Segment(0, 400), Segment(600, 1000)),
                       selected=1, in_ms=100, out_ms=300)
    timeline.set_position(500)
    image = _render(timeline)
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
    image = _render(timeline)
    colour = image.pixelColor(20, timeline.height() // 2)
    if selected == 0:
        assert colour.blue() > colour.green()
    else:
        assert colour.green() > colour.blue()


def test_segments_reuse_one_transparent_layer_during_playback_and_selection(timeline):
    clips = (Segment(100, 400), Segment(500, 850))
    timeline.set_state(duration_ms=1000, segments=clips, selected=0, in_ms=None, out_ms=None)
    before = _render(timeline)
    layer = timeline._segment_layer
    assert layer.toImage().pixelColor(0, 0).alpha() == 0
    timeline.set_state(duration_ms=1000, segments=clips, selected=1, in_ms=150, out_ms=650)
    timeline.set_position(900)
    after = _render(timeline)
    assert timeline._segment_layer is layer
    assert before.pixelColor(18, 18) == QColor(64, 150, 255)
    assert 200 < after.pixelColor(18, 18).blue() < before.pixelColor(18, 18).blue()
    assert after.pixelColor(55, 18) == QColor(48, 190, 160)
    assert after.pixelColor(45, 18) != before.pixelColor(45, 18)
    assert after.pixelColor(90, 18) == timeline.palette().text().color()
    assert after.pixelColor(15, 2) == QColor(80, 220, 120)
    assert after.pixelColor(65, 2) == QColor(240, 90, 80)


def test_layer_tracks_segments_duration_size_font_and_fractional_scale(timeline, monkeypatch):
    def layer_key():
        _render(timeline)
        return timeline._segment_layer.cacheKey()

    def change_clips(duration, clip):
        timeline.set_state(duration_ms=duration, segments=(clip,), selected=None,
                           in_ms=None, out_ms=None)
        return layer_key()

    keys = [change_clips(1000, Segment(0, 300)), change_clips(1000, Segment(400, 900)),
            change_clips(2000, Segment(400, 900))]
    timeline.resize(201, 60)
    keys.append(layer_key())
    font = timeline.font()
    font.setPixelSize(22 if font.pixelSize() != 22 else 20)
    timeline.setFont(font)
    keys.append(layer_key())
    ratio = 1.25 if timeline.devicePixelRatioF() != 1.25 else 1.5
    monkeypatch.setattr(timeline, "devicePixelRatioF", lambda: ratio)
    keys.append(layer_key())
    assert len(set(keys)) == len(keys)
    layer = timeline._segment_layer
    assert layer.devicePixelRatioF() == ratio
    assert 0 <= layer.width() - timeline.width() * ratio < 1
    assert 0 <= layer.height() - timeline.height() * ratio < 1
    assert layer_key() == keys[-1]


def test_narrow_segments_show_a_selection_marker_and_only_fitting_numbers(timeline, monkeypatch):
    drawn = []
    monkeypatch.setattr(QPainter, "drawText", lambda _self, *args: drawn.append(args[-1]))
    font = timeline.font()
    font.setPixelSize(12)
    timeline.setFont(font)
    clips = (Segment(100, 101),) * 100 + (Segment(200, 900), Segment(910, 990))
    timeline.set_state(duration_ms=1000, segments=clips, selected=0, in_ms=None, out_ms=None)
    image = _render(timeline)
    assert drawn == ["101"]
    assert image.pixelColor(10, 28) == timeline.palette().text().color()
    font.setPixelSize(50)
    timeline.setFont(font)
    drawn.clear()
    _render(timeline)
    assert drawn == []


@pytest.mark.parametrize(("selected", "expected"), [
    (0, "1    0:00.100 – 0:00.501"),
    (None, "2    0:00.400 – 0:00.900"),
    (2, "2    0:00.400 – 0:00.900"),
    (-1, "2    0:00.400 – 0:00.900"),
])
def test_tooltip_uses_the_topmost_visible_segment_and_preserves_seek_help(
        timeline, monkeypatch, selected, expected):
    tips, seeks = [], []
    monkeypatch.setattr(QToolTip, "showText", lambda _pos, text, *_args: tips.append(text))
    timeline.seek_requested.connect(seeks.append)
    timeline.setToolTip("Seek in the edited video")
    clips = (Segment(100, 501), Segment(400, 900), Segment(930, 931))
    timeline.set_state(duration_ms=1000, segments=clips, selected=selected, in_ms=None, out_ms=None)
    for x, y in [(45, 28), (94, 28), (45, 2), (5, 28)]:
        pos = QPoint(x, y)
        QApplication.sendEvent(timeline, QHelpEvent(QEvent.Type.ToolTip, pos, pos))
    assert tips == [expected, "3    0:00.930 – 0:00.931", timeline.toolTip(), timeline.toolTip()]
    assert not seeks and timeline.toolTip() == "Seek in the edited video"
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseButtonPress, 45))
    QApplication.sendEvent(timeline, _mouse(QMouseEvent.Type.MouseMove, 94,
                                            button=Qt.MouseButton.NoButton))
    assert seeks == [450, 940]


def test_empty_timeline_paints_only_the_track(timeline):
    image = _render(timeline)
    assert image.pixel(50, timeline.height() // 2) == timeline.palette().mid().color().rgba()


def test_size_hint_is_wide_and_short(timeline):
    hint = timeline.sizeHint()
    assert hint.width() > hint.height() == 56
