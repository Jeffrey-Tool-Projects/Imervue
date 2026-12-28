"""Pure tests for the Video Edit segment list and export settings (``video_edit.project``)."""
from __future__ import annotations

import pytest

from Imervue.video_edit import project as vp
from Imervue.video_edit.project import Segment, VideoExportSettings


def test_segment_length_contains_and_round_trip():
    segment = Segment(1000, 2500)
    assert segment.duration_ms == 1500
    assert segment.contains(1000) and segment.contains(2499)
    assert not segment.contains(2500) and not segment.contains(999)
    assert Segment.from_dict(segment.to_dict()) == segment


@pytest.mark.parametrize("data", [
    None, [], {"start_ms": 0}, {"start_ms": "0", "end_ms": 500},
    {"start_ms": True, "end_ms": 500}, {"start_ms": 0, "end_ms": 50},
])
def test_malformed_or_short_segment_dicts_give_none(data):
    assert Segment.from_dict(data) is None


def test_segment_from_dict_is_clamped_to_the_video():
    assert Segment.from_dict({"start_ms": 500, "end_ms": 9000}, 2000) == Segment(500, 2000)


@pytest.mark.parametrize(("a", "b", "duration", "expected"), [
    (0, 1000, 0, Segment(0, 1000)),
    (1000, 0, 0, Segment(0, 1000)),            # either order
    (-500, 600, 0, Segment(0, 600)),           # floored at 0
    (500, 9000, 2000, Segment(500, 2000)),     # capped at the length
    (0, 99, 0, None),                          # just under the minimum
    (0, 100, 0, Segment(0, 100)),              # exactly the minimum
    (1950, 2500, 2000, None),                  # too short once clamped
])
def test_make_segment(a, b, duration, expected):
    assert vp.make_segment(a, b, duration) == expected


def test_whole_video_and_unknown_length():
    assert vp.whole_video(3000) == (Segment(0, 3000),)
    assert vp.whole_video(0) == ()


def test_total_duration_and_index_at():
    segments = (Segment(0, 1000), Segment(2000, 2500))
    assert vp.total_duration_ms(segments) == 1500
    assert vp.total_duration_ms(()) == 0
    assert vp.segment_index_at(segments, 2100) == 1
    assert vp.segment_index_at(segments, 1500) is None


@pytest.mark.parametrize(("selected", "position", "expected"), [
    (1, 500, 1), (0, 500, 0), (1, 499, 0), (0, 1000, 1), (4, 500, 0), (-1, 2500, None),
])
def test_segment_at_prefers_the_selection_only_when_it_contains_the_playhead(
        selected, position, expected):
    segments = (Segment(0, 1000), Segment(500, 2500))
    assert vp.segment_index_at(segments, position, selected=selected) == expected


def test_duplicate_preserves_both_neighbours_and_ignores_missing_rows():
    first, middle, last = Segment(2000, 3000), Segment(500, 1600), Segment(0, 500)
    segments = (first, middle, last)
    assert vp.duplicate_segment(segments, 1) == (first, middle, middle, last)
    assert vp.duplicate_segment(segments, -1) == segments
    assert vp.duplicate_segment(segments, len(segments)) == segments
    assert vp.duplicate_segment((), 0) == ()


def test_split_never_changes_a_different_overlap_or_extends_a_range():
    first, second = Segment(0, 1000), Segment(500, 2500)
    segments = (first, second)
    assert vp.split_segments(segments, 600, index=1) == (first, Segment(500, 600), Segment(600, 2500))
    assert vp.split_segments(segments, 599, index=1) == segments
    assert vp.split_segments(segments, 200, index=1) == segments
    assert vp.split_segments(segments, 600, index=-1) == segments
    assert vp.split_segments(segments, 600, index=2) == segments


def test_remove_segment_keeps_order_and_ignores_bad_index():
    segments = (Segment(0, 1000), Segment(1000, 2000), Segment(2000, 3000))
    assert vp.remove_segment(segments, 1) == (Segment(0, 1000), Segment(2000, 3000))
    assert vp.remove_segment(segments, 5) == segments
    assert vp.remove_segment(segments, -1) == segments


