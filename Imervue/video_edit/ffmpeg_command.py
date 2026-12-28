"""The ffmpeg command lines of the Video Edit tab, and reading ffmpeg's output: pure, no Qt.

:func:`export_command` turns a segment list and :class:`VideoExportSettings`
into one ffmpeg run: every segment is trimmed out of the source, the pieces
are joined in order, then speed, rotation, flips, size, frame rate, fades and
volume are applied and the result is encoded. :func:`parse_probe` reads the
stream summary ``ffmpeg -i`` prints, and :func:`progress_fraction` reads the
``-progress`` lines of a running export.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from fractions import Fraction
from heapq import nlargest
from itertools import pairwise

from Imervue.video_edit.file_state import FileState
from Imervue.video_edit.project import (
    FORMAT_GIF,
    FORMAT_M4A,
    FORMAT_MP4,
    FORMAT_WEBM,
    Segment,
    VideoExportSettings,
    total_duration_ms,
)

# atempo accepts 0.5 to 2.0 per filter; other speeds chain several.
_ATEMPO_MIN = 0.5
_ATEMPO_MAX = 2.0
GIF_DEFAULT_FPS = 15
PREVIEW_HEIGHT = 480
_PREVIEW_WIDTH = 854
_MS_PER_S = 1000
_US_PER_MS = 1000
_US_PER_S = 1_000_000.0
# Opening another decoder costs more than a short skip. A rewind can also
# leave a whole earlier cut queued while ffmpeg finishes the later one.
_MIN_SKIP_MS = 16_000
_MIN_REWIND_MS = 4000
_MAX_PICTURE_INPUTS = 4
_MAX_PREVIEW_AUDIO_PREFIX_RATIO = 4
# libx264 and VP9 with 4:2:0 chroma need an even width and height.
_EVEN_SIZE = "pad=ceil(iw/2)*2:ceil(ih/2)*2"
_CRF = {
    FORMAT_MP4: {"high": 18, "medium": 23, "low": 28},
    FORMAT_WEBM: {"high": 24, "medium": 32, "low": 40},
}
_AUDIO_BITRATE = {"high": "256k", "medium": "192k", "low": "128k"}
# ffmpeg muxer of each format: the export writes to a temporary name without the
# video extension (so the browser does not pick it up), so the format is named.
MUXERS = {FORMAT_MP4: "mp4", FORMAT_WEBM: "webm", FORMAT_GIF: "gif", FORMAT_M4A: "ipod"}
_TRANSPOSE = {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}

_DURATION_RE = re.compile(r"Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)")
# Applied to one stream line only, after a plain substring test picked it.
_SIZE_RE = re.compile(r"\b(\d{2,5})x(\d{2,5})\b")
_RATE_RE = re.compile(r"\s(\d{1,3}(?:\.\d{1,6})?) (fps|tbr)\b")
_MAX_NOMINAL_FPS = 120
_STREAM = "Stream #"
_VIDEO_TAG = ": Video: "
_AUDIO_TAG = ": Audio: "
_NORMAL_SPEED = 1.0
_SPEED_TOLERANCE = 1e-9


class VideoEditError(ValueError):
    """The edit cannot be exported as asked (no segments, audio-only without sound …)."""


@dataclass(frozen=True)
class ProbeResult:
    """Stream data and, for a file read by the probe worker, its observed identity."""

    duration_ms: int
    width: int
    height: int
    fps: float
    has_video: bool
    has_audio: bool
    source_state: FileState | None = None


def probe_command(ffmpeg: str, source: str) -> list[str]:
    """``ffmpeg -i source`` with no output: it prints the stream summary and exits."""
    return [ffmpeg, "-hide_banner", "-nostdin", "-i", source]


def parse_probe(text: str) -> ProbeResult:
    """Read the stream summary ``ffmpeg -i`` prints on stderr.

    A field ffmpeg did not print stays 0 / False, so a file it cannot read
    gives a result with neither video nor audio.
    """
    duration_ms = 0
    match = _DURATION_RE.search(text)
    if match:
        hours, minutes, seconds = int(match[1]), int(match[2]), float(match[3])
        duration_ms = round((hours * 3600 + minutes * 60 + seconds) * _MS_PER_S)
    streams = [line for line in text.splitlines() if line.lstrip().startswith(_STREAM)]
    video_line = next((line for line in streams if _VIDEO_TAG in line), "")
    width = height = 0
    fps = 0.0
    if video_line:
        # The codec names come first, so the size is the last WxH on the line.
        sizes = _SIZE_RE.findall(video_line.split(_VIDEO_TAG, 1)[1])
        if sizes:
            width, height = int(sizes[-1][0]), int(sizes[-1][1])
        # Long holds pull the average below the rate of the moving pictures.
        # Very high tbr values can be the clock frequency (e.g. 1k or 90000).
        rates = {unit: float(value) for value, unit in _RATE_RE.findall(video_line)}
        fps = rates.get("fps", 0.0)
        nominal = rates.get("tbr", 0.0)
        if fps < nominal <= _MAX_NOMINAL_FPS:
            fps = nominal
    has_audio = any(_AUDIO_TAG in line for line in streams)
    return ProbeResult(duration_ms, width, height, fps,
                       has_video=bool(video_line), has_audio=has_audio)


def atempo_chain(speed: float) -> list[str]:
    """``atempo`` filters whose product is ``speed`` (each one within 0.5 to 2.0)."""
    if speed <= 0:
        raise VideoEditError(f"speed must be positive, not {speed}")
    filters = []
    remaining = float(speed)
    while remaining > _ATEMPO_MAX:
        filters.append(f"atempo={_ATEMPO_MAX:g}")
        remaining /= _ATEMPO_MAX
    while remaining < _ATEMPO_MIN:
        filters.append(f"atempo={_ATEMPO_MIN:g}")
        remaining /= _ATEMPO_MIN
    if changes_speed(remaining) or not filters:
        filters.append(f"atempo={remaining:.6g}")
    return filters


def changes_speed(speed: float) -> bool:
    """Whether ``speed`` differs from normal playback (a tolerance, not float equality)."""
    return abs(speed - _NORMAL_SPEED) > _SPEED_TOLERANCE


def output_duration_s(segments: tuple[Segment, ...], speed: float) -> float:
    """Length of the export in seconds: the segments joined, played at ``speed``."""
    return total_duration_ms(segments) / _MS_PER_S / speed


def _fades(kind: str, settings: VideoExportSettings, duration_s: float) -> list[str]:
    """``fade`` / ``afade`` filters for the fade-in and fade-out, each at most half the length."""
    limit = duration_s / 2
    fade_in = min(settings.fade_in_s, limit)
    fade_out = min(settings.fade_out_s, limit)
    filters = []
    if fade_in > 0:
        filters.append(f"{kind}=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0:
        filters.append(f"{kind}=t=out:st={duration_s - fade_out:.3f}:d={fade_out:.3f}")
    return filters


def _video_fps(settings: VideoExportSettings, source_fps: float = 0.0) -> float:
    return settings.fps or (GIF_DEFAULT_FPS if settings.fmt == FORMAT_GIF else source_fps)


def video_filters(settings: VideoExportSettings, duration_s: float, *,
                  timed: bool = False) -> list[str]:
    """The picture changes, in order: speed, rotation, flips, size, rate, fades, pixel format."""
    filters = []
    if not timed and changes_speed(settings.speed):
        filters.append(f"setpts=PTS/{settings.speed:g}")
    filters += _TRANSPOSE.get(settings.rotation, [])
    if settings.flip_h:
        filters.append("hflip")
    if settings.flip_v:
        filters.append("vflip")
    if settings.height:
        # Never enlarge, and keep the height even for the 4:2:0 encoders.
        filters.append(f"scale=-2:'trunc(min({settings.height},ih)/2)*2':flags=lanczos")
    if not timed and (fps := _video_fps(settings)):
        filters.append(f"fps={fps:g}")
    filters += _fades("fade", settings, duration_s)
    if settings.fmt in (FORMAT_MP4, FORMAT_WEBM):
        filters += [_EVEN_SIZE, "format=yuv420p"]
    return filters


def audio_filters(settings: VideoExportSettings, duration_s: float) -> list[str]:
    """The sound changes, in order: speed, volume, fades."""
    filters = atempo_chain(settings.speed) if changes_speed(settings.speed) else []
    if settings.volume != 100:
        filters.append(f"volume={settings.volume / 100:g}")
    return filters + _fades("afade", settings, duration_s)


def _seconds(ms: int) -> str:
    return f"{ms / _MS_PER_S:.3f}"


def _merge_adjacent_video_cuts(segments: tuple[Segment, ...],
                               settings: VideoExportSettings) -> tuple[Segment, ...]:
    if not settings.has_video or len(segments) < 2:
        return segments
    runs: list[Segment] = []
    for cut in segments:
        if runs and runs[-1].end_ms == cut.start_ms:
            runs[-1] = Segment(runs[-1].start_ms, cut.end_ms)
        else:
            runs.append(cut)
    return tuple(runs)


@dataclass(frozen=True)
class _FramePlan:
    rate: str
    speed: float
    counts: tuple[int, ...]

    @classmethod
    def for_cuts(cls, segments: tuple[Segment, ...], settings: VideoExportSettings,
                 source_fps: float) -> _FramePlan | None:
        fps = _video_fps(settings, source_fps)
        if not settings.has_video or not segments or not fps:
            return None
        # Rounding cumulative boundaries avoids drift. Keep decimal rates
        # exact so a boundary at 57.5 frames cannot round down to 57.
        rate = str(fps).removesuffix(".0")
        frames_per_ms = Fraction(rate) / _MS_PER_S / Fraction(str(settings.speed))
        boundaries = [0]
        elapsed_ms = 0
        for cut in segments:
            elapsed_ms += cut.duration_ms
            boundaries.append(int(elapsed_ms * frames_per_ms + Fraction(1, 2)))
        boundaries[-1] = max(1, boundaries[-1])
        counts = tuple(end - start for start, end in pairwise(boundaries))
        return cls(rate, settings.speed, counts)

    def trim(self, index: int, cut: Segment) -> str:
        count = self.counts[index]
        end = _seconds(cut.end_ms)
        if not count:
            return f"trim=end={end},nullsink"
        # The picture at the cut may have begun much earlier. Let fps discard
        # the prefix after extending the last available picture through the cut.
        label = "vcat" if len(self.counts) == 1 else f"v{index}"
        return (f"trim=end={end},tpad=stop_mode=clone:stop_duration={end},"
                f"settb=AVTB,setpts=(PTS-{cut.start_ms * _US_PER_MS})/{self.speed:g},"
                f"fps={self.rate}:start_time=0:eof_action=pass,"
                f"tpad=stop_mode=clone:stop={count},trim=end_frame={count}[{label}]")

    def join(self) -> str:
        # concat cannot infer a single frame's duration. Number frames again
        # and set the output rate so the last frame also gets its full duration.
        labels = [f"[v{i}]" for i, count in enumerate(self.counts) if count]
        return (f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0,"
                f"setpts=N/({self.rate}*TB),fps={self.rate}[vcat]")


def expected_frame_count(segments: tuple[Segment, ...], settings: VideoExportSettings,
                         source_fps: float) -> int | None:
    """Number of frames the filters should produce, or None for untimed or audio-only edits."""
    cuts = _merge_adjacent_video_cuts(segments, settings)
    plan = _FramePlan.for_cuts(cuts, settings, source_fps)
    return sum(plan.counts) if plan else None


@dataclass(frozen=True)
class _InputWindow:
    cuts: tuple[Segment, ...]
    first_cut: int = 0
    start_ms: int = 0

    @classmethod
    def bounded(cls, cuts: tuple[Segment, ...], first_cut: int = 0, *,
                picture: bool) -> _InputWindow:
        # Whole seconds preserve the audio sample grid. For fragmented MP4, seeking
        # right to a keyframe can miss it, so give the decoder a second of lead-in.
        start = min(cut.start_ms for cut in cuts) // _MS_PER_S * _MS_PER_S
        if picture:
            start = max(0, start - _MS_PER_S)
        return cls(cuts, first_cut, start)

    def seek_args(self, *, hold: bool) -> list[str]:
        if hold:
            # Keep the preceding keyframe. The filters bound the end without
            # cutting off the last frame when a seek lands before start_ms.
            return ["-noaccurate_seek", "-ss", _seconds(self.start_ms)]
        end = max(cut.end_ms for cut in self.cuts)
        return ["-ss", _seconds(self.start_ms), "-t", _seconds(end - self.start_ms)]

    def relative_cuts(self) -> tuple[Segment, ...]:
        if not self.start_ms:
            return self.cuts
        return tuple(Segment(cut.start_ms - self.start_ms, cut.end_ms - self.start_ms)
                     for cut in self.cuts)


def _picture_windows(segments: tuple[Segment, ...], *, preview: bool,
                     audio: bool) -> tuple[_InputWindow, ...]:
    first_ms = min(cut.start_ms for cut in segments)
    if preview and audio:
        # A separate audio input reads from zero. For a short section late in a
        # long recording it costs more than decoding the intervening pictures.
        span_ms = max(cut.end_ms for cut in segments) - first_ms
        if first_ms > _MAX_PREVIEW_AUDIO_PREFIX_RATIO * span_ms:
            return ()
    jumps = []
    for index, (left, right) in enumerate(pairwise(segments), 1):
        gap = right.start_ms - left.end_ms
        if gap >= _MIN_SKIP_MS or gap <= -_MIN_REWIND_MS:
            jumps.append((abs(gap), index))
    if not jumps and (preview or first_ms < _MIN_SKIP_MS):
        return ()
    splits = sorted(index for _, index in nlargest(_MAX_PICTURE_INPUTS - 1, jumps))
    return tuple(_InputWindow.bounded(segments[first:last], first, picture=True)
                 for first, last in pairwise([0, *splits, len(segments)]))


def _trimmed(stream: str, window: _InputWindow, scale: str = "", *,
             input_index: int = 0, plan: _FramePlan | None = None) -> list[str]:
    """Cut each stream relative to the selected time, including any initial silence."""
    audio = stream == "a"
    prefix = "a" if audio else ""
    segments = window.relative_cuts() if audio else window.cuts
    first_cut = window.first_cut
    count = len(segments)
    parts = []
    source = f"[{input_index}:{stream}]"
    if audio:
        if window.start_ms:
            # Shared preview seeks retain absolute picture timestamps. Start
            # audio at the seek so aresample need not fill the skipped prefix.
            origin = _seconds(window.start_ms)
            source += f"atrim=start={origin},asetpts=PTS-{origin}/TB,"
        end = _seconds(max(segment.end_ms for segment in segments))
        # Preserve packet gaps below ffmpeg's 100 ms default while allowing
        # for rounding in containers with millisecond timestamps.
        # Without input packets, apad emits untimestamped silence that concat rejects.
        parts.append(f"{source}aresample=async=1:first_pts=0:min_hard_comp=0.001,"
                     f"apad=whole_dur={end},"
                     "asetpts='if(isnan(PTS),N/SR/TB,PTS)'[aligned]")
        source = "[aligned]"
    elif scale:
        scaled = f"[small{input_index}]"
        parts.append(f"{source}{scale}{scaled}")
        source = scaled
    if count > 1:
        parts.append(f"{source}{prefix}split={count}"
                     + "".join(f"[{stream}in{i}]" for i in range(first_cut, first_cut + count)))
    for i, segment in enumerate(segments, first_cut):
        label = f"[{stream}in{i}]" if count > 1 else source
        if plan:
            parts.append(label + plan.trim(i, segment))
        else:
            start = _seconds(segment.start_ms)
            parts.append(f"{label}{prefix}trim=start={start}:end={_seconds(segment.end_ms)},"
                         f"{prefix}setpts=PTS-{start}/TB[{stream}{i}]")
    return parts


def _joined(shared: _InputWindow, video: bool, audio: bool, scale: str,
            pictures: tuple[_InputWindow, ...], plan: _FramePlan | None) -> list[str]:
    """Join timed video separately so concat cannot pad the sound at each cut."""
    parts = []
    if video:
        for index, window in enumerate(pictures or (shared,)):
            parts += _trimmed("v", window, scale, input_index=index, plan=plan)
    if plan:
        if len(plan.counts) > 1:
            parts.append(plan.join())
        video = False
    if audio:
        parts += _trimmed("a", shared, input_index=len(pictures))
    if video or audio:
        count = len(shared.cuts)
        streams = ("v" if video else "") + ("a" if audio else "")
        inputs = "".join(f"[{stream}{i}]" for i in range(count) for stream in streams)
        outputs = "".join(f"[{stream}cat]" for stream in streams)
        parts.append(f"{inputs}concat=n={count}:v={int(video)}:a={int(audio)}{outputs}")
    return parts


def _chain(parts: list[str], label: str, filters: list[str], out: str) -> None:
    """Append ``label`` → ``filters`` → ``out`` to ``parts`` (``null`` when there are none)."""
    null = "anull" if out.startswith("[a") else "null"
    parts.append(f"{label}{','.join(filters) or null}{out}")


def _preview_scale(settings: VideoExportSettings) -> str:
    """Reduce frames before ffmpeg queues them for a later, out-of-order cut."""
    width, height = _PREVIEW_WIDTH, min(settings.height or PREVIEW_HEIGHT, PREVIEW_HEIGHT)
    if settings.rotation in (90, 270):
        width, height = height, width
    return (f"scale='min({width},iw)':'min({height},ih)':force_original_aspect_ratio=decrease:"
            "force_divisible_by=2:flags=bilinear")


def build_filter_graph(segments: tuple[Segment, ...], settings: VideoExportSettings,
                       has_audio: bool, *, preview: bool = False,
                       source_fps: float = 0.0) -> tuple[str, list[str]]:
    """The ``-filter_complex`` graph and the ``-map`` labels of its outputs."""
    segments = _merge_adjacent_video_cuts(segments, settings)
    plan = _FramePlan.for_cuts(segments, settings, source_fps)
    return _filter_graph(_InputWindow(segments), settings, has_audio, preview, (), plan)


def _filter_graph(shared: _InputWindow, settings: VideoExportSettings, has_audio: bool,
                  preview: bool, pictures: tuple[_InputWindow, ...],
                  plan: _FramePlan | None) -> tuple[str, list[str]]:
    duration_s = output_duration_s(shared.cuts, settings.speed)
    audio = settings.keeps_audio(has_audio)
    scale = _preview_scale(settings) if preview and settings.has_video else ""
    parts = _joined(shared, settings.has_video, audio, scale, pictures, plan)
    if scale:
        settings = replace(settings, height=0)
    maps: list[str] = []
    if settings.has_video:
        filters = video_filters(settings, duration_s, timed=plan is not None)
        if settings.fmt == FORMAT_GIF:
            _chain(parts, "[vcat]", filters, "[vpre]")
            parts.extend(("[vpre]split[g0][g1]",
                          "[g0]palettegen=stats_mode=diff[pal]",
                          "[g1][pal]paletteuse=dither=sierra2_4a[vout]"))
        else:
            _chain(parts, "[vcat]", filters, "[vout]")
        maps.append("[vout]")
    if audio:
        _chain(parts, "[acat]", audio_filters(settings, duration_s), "[aout]")
        maps.append("[aout]")
    return ";".join(parts), maps


def encoder_args(settings: VideoExportSettings, has_audio: bool, *,
                 preview: bool = False) -> list[str]:
    """Codec and container options for the output format."""
    audio = settings.keeps_audio(has_audio)
    bitrate = _AUDIO_BITRATE[settings.quality]
    if settings.fmt == FORMAT_MP4:
        args = ["-c:v", "libx264", "-preset", "veryfast" if preview else "medium",
                "-crf", str(_CRF[FORMAT_MP4][settings.quality])]
        if audio:
            args += ["-c:a", "aac", "-b:a", bitrate]
        return args + ["-movflags", "+faststart"]
    if settings.fmt == FORMAT_WEBM:
        args = ["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1",
                "-crf", str(_CRF[FORMAT_WEBM][settings.quality])]
        return args + (["-c:a", "libopus", "-b:a", bitrate] if audio else [])
    if settings.fmt == FORMAT_GIF:
        return ["-loop", "0"]
    return ["-c:a", "aac", "-b:a", bitrate]


def check_exportable(segments: tuple[Segment, ...], settings: VideoExportSettings,
                     probe: ProbeResult) -> None:
    """Raise :class:`VideoEditError` when the export cannot produce what is asked."""
    if not segments:
        raise VideoEditError("no segments to export")
    if settings.has_video and not probe.has_video:
        raise VideoEditError("the source has no picture")
    if settings.fmt == FORMAT_M4A and not settings.keeps_audio(probe.has_audio):
        raise VideoEditError("audio-only output needs sound that is not muted")


def export_command(ffmpeg: str, source: str, output: str, segments: tuple[Segment, ...],
                   settings: VideoExportSettings, probe: ProbeResult, *,
                   preview: bool = False) -> list[str]:
    """The whole ffmpeg command line of one export; see :func:`check_exportable`."""
    check_exportable(segments, settings, probe)
    segments = _merge_adjacent_video_cuts(segments, settings)
    shared = _InputWindow(segments)
    plan = _FramePlan.for_cuts(segments, settings, probe.fps)
    command = [ffmpeg, "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
               "-abort_on", "empty_output_stream", "-progress", "pipe:1", "-nostats"]
    audio = settings.keeps_audio(probe.has_audio)
    pictures = (_picture_windows(segments, preview=preview, audio=audio)
                if settings.has_video else ())
    if pictures or (preview and plan):
        # Keep source timestamps through trim. Rebasing each seek separately
        # rounds variable frame times and shifts audio at subsequent joins.
        command += ["-copyts", "-start_at_zero"]
    if pictures:
        for window in pictures:
            seek = window.seek_args(hold=plan is not None)
            command += ["-threads", "2", "-an", *seek, "-i", source]
        # Even a single seek can land past the last audio packet. Keep the
        # original audio timeline for both previews and exports.
        if audio:
            command += ["-vn", "-i", source]
    else:
        if preview:
            shared = _InputWindow.bounded(segments, picture=settings.has_video)
            command += shared.seek_args(hold=plan is not None)
            if not plan:
                shared = _InputWindow(shared.relative_cuts())
        command += ["-i", source]
    graph, maps = _filter_graph(shared, settings, probe.has_audio, preview, pictures, plan)
    command += ["-filter_complex", graph]
    for label in maps:
        command += ["-map", label]
    if settings.fmt == FORMAT_M4A:
        command.append("-vn")
    command += encoder_args(settings, probe.has_audio, preview=preview)
    return command + ["-f", MUXERS[settings.fmt], output]


def same_file(a: str, b: str) -> bool:
    """Whether paths ``a`` and ``b`` name one file (case and separators ignored on Windows)."""
    if os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b)):
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:   # either one missing: they cannot be the same existing file
        return False


def snapshot_name(source_stem: str, position_ms: int) -> str:
    """File name for a still taken at ``position_ms``: ``clip_frame_01-02-345.png``."""
    position_ms = max(0, int(position_ms))
    minutes, rest = divmod(position_ms, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{source_stem}_frame_{minutes:02d}-{seconds:02d}-{millis:03d}.png"


def progress_fraction(line: str, duration_s: float) -> float | None:
    """Share of the export done, from one ``-progress`` line; ``None`` for other lines.

    ffmpeg writes ``out_time_us`` (and, despite its name, ``out_time_ms``) in
    microseconds; ``progress=end`` is the last line of a finished run.
    """
    key, _, value = line.strip().partition("=")
    if key == "progress" and value == "end":
        return 1.0
    if key not in ("out_time_us", "out_time_ms") or duration_s <= 0:
        return None
    try:
        done = int(value) / _US_PER_S
    except ValueError:
        return None
    return max(0.0, min(1.0, done / duration_s))
