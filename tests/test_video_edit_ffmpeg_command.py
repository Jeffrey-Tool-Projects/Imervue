"""Tests for the Video Edit ffmpeg command lines (``video_edit.ffmpeg_command``).

Most are pure string checks; the last ones run the real ffmpeg on a generated
clip, because only ffmpeg can say whether a filter graph is valid.
"""
from __future__ import annotations

import re
import subprocess  # nosec B404  # the bundled ffmpeg, fixed argv

import pytest

from Imervue.video_edit import ffmpeg_command as fc
from Imervue.video_edit.ffmpeg_command import ProbeResult, VideoEditError
from Imervue.video_edit.project import Segment, VideoExportSettings

_PROBE_TEXT = """Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'clip.mp4':
  Duration: 00:01:02.50, start: 0.000000, bitrate: 121 kb/s
  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(progressive), 1920x1080 [SAR 1:1 DAR 16:9], 41 kb/s, 29.97 fps, 29.97 tbr, 12800 tbn (default)
  Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 44100 Hz, mono, fltp, 69 kb/s (default)
At least one output file must be specified
"""
_AV = ProbeResult(3000, 160, 120, 25.0, has_video=True, has_audio=True)
_SILENT = ProbeResult(3000, 160, 120, 25.0, has_video=True, has_audio=False)
_SOUND_ONLY = ProbeResult(3000, 0, 0, 0.0, has_video=False, has_audio=True)


def test_parse_probe_reads_length_size_rate_and_streams():
    probe = fc.parse_probe(_PROBE_TEXT)
    assert probe == ProbeResult(62500, 1920, 1080, 29.97, has_video=True, has_audio=True)
    assert probe.source_state is None


@pytest.mark.parametrize(("rates", "expected"), [
    ("5.1 fps, 25 tbr", 25),
    ("23.98 fps, 29.97 tbr", 29.97),
    ("0 fps, 60 tbr", 60),
    ("29.97 fps, 24 tbr", 29.97),
    ("25 tbr", 25),
    ("0.5 tbr", 0.5),
    ("25 fps, 120 tbr", 120),
    ("25 fps, 120.01 tbr", 25),
    ("240 fps, 1k tbr", 240),
    ("15.2 fps, 90000 tbr", 15.2),
    ("90000 fps, 90000 tbr", 0),
    ("0 tbr", 0),
    ("1k tbr", 0),
    ("90000 tbr", 0),
    ("120000025 tbr", 0),
    ("25 tbn", 0),
])
def test_parse_probe_uses_a_plausible_nominal_rate_to_keep_motion(rates, expected):
    text = f"  Stream #0:0: Video: h264, yuv420p, 96x64, {rates}"
    assert fc.parse_probe(text).fps == expected


def test_parse_probe_of_unreadable_output_has_no_streams():
    probe = fc.parse_probe("clip.mp4: Invalid data found when processing input")
    assert probe == ProbeResult(0, 0, 0, 0.0, has_video=False, has_audio=False)


def test_parse_probe_audio_only():
    text = ("  Duration: 00:00:05.00, start: 0.0\n"
            "  Stream #0:0: Audio: mp3, 44100 Hz, stereo, fltp, 128 kb/s\n")
    probe = fc.parse_probe(text)
    assert probe.duration_ms == 5000 and probe.has_audio and not probe.has_video


def test_probe_command():
    assert fc.probe_command("ff", "in.mp4") == ["ff", "-hide_banner", "-nostdin", "-i", "in.mp4"]


@pytest.mark.parametrize(("speed", "chain"), [
    (1.0, ["atempo=1"]),
    (1.5, ["atempo=1.5"]),
    (0.5, ["atempo=0.5"]),
    (0.25, ["atempo=0.5", "atempo=0.5"]),
    (3.0, ["atempo=2", "atempo=1.5"]),
    (4.0, ["atempo=2", "atempo=2"]),
])
def test_atempo_chain_stays_in_range(speed, chain):
    assert fc.atempo_chain(speed) == chain


@pytest.mark.parametrize("speed", [0, -1.0])
def test_atempo_chain_refuses_a_non_positive_speed(speed):
    with pytest.raises(VideoEditError):
        fc.atempo_chain(speed)


def test_output_duration_follows_speed():
    segments = (Segment(0, 1000), Segment(2000, 3000))
    assert fc.output_duration_s(segments, 1.0) == pytest.approx(2.0)
    assert fc.output_duration_s(segments, 2.0) == pytest.approx(1.0)


def test_video_filters_in_order():
    settings = VideoExportSettings(speed=2.0, rotation=90, flip_h=True, flip_v=True,
                                   height=720, fps=30, fade_in_s=1.0, fade_out_s=1.0)
    assert fc.video_filters(settings, 10.0) == [
        "setpts=PTS/2", "transpose=1", "hflip", "vflip",
        "scale=-2:'trunc(min(720,ih)/2)*2':flags=lanczos", "fps=30",
        "fade=t=in:st=0:d=1.000", "fade=t=out:st=9.000:d=1.000",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2", "format=yuv420p",
    ]


@pytest.mark.parametrize(("rotation", "filters"), [
    (180, ["hflip", "vflip"]), (270, ["transpose=2"]), (0, []),
])
def test_rotations(rotation, filters):
    settings = VideoExportSettings(fmt="gif", rotation=rotation)
    assert fc.video_filters(settings, 5.0)[:len(filters)] == filters


def test_gif_defaults_to_fifteen_fps_and_no_pixel_format():
    assert fc.video_filters(VideoExportSettings(fmt="gif"), 5.0) == ["fps=15"]


def test_fades_are_capped_at_half_the_length():
    settings = VideoExportSettings(fmt="gif", fade_in_s=5.0, fade_out_s=5.0, fps=10)
    assert fc.video_filters(settings, 2.0) == [
        "fps=10", "fade=t=in:st=0:d=1.000", "fade=t=out:st=1.000:d=1.000"]