@pytest.mark.parametrize(("index", "delta", "order", "new_index"), [
    (0, 1, (1, 0, 2), 1),
    (2, -1, (0, 2, 1), 1),
    (0, -1, (0, 1, 2), 0),      # stops at the top
    (2, 5, (0, 1, 2), 2),       # stops at the bottom
    (7, 1, (0, 1, 2), 7),       # out of range: nothing changes
])
def test_move_segment(index, delta, order, new_index):
    segments = (Segment(0, 1000), Segment(1000, 2000), Segment(2000, 3000))
    moved, at = vp.move_segment(segments, index, delta)
    assert moved == tuple(segments[i] for i in order)
    assert at == new_index


def test_split_segments():
    segments = (Segment(0, 1000), Segment(2000, 4000))
    assert vp.split_segments(segments, 3000) == (
        Segment(0, 1000), Segment(2000, 3000), Segment(3000, 4000))
    assert vp.split_segments(segments, 1500) == segments          # in a gap
    assert vp.split_segments(segments, 2050) == segments          # first part too short
    assert vp.split_segments(segments, 3950) == segments          # second part too short


def test_settings_defaults_and_round_trip():
    settings = VideoExportSettings(fmt="webm", speed=2.0, rotation=90, flip_h=True,
                                   height=720, fps=30, quality="high", mute=True,
                                   volume=150, fade_in_s=1.5, fade_out_s=2.0)
    assert VideoExportSettings.from_dict(settings.to_dict()) == settings
    assert VideoExportSettings.from_dict(None) == VideoExportSettings()


@pytest.mark.parametrize(("key", "value", "expected"), [
    ("fmt", "avi", "mp4"),
    ("speed", 5.0, 1.0),
    ("speed", True, 1.0),
    ("rotation", 45, 0),
    ("rotation", 90.0, 90),
    ("height", 999, 0),
    ("fps", 7, 0),
    ("quality", "ultra", "medium"),
    ("flip_h", "yes", False),
    ("mute", 1, False),
    ("volume", 500, 200),
    ("volume", -5, 0),
    ("volume", "loud", 100),
    ("fade_in_s", 99.0, 10.0),
    ("fade_out_s", -1, 0.0),
])
def test_settings_from_dict_validates_each_value(key, value, expected):
    assert getattr(VideoExportSettings.from_dict({key: value}), key) == expected


def test_settings_with_changes_validates():
    settings = VideoExportSettings().with_changes(fmt="gif", volume=999)
    assert settings.fmt == "gif" and settings.volume == 200


@pytest.mark.parametrize(("fmt", "mute", "source", "kept", "video", "ext"), [
    ("mp4", False, True, True, True, ".mp4"),
    ("mp4", True, True, False, True, ".mp4"),
    ("mp4", False, False, False, True, ".mp4"),
    ("gif", False, True, False, True, ".gif"),
    ("webm", False, True, True, True, ".webm"),
    ("m4a", False, True, True, False, ".m4a"),
])
def test_settings_audio_video_and_extension(fmt, mute, source, kept, video, ext):
    settings = VideoExportSettings(fmt=fmt, mute=mute)
    assert settings.keeps_audio(source) is kept
    assert settings.has_video is video
    assert settings.extension == ext


@pytest.mark.parametrize(("ms", "duration", "width", "x"), [
    (0, 1000, 101, 0), (1000, 1000, 101, 100), (500, 1000, 101, 50),
    (-50, 1000, 101, 0), (5000, 1000, 101, 100), (10, 0, 101, 0), (10, 1000, 0, 0),
])
def test_ms_to_x(ms, duration, width, x):
    assert vp.ms_to_x(ms, duration, width) == x


@pytest.mark.parametrize(("x", "duration", "width", "ms"), [
    (0, 1000, 101, 0), (100, 1000, 101, 1000), (50, 1000, 101, 500),
    (-20, 1000, 101, 0), (400, 1000, 101, 1000), (5, 0, 101, 0), (5, 1000, 1, 0),
])
def test_x_to_ms(x, duration, width, ms):
    assert vp.x_to_ms(x, duration, width) == ms


@pytest.mark.parametrize(("ms", "text"), [
    (0, "0:00.000"), (61_234, "1:01.234"), (3_723_004, "1:02:03.004"), (-5, "0:00.000"),
])
def test_format_time_ms(ms, text):
    assert vp.format_time_ms(ms) == text
