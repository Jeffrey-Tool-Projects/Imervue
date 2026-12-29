"""Which moments a time-lapse video shows, how large, and how it is encoded."""
from __future__ import annotations

import io
import tracemalloc
from concurrent.futures import CancelledError

import numpy as np
import pytest
from PIL import Image

from Imervue.paint import timelapse_video as tv
from Imervue.paint.timelapse_store import BrushMark, TimelapseStore
from Imervue.paint.timelapse_video import (
    PACE_EVEN,
    PACE_PAINTED,
    FrameMaker,
    TimelapseSettings,
    entry_shares,
    estimated_bytes,
    plan_stops,
)

_SIZE = (40, 20)
_RED, _WHITE = (200, 0, 0), (255, 255, 255)


@pytest.fixture
def store(tmp_path):
    """A white canvas that turns red from the left in four steps of ten pixels."""
    recording = TimelapseStore(str(tmp_path))
    recording.append(np.full((20, 40, 4), 255, dtype=np.uint8), (0, 0), _SIZE)
    for step in range(4):
        recording.append(np.full((20, 10, 4), (*_RED, 255), dtype=np.uint8), (step * 10, 0),
                         _SIZE, length=10, brush=BrushMark(step * 10 + 5, 10, 4))
    return recording


def _picture(data: bytes, size: tuple[int, int] = _SIZE) -> np.ndarray:
    return np.frombuffer(data, dtype=np.uint8).reshape(size[1], size[0], 3)


# --- planning ----------------------------------------------------------------------

def test_the_drawing_advances_by_length_not_by_entry():
    stops = plan_stops([0, 1, 1, 1, 1, 96], 11).tolist()
    assert stops[0] == 1 and stops[-1] == 6
    assert stops[1:-1] == [5] * 9           # the four short ones share the first tenth


def test_even_steps_give_even_progress():
    assert plan_stops([0, 10, 10, 10, 10], 5).tolist() == [1, 2, 3, 4, 5]


@pytest.mark.parametrize(("lengths", "frames", "expected"), [
    ([], 5, []),
    ([0], 3, [1, 1, 1]),
    ([0, 0, 0], 2, [3, 3]),                 # nothing was measured: show what there is
    ([0, 5], 1, [2]),                       # a single frame is the finished picture
    ([0, 5], 0, [2]),
])
def test_planning_edges(lengths, frames, expected):
    assert plan_stops(lengths, frames).tolist() == expected


def test_the_plan_never_goes_back():
    rng = np.random.default_rng(3)
    stops = plan_stops(rng.uniform(0, 50, 5000).tolist(), 700).tolist()
    assert len(stops) == 700 and stops == sorted(stops) and stops[-1] == 5000


@pytest.fixture
def uneven(tmp_path):
    """Four equal strokes: three in the first second, the last one three seconds long."""
    recording = TimelapseStore(str(tmp_path))
    recording.append(np.full((20, 40, 4), 255, dtype=np.uint8), (0, 0), _SIZE)
    for step, at in enumerate((0.25, 0.5, 1.0, 4.0)):
        recording.append(np.full((20, 10, 4), (*_RED, 255), dtype=np.uint8), (step * 10, 0),
                         _SIZE, length=10, at=at)
    return recording


def test_the_even_pace_counts_the_length_and_the_painted_one_the_time(uneven):
    assert entry_shares(uneven.changes, PACE_EVEN) == [0, 10, 10, 10, 10]
    assert entry_shares(uneven.changes, PACE_PAINTED) == pytest.approx([0, 0.25, 0.25, 0.5, 3.0])


@pytest.mark.parametrize("pace", [PACE_EVEN, PACE_PAINTED])
def test_nothing_recorded_has_no_shares(pace):
    assert entry_shares([], pace) == []