def test_audio_filters():
    settings = VideoExportSettings(speed=0.25, volume=150, fade_out_s=1.0)
    assert fc.audio_filters(settings, 4.0) == [
        "atempo=0.5", "atempo=0.5", "volume=1.5", "afade=t=out:st=3.000:d=1.000"]
    assert fc.audio_filters(VideoExportSettings(), 4.0) == []


def test_one_segment_graph_times_the_picture_once_without_splitting():
    settings = VideoExportSettings(speed=2.0)
    graph, maps = fc.build_filter_graph((Segment(500, 1500),), settings, True, source_fps=25.0)
    assert "split" not in graph and "concat=n=1:v=1" not in graph
    assert "[0:v]trim=end=1.500" in graph and "trim=end_frame=13[vcat]" in graph
    assert graph.count("fps=") == 1 and "setpts=(PTS-500000)/2,fps=25:start_time=0" in graph
    assert "setpts=PTS/2" not in graph
    assert "[aligned]atrim=start=0.500:end=1.500,asetpts=PTS-0.500/TB[a0]" in graph
    assert maps == ["[vout]", "[aout]"]


def test_unknown_frame_rate_keeps_the_paired_join_in_order():
    segments = (Segment(2000, 3000), Segment(0, 500))
    graph, _ = fc.build_filter_graph(segments, VideoExportSettings(), True)
    assert "[0:v]split=2[vin0][vin1]" in graph
    assert "[aligned]asplit=2[ain0][ain1]" in graph
    assert "[vin0]trim=start=2.000:end=3.000" in graph
    assert "[v0][a0][v1][a1]concat=n=2:v=1:a=1[vcat][acat]" in graph
    assert "[vcat]pad=" in graph and "[acat]anull[aout]" in graph


@pytest.mark.parametrize(("fmt", "fps", "rate", "counts"), [
    ("mp4", 0, 29.97, [2, 5]), ("mp4", 30, 30, [2, 6]),
    ("gif", 0, 15, [1, 3]), ("gif", 12, 12, [1, 2]),
])
def test_video_cuts_round_scaled_boundaries_at_the_output_rate(fmt, fps, rate, counts):
    cuts = (Segment(0, 125), Segment(500, 875))
    settings = VideoExportSettings(fmt=fmt, fps=fps, speed=2.0, height=240, fade_out_s=0.1)
    graph, _ = fc.build_filter_graph(cuts, settings, True, source_fps=29.97)
    assert graph.count(f"/2,fps={rate}:start_time=0:eof_action=pass") == 2
    assert [int(n) for n in re.findall(r"trim=end_frame=(\d+)", graph)] == counts
    assert f"setpts=N/({rate}*TB),fps={rate}[vcat]" in graph
    joined = graph.split("[vcat]", 2)[-1]
    assert "fps=" not in joined and "setpts=" not in joined
    assert joined.index("scale=") < joined.index("fade=t=out:st=0.150:d=0.100")


def test_fractional_rate_rounds_an_exact_half_frame_up():
    cuts = (Segment(0, 125), Segment(500, 3500))
    settings = VideoExportSettings(speed=0.5)
    graph, _ = fc.build_filter_graph(cuts, settings, False, source_fps=9.2)
    # 3.125 s at half speed is 57.5 frames. The first cut takes two.
    assert [int(n) for n in re.findall(r"trim=end_frame=(\d+)", graph)] == [2, 56]
    assert fc.expected_frame_count(cuts, settings, 9.2) == 58


@pytest.mark.parametrize(("settings", "source_fps", "expected"), [
    (VideoExportSettings(), 25, 55),
    (VideoExportSettings(fmt="gif"), 0, 33),
    (VideoExportSettings(fps=30, speed=2), 0, 33),
    (VideoExportSettings(), 0, None),
    (VideoExportSettings(fmt="m4a"), 25, None),
])
def test_expected_frame_count_follows_the_output_rate(settings, source_fps, expected):
    cuts = (Segment(100, 1100), Segment(26_000, 27_200))
    assert fc.expected_frame_count(cuts, settings, source_fps) == expected


def test_empty_and_subframe_selections_have_distinct_frame_counts():
    settings = VideoExportSettings(speed=4)
    assert fc.expected_frame_count((), settings, 1) is None
    assert fc.expected_frame_count((Segment(0, 100), Segment(100, 200)), settings, 1) == 1


@pytest.mark.parametrize(("count", "fps"), [(4, 10.0), (2, 1.0)])
def test_cuts_rounded_to_zero_frames_still_contribute_their_audio(count, fps):
    cuts = (Segment(0, 100),) * count
    graph, _ = fc.build_filter_graph(cuts, VideoExportSettings(speed=4.0), True, source_fps=fps)
    assert graph.count("nullsink") == count - 1
    assert "[v1]concat=n=1:v=1:a=0" in graph
    assert f"concat=n={count}:v=0:a=1" in graph


def test_silent_source_or_muted_maps_picture_only():
    _, maps = fc.build_filter_graph((Segment(0, 1000),), VideoExportSettings(), False)
    assert maps == ["[vout]"]
    _, maps = fc.build_filter_graph((Segment(0, 1000),), VideoExportSettings(mute=True), True)
    assert maps == ["[vout]"]


def test_gif_graph_builds_a_palette():
    graph, maps = fc.build_filter_graph((Segment(0, 1000),), VideoExportSettings(fmt="gif"), True)
    assert "palettegen" in graph and "paletteuse" in graph and "[0:a]" not in graph
    assert maps == ["[vout]"]


def test_audio_only_graph_has_no_picture():
    graph, maps = fc.build_filter_graph((Segment(0, 1000),), VideoExportSettings(fmt="m4a"), True)
    assert "[0:v]" not in graph and maps == ["[aout]"]


