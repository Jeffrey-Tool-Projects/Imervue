"""Preview coverage on the finished timeline and exact cuts in the source."""
from dataclasses import replace

import pytest

from Imervue.video_edit.ffmpeg_command import VideoEditError
from Imervue.video_edit.preview_plan import output_timeline, preview_plan
from Imervue.video_edit.project import (
    FORMAT_GIF,
    FORMAT_M4A,
    FORMAT_MP4,
    FORMAT_WEBM,
    Segment,
    VideoExportSettings,
)


def test_whole_edit_keeps_cuts_and_effects_without_changing_export():
    cuts = (Segment(5_000, 55_000), Segment(0, 30_000))
    settings = VideoExportSettings(fmt=FORMAT_WEBM, quality="high", speed=1.25, rotation=90,
                                   flip_h=True, flip_v=True, height=1080, fps=24, volume=145,
                                   fade_in_s=2, fade_out_s=3)
    original = settings.to_dict()
    plan = preview_plan(cuts, settings)
    assert plan.segments == cuts
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (0, 64_000, 64_000)
    assert plan.settings == replace(settings, fmt=FORMAT_MP4, height=480, quality="low")
    assert settings.to_dict() == original


@pytest.mark.parametrize("duration", [100, 29_999, 30_000])
def test_short_edit_includes_both_fades(duration):
    cuts = (Segment(0, duration),)
    plan = preview_plan(cuts, VideoExportSettings(fade_in_s=1, fade_out_s=2), at_ms=0)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (0, duration, duration)
    assert plan.segments == cuts
    assert (plan.settings.fade_in_s, plan.settings.fade_out_s) == (1, 2)


@pytest.mark.parametrize(("at", "start", "end", "fade_in", "fade_out"), [
    (-1, 0, 30_000, 2, 0),
    (15_000, 0, 30_000, 2, 0),
    (16_999, 0, 31_999, 2, 0),
    (17_000, 2_000, 32_000, 0, 0),
    (30_000, 15_000, 45_000, 0, 0),
    (42_000, 27_000, 57_000, 0, 0),
    (42_001, 27_001, 60_000, 0, 3),
    (59_999, 30_000, 60_000, 0, 3),
    (75_000, 30_000, 60_000, 0, 3),
])
def test_window_slides_inside_the_edit_and_extends_only_into_active_fades(
        at, start, end, fade_in, fade_out):
    settings = VideoExportSettings(speed=2, fade_in_s=2, fade_out_s=3)
    plan = preview_plan((Segment(1000, 121_000),), settings, at_ms=at)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (start, end, 60_000)
    assert plan.segments == (Segment(1000 + start * 2, 1000 + end * 2),)
    assert (plan.settings.fade_in_s, plan.settings.fade_out_s) == (fade_in, fade_out)


def test_both_edges_can_intersect_a_fade():
    settings = VideoExportSettings(fade_in_s=6, fade_out_s=6)
    plan = preview_plan((Segment(0, 40_000),), settings, at_ms=20_000)
    assert (plan.start_ms, plan.end_ms) == (0, 40_000)
    assert (plan.settings.fade_in_s, plan.settings.fade_out_s) == (6, 6)


def test_fades_that_end_exactly_on_a_cut_do_not_extend_the_window():
    settings = VideoExportSettings(fade_in_s=2.007, fade_out_s=2.007)
    plan = preview_plan((Segment(0, 34_014),), settings, at_ms=17_007)
    assert plan.segments == (Segment(2007, 32_007),)
    assert (plan.settings.fade_in_s, plan.settings.fade_out_s) == (0, 0)


def test_reordered_overlapping_and_repeated_cuts_keep_one_ms_edges():
    repeated = Segment(4000, 14_000)
    cuts = (Segment(50_000, 60_001), repeated, repeated, Segment(0, 9998), Segment(100, 20_000))
    plan = preview_plan(cuts, VideoExportSettings(), at_ms=25_000)
    assert plan.segments == (Segment(60_000, 60_001), repeated, repeated,
                             Segment(0, 9998), Segment(100, 101))


def test_fractional_speed_never_accumulates_rounded_cut_lengths():
    first_20_seconds = (Segment(0, 100),) * 150
    cuts = first_20_seconds + (Segment(5000, 27_500), Segment(0, 1000))
    plan = preview_plan(cuts, VideoExportSettings(speed=0.75), at_ms=35_000)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (20_000, 50_000, 51_333)
    assert plan.segments == (Segment(5000, 27_500),)


def test_rounding_the_output_duration_does_not_drop_the_last_source_ms():
    plan = preview_plan((Segment(0, 180_001),), VideoExportSettings(speed=3), at_ms=60_000)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (30_000, 60_000, 60_000)
    assert plan.segments[-1].end_ms == 180_001


def test_last_window_has_exact_length_when_duration_rounds_down():
    plan = preview_plan((Segment(0, 80_001),), VideoExportSettings(speed=2), at_ms=40_000)
    assert plan.segments == (Segment(20_001, 80_001),)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (10_000, 40_000, 40_000)


def test_short_repeated_segments_land_in_the_right_place_at_fractional_speed():
    cut = Segment(500, 601)
    plan = preview_plan((cut,) * 750, VideoExportSettings(speed=1.5), at_ms=25_000)
    assert (plan.start_ms, plan.end_ms, plan.total_ms) == (10_000, 40_000, 50_500)
    assert plan.segments == (Segment(552, 601),) + (cut,) * 445 + (Segment(500, 506),)


def test_output_timeline_uses_the_same_cumulative_rounding_as_the_preview():
    source = (Segment(4000, 4101), Segment(2200, 2301), Segment(4000, 4101))
    assert output_timeline(source, 1.5) == (Segment(0, 67), Segment(67, 135), Segment(135, 202))


@pytest.mark.parametrize(("fps", "expected"), [(0, 15), (12, 12)])
def test_gif_keeps_cadence_and_silence_in_mp4(fps, expected):
    plan = preview_plan((Segment(0, 1000),), VideoExportSettings(fmt=FORMAT_GIF, fps=fps))
    assert (plan.settings.fmt, plan.settings.fps, plan.settings.mute) == (FORMAT_MP4, expected, True)


@pytest.mark.parametrize(("height", "expected"), [(0, 480), (360, 360), (480, 480), (720, 480)])
def test_muted_video_preserves_source_rate_and_caps_height(height, expected):
    settings = VideoExportSettings(height=height, mute=True)
    plan = preview_plan((Segment(0, 1000),), settings)
    assert plan.settings == replace(settings, quality="low", height=expected)


def test_audio_only_preview_keeps_volume_speed_and_audio_format():
    settings = VideoExportSettings(fmt=FORMAT_M4A, volume=75, speed=0.5)
    plan = preview_plan((Segment(0, 20_000),), settings, at_ms=0)
    assert plan.settings == replace(settings, quality="low")
    assert plan.segments == (Segment(0, 15_000),)


def test_empty_edit_cannot_be_previewed():
    with pytest.raises(VideoEditError):
        preview_plan((), VideoExportSettings())


def test_nonpositive_speed_cannot_be_previewed():
    with pytest.raises(VideoEditError):
        preview_plan((Segment(0, 1000),), VideoExportSettings(speed=0))