def test_quick_strokes_stay_quick_and_slow_ones_slow(uneven):
    """At 1x and 4 frames a second, every frame shows the canvas as it was at that moment."""
    settings = TimelapseSettings(length_s=4.0, hold_s=0.0, fps=4, side=0, pace=PACE_PAINTED)
    red = [int((_picture(frame)[0, :, 1] == 0).sum())
           for frame in tv.video_frames(uneven, settings)]
    moments = np.linspace(0, 4, 16)
    assert red == [10 * sum(at <= moment for at in (0.25, 0.5, 1.0, 4.0)) for moment in moments]
    even = TimelapseSettings(length_s=4.0, hold_s=0.0, fps=4, side=0)
    halfway = list(tv.video_frames(uneven, even))[8]
    assert (_picture(halfway)[0, :, 1] == 0).sum() == 20


# --- sizes and settings -----------------------------------------------------------

@pytest.mark.parametrize(("canvas", "side", "expected"), [
    ((3840, 2292), 1920, (1920, 1146)),
    ((800, 600), 1920, (800, 600)),         # never enlarged
    ((801, 601), 0, (800, 600)),            # even sizes for the encoders
    ((1000, 2000), 960, (480, 960)),
    ((3000, 1), 640, (640, 2)),
])
def test_output_size(canvas, side, expected):
    assert tv.output_size(canvas, side) == expected


def test_settings_survive_a_round_trip():
    settings = TimelapseSettings(fmt="gif", length_s=12.5, hold_s=0.0, fps=25, side=640,
                                 quality="low", show_brush=True, pace=PACE_PAINTED)
    assert TimelapseSettings.from_dict(settings.to_dict()) == settings


def test_a_video_may_take_many_hours():
    settings = TimelapseSettings.from_dict({"length_s": 30 * 3600.0, "fps": 60})
    assert settings.length_s == 30 * 3600
    stops = plan_stops([0.0, 3600.0, 3600.0], 2 * 3600 * 60)
    assert stops.nbytes < 2_000_000 and (stops[0], stops[-1]) == (1, 3)


def test_a_long_export_starts_without_allocating_the_whole_timeline(store):
    settings = TimelapseSettings(length_s=3600, fps=60)
    next(tv.video_frames(store, TimelapseSettings()))
    frames = tv.video_frames(store, settings)
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        assert (_picture(next(frames)) == _WHITE).all()
        retained = tracemalloc.get_traced_memory()[0] - before
        assert retained < 512 * 1024
    finally:
        frames.close()
        if not tracing:
            tracemalloc.stop()


@pytest.mark.parametrize("pace", [PACE_EVEN, PACE_PAINTED])
def test_a_long_export_keeps_the_same_pace_across_batches(uneven, pace):
    settings = TimelapseSettings(length_s=1000, fps=30, hold_s=0, pace=pace)
    times = (1, 2, 3, 4) if pace == PACE_EVEN else (0.25, 0.5, 1, 4)
    moments = np.linspace(0, 4, settings.frames)
    expected = np.searchsorted(times, moments, side="right") * 10
    red = [int((_picture(frame)[0, :, 1] == 0).sum())
           for frame in tv.video_frames(uneven, settings)]
    np.testing.assert_array_equal(red, expected)


# --- how large it will be -----------------------------------------------------------

def test_longer_larger_and_better_videos_are_expected_to_need_more(store):
    store.finish()
    small = TimelapseSettings(length_s=10, side=0, quality="low")
    sizes = [estimated_bytes(store, settings) for settings in (
        small, TimelapseSettings(length_s=10, side=0), TimelapseSettings(length_s=3600, side=0))]
    assert 0 < sizes[0] < sizes[1] < sizes[2] / 100


@pytest.mark.parametrize("fmt", tv.FORMATS)
def test_a_smaller_video_is_expected_to_need_less(tmp_path, fmt):
    recording = TimelapseStore(str(tmp_path))
    recording.append(np.full((1000, 2000, 4), 200, dtype=np.uint8), (0, 0), (2000, 1000))
    recording.append(np.full((400, 400, 4), 90, dtype=np.uint8), (0, 0), (2000, 1000), length=5)
    recording.finish()
    whole, reduced = (estimated_bytes(recording, TimelapseSettings(
        fmt=fmt, side=side, fps=tv.rates_for(fmt)[0], length_s=1, hold_s=0)) for side in (0, 640))
    assert 0 < reduced < whole / 5