@pytest.mark.parametrize(("settings", "has_audio", "expected"), [
    (VideoExportSettings(quality="high"), True,
     ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-b:a", "256k",
      "-movflags", "+faststart"]),
    (VideoExportSettings(quality="low"), False,
     ["-c:v", "libx264", "-preset", "medium", "-crf", "28", "-movflags", "+faststart"]),
    (VideoExportSettings(fmt="webm"), True,
     ["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1", "-crf", "32",
      "-c:a", "libopus", "-b:a", "192k"]),
    (VideoExportSettings(fmt="webm", mute=True), True,
     ["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1", "-crf", "32"]),
    (VideoExportSettings(fmt="gif"), True, ["-loop", "0"]),
    (VideoExportSettings(fmt="m4a", quality="low"), True, ["-c:a", "aac", "-b:a", "128k"]),
])
def test_encoder_args(settings, has_audio, expected):
    assert fc.encoder_args(settings, has_audio) == expected


@pytest.mark.parametrize(("segments", "settings", "probe", "message"), [
    ((), VideoExportSettings(), _AV, "no segments"),
    ((Segment(0, 1000),), VideoExportSettings(), _SOUND_ONLY, "no picture"),
    ((Segment(0, 1000),), VideoExportSettings(fmt="m4a"), _SILENT, "audio-only"),
    ((Segment(0, 1000),), VideoExportSettings(fmt="m4a", mute=True), _AV, "audio-only"),
])
def test_check_exportable_refuses(segments, settings, probe, message):
    with pytest.raises(VideoEditError, match=message):
        fc.check_exportable(segments, settings, probe)


def test_audio_only_from_a_sound_file_is_allowed():
    fc.check_exportable((Segment(0, 1000),), VideoExportSettings(fmt="m4a"), _SOUND_ONLY)


def test_export_command_shape():
    command = fc.export_command("ff", "in.mp4", "out.m4a", (Segment(0, 1000),),
                                VideoExportSettings(fmt="m4a"), _AV)
    assert command[:13] == ["ff", "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                            "-abort_on", "empty_output_stream", "-progress", "pipe:1",
                            "-nostats", "-i", "in.mp4"]
    assert command[-3:] == ["-f", "ipod", "out.m4a"]
    assert command[command.index("-map") + 1] == "[aout]"
    assert "-vn" in command


@pytest.mark.parametrize("preview", [False, True])
def test_splitting_a_video_without_removing_time_keeps_the_same_command(preview):
    settings = VideoExportSettings(speed=1.5)
    whole = (Segment(0, 2000),)
    split = (Segment(0, 125), Segment(125, 2000))
    args = ("ff", "in.mp4", "out.mp4")
    assert fc.export_command(*args, split, settings, _AV, preview=preview) == (
        fc.export_command(*args, whole, settings, _AV, preview=preview))
    assert fc.build_filter_graph(split, settings, True, source_fps=25.0, preview=preview) == (
        fc.build_filter_graph(whole, settings, True, source_fps=25.0, preview=preview))


def test_only_touching_video_cuts_merge():
    cuts = (Segment(0, 125), Segment(125, 250), Segment(251, 400), Segment(399, 500))
    graph, _ = fc.build_filter_graph(cuts, VideoExportSettings(), True, source_fps=25.0)
    assert "[vin0]trim=end=0.250" in graph
    assert "[vin1]trim=end=0.400" in graph and "setpts=(PTS-251000)" in graph
    assert "[vin2]trim=end=0.500" in graph and "setpts=(PTS-399000)" in graph
    audio, _ = fc.build_filter_graph(cuts, VideoExportSettings(fmt="m4a"), True)
    assert "[a0][a1][a2][a3]concat=n=4:v=0:a=1" in audio


def test_preview_seeks_and_reduces_the_picture_before_splitting_nearby_cuts():
    cuts = (Segment(5101, 7000), Segment(11_000, 12_000))
    settings = VideoExportSettings(height=480, rotation=90, quality="low")
    args = ("ff", "in.mp4", "out.mp4", cuts, settings, _AV)
    full = fc.export_command(*args)
    assert "-ss" not in full and "5.101" in full[full.index("-filter_complex") + 1]
    preview = fc.export_command(*args, preview=True)
    assert preview.count("-i") == 1
    assert preview[preview.index("-nostats") + 1:preview.index("-i")] == [
        "-copyts", "-start_at_zero", "-noaccurate_seek", "-ss", "4.000"]
    graph = preview[preview.index("-filter_complex") + 1]
    assert graph.index("scale=") < graph.index("split=2")
    assert "[vin0]trim=end=7.000" in graph and "[vin1]trim=end=12.000" in graph
    assert "setpts=(PTS-5101000)" in graph and "setpts=(PTS-11000000)" in graph
    assert "[0:a]atrim=start=4.000,asetpts=PTS-4.000/TB,aresample=" in graph
    assert "atrim=start=1.101:end=3.000" in graph and "transpose=1" in graph
    assert preview[preview.index("-preset") + 1] == "veryfast"


def test_single_cut_preview_keeps_the_preceding_picture_and_seeks_with_audio():
    cuts = (Segment(5101, 7000),)
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), _AV,
                                preview=True)
    assert command.count("-i") == 1
    assert command[command.index("-nostats") + 1:command.index("-i")] == [
        "-copyts", "-start_at_zero", "-noaccurate_seek", "-ss", "4.000"]
    graph = command[command.index("-filter_complex") + 1]
    assert "]trim=end=7.000" in graph and "setpts=(PTS-5101000)/1,fps=25" in graph
    assert "atrim=start=1.101:end=3.000" in graph


