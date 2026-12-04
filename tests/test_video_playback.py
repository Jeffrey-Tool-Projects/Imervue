"""Tests for the pure playback arithmetic in ``gpu_image_view.video_playback``."""
from __future__ import annotations

import pytest

from Imervue.gpu_image_view.video_playback import (
    DEFAULT_VOLUME,
    PLAYBACK_RATES,
    VideoPlayerPrefs,
    clamp_position,
    clamp_volume,
    format_timecode,
    letterbox_rect,
    player_is_stale,
    position_text,
    seek_target,
    step_rate,
    volume_after_wheel,
)


@pytest.mark.parametrize(("ms", "text"), [
    (0, "0:00"),
    (999, "0:00"),
    (1000, "0:01"),
    (59_999, "0:59"),
    (60_000, "1:00"),
    (3_599_000, "59:59"),
    (3_600_000, "1:00:00"),
    (3_661_000, "1:01:01"),
    (-5000, "0:00"),
])
def test_format_timecode(ms, text):
    assert format_timecode(ms) == text


def test_position_text_joins_both_times():
    assert position_text(61_000, 3_600_000) == "1:01 / 1:00:00"


@pytest.mark.parametrize(("ms", "duration", "expected"), [
    (500, 1000, 500),
    (1000, 1000, 1000),
    (1001, 1000, 1000),
    (-1, 1000, 0),
    (5000, 0, 5000),     # unknown duration: only floored
    (-5, -1, 0),
])
def test_clamp_position(ms, duration, expected):
    assert clamp_position(ms, duration) == expected


def test_seek_target_moves_and_clamps():
    assert seek_target(10_000, 5000, 60_000) == 15_000
    assert seek_target(2000, -5000, 60_000) == 0
    assert seek_target(58_000, 5000, 60_000) == 60_000


@pytest.mark.parametrize(("current", "steps", "expected"), [
    (1.0, 1, 1.25),
    (1.0, -1, 0.75),
    (4.0, 1, 4.0),       # top stays top
    (0.25, -1, 0.25),    # bottom stays bottom
    (1.1, 0, 1.0),       # off-list rate snaps to the nearest offered one
    (1.0, 100, PLAYBACK_RATES[-1]),
    (1.0, -100, PLAYBACK_RATES[0]),
])
def test_step_rate(current, steps, expected):
    assert step_rate(current, steps) == expected


@pytest.mark.parametrize(("value", "expected"), [
    (-0.1, 0.0), (0.0, 0.0), (0.5, 0.5), (1.0, 1.0), (1.01, 1.0),
])
def test_clamp_volume(value, expected):
    assert clamp_volume(value) == expected


def test_volume_after_wheel_steps_per_notch_and_clamps():
    assert volume_after_wheel(0.5, 120) == 0.55
    assert volume_after_wheel(0.5, -240) == 0.4
    assert volume_after_wheel(0.98, 120) == 1.0
    assert volume_after_wheel(0.02, -120) == 0.0
    assert volume_after_wheel(0.5, 0) == 0.5


@pytest.mark.parametrize(("src", "dst", "rect"), [
    ((1920, 1080), (1920, 1080), (0, 0, 1920, 1080)),
    ((1920, 1080), (800, 800), (0, 175, 800, 450)),       # wide: bars top and bottom
    ((1080, 1920), (800, 800), (175, 0, 450, 800)),       # tall: bars left and right
    ((100, 100), (400, 200), (100, 0, 200, 200)),          # upscaled
    ((0, 100), (400, 200), (0, 0, 0, 0)),
    ((100, 100), (0, 200), (0, 0, 0, 0)),
    ((10_000, 1), (100, 100), (0, 49, 100, 1)),            # never thinner than a pixel
])
def test_letterbox_rect(src, dst, rect):
    assert letterbox_rect(src, dst) == rect


@pytest.mark.parametrize(("player", "shown", "grid", "has_image", "loading", "stale"), [
    (None, "a.mp4", False, True, False, False),        # nothing playing
    ("a.mp4", "a.mp4", False, True, False, False),     # still shown
    ("a.mp4", "a.mp4", False, False, True, False),     # poster still loading
    ("a.mp4", "b.jpg", False, True, False, True),      # moved on
    ("a.mp4", None, True, False, False, True),         # back on the wall
    ("a.mp4", "a.mp4", True, False, False, True),      # last image deleted
    ("a.mp4", "a.mp4", True, False, True, False),      # opening from the wall
    ("a.mp4", "a.mp4", True, True, False, False),
])
def test_player_is_stale(player, shown, grid, has_image, loading, stale):
    assert player_is_stale(player, shown, grid_mode=grid,
                           has_image=has_image, loading=loading) is stale


def test_prefs_round_trip():
    prefs = VideoPlayerPrefs(volume=0.3, muted=True, loop=False)
    assert VideoPlayerPrefs.from_dict(prefs.to_dict()) == prefs


def test_prefs_defaults():
    assert VideoPlayerPrefs() == VideoPlayerPrefs(DEFAULT_VOLUME, False, True)


@pytest.mark.parametrize("data", [None, [], "x", 3])
def test_prefs_from_non_dict_is_default(data):
    assert VideoPlayerPrefs.from_dict(data) == VideoPlayerPrefs()


def test_prefs_from_empty_dict_is_default():
    assert VideoPlayerPrefs.from_dict({}) == VideoPlayerPrefs()


@pytest.mark.parametrize(("data", "expected"), [
    ({"volume": "loud"}, VideoPlayerPrefs()),
    ({"volume": True}, VideoPlayerPrefs()),                # a bool is not a volume
    ({"volume": 7}, VideoPlayerPrefs(volume=1.0)),
    ({"volume": -1}, VideoPlayerPrefs(volume=0.0)),
    ({"volume": 0}, VideoPlayerPrefs(volume=0.0)),
    ({"muted": "yes"}, VideoPlayerPrefs()),
    ({"loop": 0}, VideoPlayerPrefs()),
    ({"muted": True, "loop": False}, VideoPlayerPrefs(muted=True, loop=False)),
])
def test_prefs_from_malformed_values(data, expected):
    assert VideoPlayerPrefs.from_dict(data) == expected