def test_a_gif_needs_space_even_for_frames_with_no_new_drawing(store):
    store.finish()
    short, long = (estimated_bytes(store, TimelapseSettings(fmt="gif", fps=15, length_s=length))
                   for length in (10, 1000))
    assert long - short >= (1000 - 10) * 15 * 20


def test_a_new_change_counts_even_after_an_earlier_estimate(store):
    settings = TimelapseSettings()
    first = estimated_bytes(store, settings)
    store.append(np.full((20, 40, 4), 255, dtype=np.uint8), (0, 0), _SIZE)
    assert estimated_bytes(store, settings) > first


@pytest.mark.parametrize("stored", [{}, {"pace": "sideways"}, {"pace": None}, {"pace": ["even"]}])
def test_an_unknown_pace_is_the_even_one(stored):
    assert TimelapseSettings.from_dict(stored).pace == PACE_EVEN


@pytest.mark.parametrize("data", [
    None, [], "mp4", {"fmt": "avi", "length_s": "x", "hold_s": True, "fps": 7, "side": 1,
                      "quality": 3, "show_brush": 1, "extra": 2},
    {"length_s": float("nan")},
])
def test_unusable_settings_take_their_defaults(data):
    assert TimelapseSettings.from_dict(data) == TimelapseSettings()


def test_lengths_are_kept_in_range():
    read = TimelapseSettings.from_dict({"length_s": 0, "hold_s": 1e9})
    assert read.length_s == tv.MIN_LENGTH_S and read.hold_s == tv.MAX_HOLD_S


def test_a_rate_the_format_lacks_is_replaced():
    assert TimelapseSettings.from_dict({"fmt": "gif", "fps": 60}).fps == 15


def test_frame_counts_include_the_hold():
    settings = TimelapseSettings(length_s=10, hold_s=2.5, fps=24)
    assert (settings.drawing_frames, settings.frames) == (240, 300)


@pytest.mark.parametrize(("painting", "expected"), [(2, 5), (12.4, 12), (4000, 30)])
def test_the_suggested_length(painting, expected):
    assert tv.default_length(painting) == expected


# --- frames ------------------------------------------------------------------------

def test_the_frames_show_the_drawing_and_hold_its_end(store):
    settings = TimelapseSettings(length_s=1, hold_s=1, fps=5, side=0)
    frames = [_picture(data) for data in tv.video_frames(store, settings)]
    assert len(frames) == settings.frames == 10
    red = [int((frame[10, :, 1] == 0).sum()) for frame in frames]
    assert red == [0, 10, 20, 30, 40] + [40] * 5


def test_the_brush_is_shown_while_painting_only(store):
    settings = TimelapseSettings(length_s=1, hold_s=1, fps=5, side=0, show_brush=True)
    frames = [_picture(data) for data in tv.video_frames(store, settings)]
    assert (frames[1] == 0).all(axis=2).any()            # the black ring
    assert not (frames[-1] == 0).all(axis=2).any()


def test_an_empty_recording_has_no_frames(tmp_path):
    empty = TimelapseStore(str(tmp_path))
    assert list(tv.video_frames(empty, TimelapseSettings())) == []
    assert tv.make_preview(empty, TimelapseSettings()) is None


@pytest.mark.parametrize("pace", [PACE_EVEN, PACE_PAINTED])
@pytest.mark.parametrize("hold", [0, 1.25])
def test_preview_samples_are_the_exported_moments(uneven, pace, hold):
    settings = TimelapseSettings(length_s=7, fps=24, hold_s=hold, pace=pace)
    frames = list(tv.video_frames(uneven, settings))
    clip = tv.make_preview(uneven, settings)
    assert clip.size == _SIZE
    assert clip.positions[0] == 0 and settings.drawing_frames - 1 in clip.positions
    assert clip.positions == tuple(sorted(set(clip.positions)))
    for pos in clip.positions:
        assert clip.frame_at(pos) == frames[pos]
    assert clip.frame_at(settings.frames - 1) == frames[-1]
    assert clip.frame_at(-1) == frames[0]
    assert clip.frame_at(clip.positions[1] - 1) == frames[0]