@pytest.mark.parametrize(("cuts", "duration"), [
    ((Segment(5101, 7000),), "3.000"),
    ((Segment(5101, 7000), Segment(7100, 8000)), "4.000"),
])
def test_unknown_rate_previews_keep_bounded_seeks(cuts, duration):
    probe = ProbeResult(8000, 160, 120, 0.0, has_video=True, has_audio=True)
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), probe,
                                preview=True)
    assert command[command.index("-nostats") + 1:command.index("-i")] == [
        "-ss", "4.000", "-t", duration]
    graph = command[command.index("-filter_complex") + 1]
    assert "fps=" not in graph
    assert "]trim=start=1.101:end=3.000" in graph and "atrim=start=1.101:end=3.000" in graph


def test_late_export_seeks_picture_and_keeps_the_original_audio_timeline():
    cuts = (Segment(3_600_101, 3_602_000), Segment(3_611_000, 3_612_000))
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), _AV)
    assert command[command.index("-nostats") + 1:command.index("-filter_complex")] == [
        "-copyts", "-start_at_zero",
        "-threads", "2", "-an", "-noaccurate_seek", "-ss", "3599.000", "-i", "in.mp4",
        "-vn", "-i", "in.mp4",
    ]
    graph = command[command.index("-filter_complex") + 1]
    assert "[vin0]trim=end=3602.000,tpad=stop_mode=clone:stop_duration=3602.000" in graph
    assert "settb=AVTB,setpts=(PTS-3600101000)/1,fps=25" in graph
    assert "[1:a]aresample=async=1:first_pts=0:min_hard_comp=0.001,apad=whole_dur=3612.000" in graph
    assert "[ain0]atrim=start=3600.101:end=3602.000" in graph
    assert "[v0][v1]concat=n=2:v=1:a=0" in graph
    assert "[a0][a1]concat=n=2:v=0:a=1" in graph


@pytest.mark.parametrize(("cuts", "pictures"), [
    ((Segment(15_999, 17_000),), 0),
    ((Segment(16_000, 17_000),), 1),
    ((Segment(0, 1000), Segment(16_999, 18_000)), 0),
    ((Segment(0, 1000), Segment(17_000, 18_000)), 2),
    ((Segment(2000, 3999), Segment(0, 2000)), 0),
    ((Segment(2000, 4000), Segment(0, 2000)), 2),
])
def test_export_opens_picture_inputs_only_for_large_jumps(cuts, pictures):
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), _AV)
    assert command.count("-ss") == command.count("-an") == pictures
    assert command.count("-i") == pictures + 1
    assert ("-copyts" in command) == bool(pictures)


def test_reversed_preview_scales_each_group_and_keeps_the_original_audio_timeline():
    cuts = (Segment(24_123, 25_000), Segment(26_000, 27_000), Segment(3500, 4000), Segment(4100, 4400))
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), _AV,
                                preview=True)
    assert command[command.index("-nostats") + 1:command.index("-filter_complex")] == [
        "-copyts", "-start_at_zero",
        "-threads", "2", "-an", "-noaccurate_seek", "-ss", "23.000", "-i", "in.mp4",
        "-threads", "2", "-an", "-noaccurate_seek", "-ss", "2.000", "-i", "in.mp4",
        "-vn", "-i", "in.mp4",
    ]
    graph = command[command.index("-filter_complex") + 1]
    assert "[0:v]scale=" in graph and "[1:v]scale=" in graph
    assert "split=2[vin0][vin1]" in graph and "split=2[vin2][vin3]" in graph
    assert "[vin0]trim=end=25.000" in graph and "setpts=(PTS-24123000)" in graph
    assert "[vin2]trim=end=4.000" in graph and "setpts=(PTS-3500000)" in graph
    assert "[2:a]aresample=async=1:first_pts=0:min_hard_comp=0.001,apad=whole_dur=27.000" in graph
    assert "[ain2]atrim=start=3.500:end=4.000" in graph
    assert "[v0][v1][v2][v3]concat=n=4:v=1:a=0" in graph
    assert "[a0][a1][a2][a3]concat=n=4:v=0:a=1" in graph


@pytest.mark.parametrize(("settings", "probe"), [
    (VideoExportSettings(mute=True), _AV),
    (VideoExportSettings(fmt="gif"), _AV),
    (VideoExportSettings(), _SILENT),
])
def test_distant_picture_only_cuts_do_not_open_an_audio_input(settings, probe):
    cuts = (Segment(0, 500), Segment(16_500, 17_700))
    command = fc.export_command("ff", "in.mp4", "out.part", cuts, settings, probe)
    assert command.count("-an") == command.count("-i") == 2
    assert "-vn" not in command and "[aout]" not in command
    graph = command[command.index("-filter_complex") + 1]
    assert "[0:v]trim=end=0.500" in graph
    assert "[1:v]trim=end=17.700" in graph
    assert "settb=AVTB,setpts=(PTS-16500000)/1" in graph
    assert "[v0][v1]concat=n=2:v=1:a=0" in graph and "anullsrc" not in graph


def test_long_list_splits_at_the_three_largest_jumps_in_output_order():
    cuts = tuple(Segment(t, t + 1000) for t in (0, 17_000, 40_000, 80_000, 97_000, 130_000))
    command = fc.export_command("ff", "in.mp4", "out.mp4", cuts, VideoExportSettings(), _AV)
    assert command.count("-i") == 5
    assert [command[i + 1] for i, arg in enumerate(command) if arg == "-ss"] == [
        "0.000", "39.000", "79.000", "129.000"]
    graph = command[command.index("-filter_complex") + 1]
    assert "[0:v]split=2[vin0][vin1]" in graph and "[2:v]split=2[vin3][vin4]" in graph
    assert "[4:a]aresample=" in graph
    assert "[v0][v1][v2][v3][v4][v5]concat=n=6:v=1:a=0" in graph
    assert "[a0][a1][a2][a3][a4][a5]concat=n=6:v=0:a=1" in graph


def test_distant_audio_only_cuts_still_use_a_single_input():
    cuts = (Segment(16_123, 17_000), Segment(33_000, 35_000))
    args = ("ff", "in.mp4", "out.m4a", cuts, VideoExportSettings(fmt="m4a"), _AV)
    full = fc.export_command(*args)
    assert full.count("-i") == 1 and "-ss" not in full
    preview = fc.export_command(*args, preview=True)
    assert preview.count("-i") == 1 and preview[preview.index("-ss") + 1] == "16.000"
    assert "atrim=start=0.123:end=1.000" in preview[preview.index("-filter_complex") + 1]


def test_a_short_preview_near_the_end_does_not_read_the_whole_soundtrack():
    nearby = (Segment(890_000, 892_000), Segment(888_000, 890_000))
    command = fc.export_command("ff", "in.mp4", "out.mp4", nearby, VideoExportSettings(), _AV,
                                preview=True)
    assert command.count("-i") == 1
    assert command[command.index("-ss") + 1] == "887.000"
    assert "-t" not in command
    graph = command[command.index("-filter_complex") + 1]
    assert "[0:a]atrim=start=887.000,asetpts=PTS-887.000/TB,aresample=" in graph
    assert "apad=whole_dur=5.000" in graph and "[ain0]atrim=start=3.000:end=5.000" in graph
    muted = fc.export_command("ff", "in.mp4", "out.mp4", nearby,
                              VideoExportSettings(mute=True), _AV, preview=True)
    assert muted.count("-i") == 2 and "-vn" not in muted


@pytest.mark.parametrize(("rotation", "height", "expected"), [
    (0, 480, (854, 214)), (90, 480, (120, 480)), (0, 120, (480, 120)),
])
def test_preview_bounds_the_picture_and_keeps_sound_and_timing(
        sample_video_clip, tmp_path, rotation, height, expected):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    source = str(tmp_path / "wide.mp4")
    output = str(tmp_path / "preview.mp4")
    wide = _run([ffmpeg, "-i", sample_video_clip, "-vf", "scale=1200:300,setsar=1", source])
    assert wide.returncode == 0, wide.stderr
    settings = VideoExportSettings(rotation=rotation, height=height)
    cuts = (Segment(1440, 1800), Segment(200, 640), Segment(1440, 1800))
    result = _run(fc.export_command(ffmpeg, source, output, cuts, settings, _probe(source),
                                    preview=True))
    assert result.returncode == 0, result.stderr
    probe = _probe(output)
    assert (probe.width, probe.height) == expected
    assert probe.duration_ms == pytest.approx(1160, abs=70)
    assert probe.has_audio