def test_a_short_preview_keeps_each_stroke_and_clears_the_brush_on_hold(store):
    settings = TimelapseSettings(length_s=1, fps=10, fmt="gif", hold_s=1, show_brush=True)
    clip = tv.make_preview(store, settings)
    assert clip.positions == tuple(range(11))
    assert clip.frame_at(9) != clip.frame_at(10)
    assert [clip.frame_at(i) for i in range(20)] == list(tv.video_frames(store, settings))


def test_preview_size_and_work_are_bounded_even_for_a_hundred_hours(tmp_path):
    recording = TimelapseStore(str(tmp_path))
    canvas = np.full((504, 1008, 4), 255, dtype=np.uint8)
    recording.append(canvas, (0, 0), (1008, 504))
    recording.append(np.full((10, 10, 4), (0, 0, 0, 255), dtype=np.uint8),
                     (10, 10), (1008, 504), length=1)
    settings = TimelapseSettings(length_s=tv.MAX_LENGTH_S, fps=60, side=640)
    clip = tv.make_preview(recording, settings)
    assert clip.size == (384, 192)
    assert len(clip.positions) == 61 and clip.positions[-1] == 21_600_000
    assert len(clip.frame_at(0)) == 384 * 192 * 3
    assert clip.frame_at(0) != clip.frame_at(settings.frames - 1)


def test_a_preview_can_be_cancelled_before_replaying_the_first_patch(store):
    with pytest.raises(CancelledError):
        tv.make_preview(store, TimelapseSettings(), cancelled=lambda: True)


def test_preview_reports_samples_ready_including_the_final_hold(store):
    ready = []
    clip = tv.make_preview(store, TimelapseSettings(),
                           progress=lambda done, total: ready.append((done, total)))
    assert ready == [(i, 61) for i in range(1, 62)]
    assert ready[-1][0] == len(clip.frames)


def test_a_canvas_of_another_shape_is_centred_on_white():
    maker = FrameMaker((40, 20), (40, 20))
    tall = np.zeros((20, 10, 3), dtype=np.uint8)
    frame = _picture(maker.frame(tall))
    assert tuple(frame[10, 5]) == _WHITE and tuple(frame[10, 20]) == (0, 0, 0)
    assert int((frame[10, :, 0] == 0).sum()) == 10


def test_making_a_frame_leaves_the_canvas_alone():
    canvas = np.full((20, 40, 3), 255, dtype=np.uint8)
    FrameMaker((40, 20), (40, 20)).frame(canvas, BrushMark(20, 10, 5))
    assert (canvas == 255).all()


# --- encoding ----------------------------------------------------------------------

def test_the_palette_has_the_colours_and_one_transparent_entry(store):
    with Image.open(io.BytesIO(tv.gif_palette(store))) as palette:
        table = np.asarray(palette.convert("RGBA")).reshape(-1, 4)
    assert table.shape == (256, 4)
    opaque = {tuple(int(v) for v in row[:3]) for row in table if row[3] == 255}
    assert _RED in opaque and _WHITE in opaque
    assert [int(alpha) for alpha in table[:, 3]].count(0) == 1


@pytest.mark.parametrize(("fmt", "codec", "muxer"), [
    ("mp4", "libx264", "mp4"), ("webm", "libvpx-vp9", "webm")])
def test_video_commands(fmt, codec, muxer):
    command = tv.encode_command("ff", "out.part", (640, 360), TimelapseSettings(fmt=fmt, fps=24))
    assert command[0] == "ff" and command[-3:] == ["-f", muxer, "out.part"]
    assert command[command.index("-video_size") + 1] == "640x360"
    assert command[command.index("-framerate") + 1] == "24"
    assert codec in command and "bt709" in command[command.index("-vf") + 1]


def test_the_gif_command_uses_the_palette():
    command = tv.encode_command("ff", "out.part", (64, 36), TimelapseSettings(fmt="gif", fps=15),
                                "colours.png")
    assert command.count("-i") == 2 and "colours.png" in command
    assert "paletteuse" in command[command.index("-filter_complex") + 1]