def test_audio_preview_preserves_initial_silence_when_seeking(sample_video_clip, tmp_path):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    source = str(tmp_path / "delayed.mp4")
    output = str(tmp_path / "preview.m4a")
    generated = _run([ffmpeg, "-i", sample_video_clip, "-itsoffset", "1", "-i",
                      sample_video_clip, "-map", "0:v", "-map", "1:a", "-c", "copy", source])
    assert generated.returncode == 0, generated.stderr
    cuts = (Segment(500, 1500),)
    result = _run(fc.export_command(ffmpeg, source, output, cuts, VideoExportSettings(fmt="m4a"),
                                    _probe(source), preview=True))
    assert result.returncode == 0, result.stderr
    assert not _probe(output).has_video
    decoded = _run([ffmpeg, "-i", output, "-af", "silencedetect=noise=-45dB:d=0.1",
                    "-vn", "-f", "null", "-"])
    onsets = re.findall(r"silence_end: ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in onsets] == pytest.approx([0.5], abs=0.06)


@pytest.mark.parametrize("fmt", ["mp4", "m4a"])
@pytest.mark.parametrize("start", [0, 6000], ids=["before-audio", "after-audio"])
def test_preview_joins_silent_cuts_outside_the_audio_track(
        sample_video_clip, tmp_path, start, fmt):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    source = str(tmp_path / "short-audio.mp4")
    output = str(tmp_path / f"preview.{fmt}")
    generated = _run([ffmpeg, "-stream_loop", "3", "-i", sample_video_clip,
                      "-itsoffset", "2", "-i", sample_video_clip, "-map", "0:v", "-map", "1:a",
                      "-c", "copy", source])
    assert generated.returncode == 0, generated.stderr
    cuts = (Segment(start, start + 600), Segment(start + 1000, start + 1600))
    result = _run(fc.export_command(ffmpeg, source, output, cuts, VideoExportSettings(fmt=fmt),
                                    _probe(source), preview=True))
    assert result.returncode == 0, result.stderr
    probe = _probe(output)
    assert probe.has_audio
    assert probe.has_video == (fmt == "mp4")
    assert probe.duration_ms == pytest.approx(1200, abs=60)
    decoded = _run([ffmpeg, "-i", output, "-af", "silencedetect=noise=-45dB:d=0.1",
                    "-vn", "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    durations = re.findall(r"silence_duration: ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in durations] == pytest.approx([1.2], abs=0.06)


@pytest.mark.parametrize(("line", "fraction"), [
    ("out_time_us=1000000", 0.5),
    ("out_time_ms=500000\n", 0.25),
    ("out_time_us=9000000", 1.0),
    ("out_time_us=-5", 0.0),
    ("out_time_us=N/A", None),
    ("progress=end", 1.0),
    ("progress=continue", None),
    ("frame=12", None),
])
def test_progress_fraction(line, fraction):
    assert fc.progress_fraction(line, 2.0) == fraction


def test_progress_fraction_with_unknown_length():
    assert fc.progress_fraction("out_time_us=1000", 0.0) is None


@pytest.mark.parametrize(("ms", "name"), [
    (0, "clip_frame_00-00-000.png"), (61_234, "clip_frame_01-01-234.png"),
    (-3, "clip_frame_00-00-000.png"),
])
def test_snapshot_name(ms, name):
    assert fc.snapshot_name("clip", ms) == name


def _run(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=120,  # nosec B603
                          encoding="utf-8", errors="replace", check=False)


def _probe(path):
    from Imervue.image.video_frames import find_ffmpeg
    return fc.parse_probe(_run(fc.probe_command(find_ffmpeg(), str(path))).stderr)


def test_the_generated_clip_is_probed(sample_video_clip):
    probe = _probe(sample_video_clip)
    assert probe.duration_ms == pytest.approx(2000, abs=60)
    assert (probe.width, probe.height, probe.fps) == (160, 120, 25.0)
    assert probe.has_video and probe.has_audio


@pytest.mark.parametrize(("preview", "mute"), [(False, False), (False, True), (True, False)])
def test_short_cuts_do_not_accumulate_extra_frames_or_silence(
        tmp_path, sample_video_clip, preview, mute):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    output = str(tmp_path / "out.mp4")
    cuts = (Segment(0, 125),) * 20
    result = _run(fc.export_command(ffmpeg, sample_video_clip, output, cuts,
                                    VideoExportSettings(mute=mute), _probe(sample_video_clip),
                                    preview=preview))
    assert result.returncode == 0, result.stderr
    probe = _probe(output)
    assert probe.duration_ms == pytest.approx(2500, abs=1000 / 25)
    assert probe.has_audio is not mute
    if not mute:
        decoded = _run([ffmpeg, "-i", output, "-af",
                        "atrim=end=2.5,silencedetect=noise=-45dB:d=0.015", "-vn", "-f", "null", "-"])
        assert decoded.returncode == 0, decoded.stderr
        assert "silence_start" not in decoded.stderr


@pytest.mark.parametrize(("gap", "boundaries"), [
    (0, []), (0.059, [1.0, 1.059]),
], ids=["continuous", "short-gap"])
def test_export_preserves_short_audio_timestamp_gaps(tmp_path, gap, boundaries):
    from Imervue.image.video_frames import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("no ffmpeg on this machine")
    source = str(tmp_path / "tone.mkv")
    output = str(tmp_path / "out.m4a")
    tone = f"sine=f=860:r=48000:d=2,asetpts='if(gte(T,1),PTS+{gap}/TB,PTS)'"
    generated = _run([ffmpeg, "-f", "lavfi", "-i", tone, "-c:a", "pcm_s16le", source])
    assert generated.returncode == 0, generated.stderr
    result = _run(fc.export_command(ffmpeg, source, output, (Segment(0, 2000),),
                                    VideoExportSettings(fmt="m4a"), _probe(source)))
    assert result.returncode == 0, result.stderr
    decoded = _run([ffmpeg, "-i", output, "-af", "silencedetect=noise=-45dB:d=0.03",
                    "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    times = re.findall(r"silence_(?:start|end): ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in times] == pytest.approx(boundaries, abs=0.01)


@pytest.mark.parametrize(("segments", "onsets"), [
    ((Segment(0, 3000),), [1.0]),
    ((Segment(0, 400), Segment(600, 1500), Segment(400, 1400)), [0.8, 1.9]),
])
def test_export_preserves_delayed_audio_across_cuts(tmp_path, sample_video_clip, segments, onsets):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    source = str(tmp_path / "delayed.mp4")
    output = str(tmp_path / "out.mp4")
    generated = _run([ffmpeg, "-i", sample_video_clip, "-itsoffset", "1", "-i",
                      sample_video_clip, "-map", "0:v", "-map", "1:a",
                      "-vf", "tpad=stop_mode=clone:stop_duration=1", "-c:a", "copy", source])
    assert generated.returncode == 0, generated.stderr
    result = _run(fc.export_command(ffmpeg, source, output, segments,
                                    VideoExportSettings(), _probe(source)))
    assert result.returncode == 0, result.stderr
    decoded = _run([ffmpeg, "-i", output, "-af", "silencedetect=noise=-45dB:d=0.1",
                    "-vn", "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    detected = re.findall(r"silence_end: ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in detected] == pytest.approx(onsets, abs=0.06)


@pytest.mark.parametrize(("preview", "black_start", "silence_ends"), [
    (False, 0.0, [1.5]), (True, 1.0, [0.5, 2.0]),
])
def test_distant_cuts_keep_picture_order_and_audio_timing(
        tmp_path, sample_video_clip, preview, black_start, silence_ends):
    from Imervue.image.video_frames import find_ffmpeg
    ffmpeg = find_ffmpeg()
    source = str(tmp_path / "long.mp4")
    output = str(tmp_path / "out.mp4")
    generated = _run([ffmpeg, "-stream_loop", "10", "-i", sample_video_clip,
                      "-itsoffset", "18.5", "-i", sample_video_clip, "-map", "0:v", "-map", "1:a",
                      "-vf", "fade=t=in:st=9:d=1", "-g", "50", "-c:a", "copy", source])
    assert generated.returncode == 0, generated.stderr
    cuts = (Segment(1000, 2000), Segment(18_000, 19_000))
    if preview:
        cuts = cuts[::-1]
    result = _run(fc.export_command(ffmpeg, source, output, cuts, VideoExportSettings(),
                                    _probe(source), preview=preview))
    assert result.returncode == 0, result.stderr
    assert _probe(output).duration_ms == pytest.approx(2000, abs=60)
    decoded = _run([ffmpeg, "-i", output, "-vf", "blackdetect=d=0.1",
                    "-af", "silencedetect=noise=-45dB:d=0.1", "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    black = re.findall(r"black_start:([0-9.]+)", decoded.stderr)
    ends = re.findall(r"silence_end: ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in black] == pytest.approx([black_start], abs=0.06)
    assert [float(t) for t in ends] == pytest.approx(silence_ends, abs=0.06)


@pytest.mark.parametrize("fmt", ["mp4", "gif"])
def test_repeated_one_frame_cuts_at_the_end_keep_their_full_duration(
        sample_video_clip, tmp_path, fmt):
    from Imervue.image.video_frames import find_ffmpeg
    output = str(tmp_path / f"out.{fmt}")
    cuts = (Segment(1900, 2000),) * 20
    settings = VideoExportSettings(fmt=fmt, mute=True, fps=10)
    result = _run(fc.export_command(find_ffmpeg(), sample_video_clip, output, cuts, settings,
                                    _probe(sample_video_clip)))
    assert result.returncode == 0, result.stderr
    probe = _probe(output)
    assert probe.has_video and not probe.has_audio
    assert probe.duration_ms == pytest.approx(2000, abs=20)


@pytest.mark.parametrize(("cuts", "changes"), [
    ((Segment(0, 2000),) * 2, [1.8, 3.8]),
    ((Segment(700, 1500), Segment(0, 2000)), [2.6]),
    ((Segment(700, 1500),), [0.8]),
    ((Segment(700, 1100), Segment(1100, 1500)), [0.8]),
    ((Segment(700, 2000),), [1.1]),
])
def test_sparse_video_holds_the_first_frame_until_the_source_changes(tmp_path, cuts, changes):
    from Imervue.image.video_frames import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("no ffmpeg on this machine")
    source = str(tmp_path / "sparse.mkv")
    output = str(tmp_path / "out.mp4")
    # Keep a single black frame, then five white frames starting at 1.8 s.
    pattern = ("color=c=black:s=96x64:r=25:d=2,drawbox=color=white:t=fill:enable='gte(n,45)',"
               "select='eq(n,0)+gte(n,45)'")
    generated = _run([ffmpeg, "-f", "lavfi", "-i", pattern, "-fps_mode", "vfr",
                      "-c:v", "libx264", "-bf", "0", source])
    assert generated.returncode == 0, generated.stderr
    result = _run(fc.export_command(ffmpeg, source, output, cuts, VideoExportSettings(),
                                    _probe(source)))
    assert result.returncode == 0, result.stderr
    duration = sum(cut.duration_ms for cut in cuts)
    assert _probe(output).duration_ms == pytest.approx(duration, abs=20)
    # End an all-black clip on the frame boundary. At EOF blackdetect would
    # otherwise report the timestamp of the last black frame itself.
    decoded = _run([ffmpeg, "-i", output, "-vf", "tpad=stop=1:color=white,blackdetect=d=0.1",
                    "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    ends = re.findall(r"black_end:([0-9.]+)", decoded.stderr)
    assert [float(t) for t in ends] == pytest.approx(changes, abs=0.04)


@pytest.mark.parametrize("cuts", [
    (Segment(7000, 10_000),),
    (Segment(0, 1000), Segment(8000, 10_000)),
])
def test_sparse_video_keeps_the_motion_at_the_end_at_source_rate(tmp_path, cuts):
    from Imervue.image.video_frames import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("no ffmpeg on this machine")
    source = str(tmp_path / "sparse.mp4")
    generated = _run([ffmpeg, "-f", "lavfi", "-i", "testsrc2=s=96x64:r=25:d=10",
                      "-vf", "select='eq(n,0)+gte(t,8)'", "-fps_mode", "vfr",
                      "-c:v", "libx264", "-bf", "0", source])
    assert generated.returncode == 0, generated.stderr
    graph, _ = fc.build_filter_graph(cuts, VideoExportSettings(), False, source_fps=_probe(source).fps)

    def hashes(args):
        result = _run([*args, "-fps_mode", "passthrough", "-f", "framehash", "-"])
        assert result.returncode == 0, result.stderr
        return [line.rsplit(",", 1)[1] for line in result.stdout.splitlines()
                if line.startswith("0,")]

    # The eight-second hold drops the average to 5.1 fps. Keep one second of
    # the held picture and all 50 motion frames, in order, before re-encoding.
    original = hashes([ffmpeg, "-i", source])
    assert len(original) == 51
    edited = hashes([ffmpeg, "-i", source, "-filter_complex", graph, "-map", "[vout]"])
    assert edited == [original[0]] * 25 + original[1:]


@pytest.mark.parametrize(("cuts", "changes", "onsets"), [
    ((Segment(2700, 3500), Segment(2000, 4000)), [2.6], [0.3, 1.8]),
    ((Segment(2700, 4000),), [1.1], [0.3]),
])
def test_shared_preview_seek_keeps_the_held_picture_and_delayed_sound(
        tmp_path, cuts, changes, onsets):
    from Imervue.image.video_frames import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("no ffmpeg on this machine")
    source = str(tmp_path / "delayed.mkv")
    output = str(tmp_path / "preview.mp4")
    pattern = ("color=c=black:s=96x64:r=25:d=4,drawbox=color=white:t=fill:enable='gte(n,95)',"
               "select='eq(n,0)+gte(n,95)'")
    generated = _run([ffmpeg, "-f", "lavfi", "-i", pattern, "-f", "lavfi", "-i",
                      "sine=f=541:r=48000:d=1,adelay=3000:all=1", "-fps_mode", "vfr",
                      "-c:v", "libx264", "-bf", "0", "-c:a", "pcm_s16le", source])
    assert generated.returncode == 0, generated.stderr
    command = fc.export_command(ffmpeg, source, output, cuts, VideoExportSettings(fps=25),
                                _probe(source), preview=True)
    assert command.count("-i") == 1 and command[command.index("-ss") + 1] == "1.000"
    result = _run(command)
    assert result.returncode == 0, result.stderr
    decoded = _run([ffmpeg, "-i", output, "-vf", "blackdetect=d=0.1",
                    "-af", "silencedetect=noise=-45dB:d=0.1", "-f", "null", "-"])
    assert decoded.returncode == 0, decoded.stderr
    white = re.findall(r"black_end:([0-9.]+)", decoded.stderr)
    sound = re.findall(r"silence_end: ([0-9.]+)", decoded.stderr)
    assert [float(t) for t in white] == pytest.approx(changes, abs=0.04)
    assert [float(t) for t in sound] == pytest.approx(onsets, abs=0.06)


def test_reordered_variable_rate_cuts_match_a_continuous_decode(tmp_path):
    from Imervue.image.video_frames import find_ffmpeg

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        pytest.skip("no ffmpeg on this machine")
    source = str(tmp_path / "variable.mp4")
    generated = _run([ffmpeg, "-f", "lavfi", "-i", "testsrc2=s=128x72:d=45:r=24000/1001",
                      "-f", "lavfi", "-i", "sine=f=541:r=48000:d=45",
                      "-vf", "select='gt(mod(t,14),4)+not(mod(n,3))'", "-fps_mode", "vfr",
                      "-g", "50", "-preset", "veryfast", "-c:v", "libx264", "-c:a", "aac", source])
    assert generated.returncode == 0, generated.stderr
    cuts = (Segment(40_347, 41_840), Segment(212, 1500))
    settings = VideoExportSettings()
    probe = _probe(source)
    graph, _ = fc.build_filter_graph(cuts, settings, True, source_fps=probe.fps)
    optimized = fc.export_command(ffmpeg, source, "out.mp4", cuts, settings, probe)

    def decoded_streams(command):
        frames = tmp_path / "frames.txt"
        sound = tmp_path / "sound.txt"
        result = _run([*command, "-map", "[vout]", "-fps_mode", "passthrough",
                       "-f", "framehash", str(frames), "-map", "[aout]", "-f", "hash", str(sound)])
        assert result.returncode == 0, result.stderr
        return frames.read_bytes(), sound.read_bytes()

    reference = decoded_streams([ffmpeg, "-y", "-i", source, "-filter_complex", graph])
    assert decoded_streams(optimized[:optimized.index("-map")]) == reference


@pytest.mark.parametrize(("settings", "length_ms", "size", "audio"), [
    (VideoExportSettings(), 1200, (160, 120), True),
    (VideoExportSettings(speed=2.0, rotation=90, height=120, flip_h=True, volume=50,
                         fade_in_s=0.2, fade_out_s=0.2, quality="low"), 600, (90, 120), True),
    (VideoExportSettings(fmt="webm", mute=True), 1200, (160, 120), False),
    (VideoExportSettings(fmt="gif", fps=10), 1200, (160, 120), False),
    (VideoExportSettings(fmt="m4a", speed=0.5), 2400, (0, 0), True),
])
def test_real_exports_have_the_expected_length_size_and_sound(
        sample_video_clip, tmp_path, settings, length_ms, size, audio):
    from Imervue.image.video_frames import find_ffmpeg
    segments = (Segment(1000, 1500), Segment(100, 800))
    output = tmp_path / f"out{settings.extension}"
    command = fc.export_command(find_ffmpeg(), sample_video_clip, str(output), segments,
                                settings, _probe(sample_video_clip))
    result = _run(command)
    assert result.returncode == 0, result.stderr[-500:]
    fractions = [fc.progress_fraction(line, fc.output_duration_s(segments, settings.speed))
                 for line in result.stdout.splitlines()]
    assert 1.0 in fractions
    out = _probe(output)
    assert out.duration_ms == pytest.approx(length_ms, abs=150)
    assert (out.width, out.height) == size
    assert out.has_audio is audio


@pytest.mark.parametrize(("speed", "changed"), [
    (1.0, False), (1.0 + 1e-12, False), (0.999, True), (1.001, True), (2.0, True),
])
def test_changes_speed_uses_a_tolerance(speed, changed):
    assert fc.changes_speed(speed) is changed


def test_parse_probe_takes_the_picture_size_not_a_codec_tag():
    text = ("  Duration: 00:00:02.00, start: 0.0\n"
            "  Stream #0:0: Video: hevc (Main 10) (hvc1 / 0x31637668), yuv420p10le, "
            "3840x2160 [SAR 1:1 DAR 16:9], 59.94 fps\n")
    probe = fc.parse_probe(text)
    assert (probe.width, probe.height, probe.fps) == (3840, 2160, 59.94)
    assert probe.has_video and not probe.has_audio


def test_parse_probe_ignores_audio_mentions_outside_stream_lines():
    text = "  Duration: 00:00:02.00\n  Metadata: comment: Audio: none\n"
    assert fc.parse_probe(text).has_audio is False


@pytest.mark.parametrize(("fmt", "muxer"), [("mp4", "mp4"), ("webm", "webm"), ("gif", "gif")])
def test_export_command_names_the_muxer(fmt, muxer):
    command = fc.export_command("ff", "in.mp4", "out.part", (Segment(0, 1000),),
                                VideoExportSettings(fmt=fmt), _AV)
    assert command[-3:] == ["-f", muxer, "out.part"]


def test_same_file(tmp_path):
    a = tmp_path / "Clip.mp4"
    a.write_bytes(b"x")
    assert fc.same_file(str(a), str(a))
    assert fc.same_file(str(a), str(tmp_path / "sub" / ".." / "Clip.mp4"))
    assert not fc.same_file(str(a), str(tmp_path / "other.mp4"))     # missing: not the same
    b = tmp_path / "copy.mp4"
    b.write_bytes(b"x")
    assert not fc.same_file(str(a), str(b))


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="Windows paths ignore case")
def test_same_file_ignores_case_on_windows(tmp_path):
    a = tmp_path / "Clip.mp4"
    a.write_bytes(b"x")
    assert fc.same_file(str(a), str(tmp_path / "clip.MP4").replace("\\", "/"))
