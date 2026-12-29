"""Turn a recorded Paint time-lapse into the frames and ffmpeg command of a video.

Pure: no Qt and no process. The frames are spaced (:func:`plan_stops`) by how
much was drawn, so the drawing advances evenly however fast or slowly each
part was painted, or by the painting time, so that it shows. They are raw RGB
for ffmpeg's input, one at a time, so a long video never has to fit in memory.
"""
from __future__ import annotations

import io
import math
from bisect import bisect_right
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass
from itertools import chain, tee
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from Imervue.paint.timelapse_store import BrushMark, Change, TimelapseStore
from Imervue.video_edit.ffmpeg_command import MUXERS, encoder_args
from Imervue.video_edit.project import (
    EXTENSIONS,
    FORMAT_GIF,
    FORMAT_MP4,
    FORMAT_WEBM,
    QUALITIES,
    VideoExportSettings,
)

__all__ = [
    "EXTENSIONS", "FORMATS", "FORMAT_GIF", "FORMAT_MP4", "FORMAT_WEBM", "PACES", "PACE_EVEN",
    "PACE_PAINTED", "QUALITIES", "FrameMaker", "PreviewClip", "TimelapseSettings", "default_length",
    "encode_command", "entry_shares", "estimated_bytes", "gif_palette", "make_preview",
    "output_size", "plan_stops", "rates_for", "video_frames",
]

FORMATS = (FORMAT_MP4, FORMAT_WEBM, FORMAT_GIF)
#: The same length of drawing every frame, or the same painting time.
PACE_EVEN, PACE_PAINTED = "even", "painted"
PACES = (PACE_EVEN, PACE_PAINTED)
VIDEO_RATES = (24, 30, 60)
# GIF counts time in hundredths of a second, and players slow down shorter ones.
GIF_RATES = (10, 15, 25)
#: Longest side in pixels; 0 keeps the canvas size.
SIDES = (0, 3840, 2560, 1920, 1280, 960, 640)
# Long enough for any painting at its own speed; the disk is the real limit.
MIN_LENGTH_S, MAX_LENGTH_S = 1.0, 100 * 3600.0
MAX_HOLD_S = 60.0
_DEFAULT_LENGTH_S = 30.0
_SHORTEST_DEFAULT_S = 5.0
_WHITE = (255, 255, 255)
_BLACK = (0, 0, 0)
_MIN_MARK_RADIUS = 3.0
_GIF_COLORS = 256
_PALETTE_SIDE = 16
_PALETTE_SAMPLES = 6
_SAMPLE_SIDE = 512
_PLAN_BATCH = 4096
_PREVIEW_SIDE = 384
_PREVIEW_FRAMES = 60
# What makes the size of a video: whole pictures this many frames apart (the encoders'
# own habit; a GIF has one), by quality and beside a good JPEG, and the changes between
# them, beside their lossless pieces. Measured with real exports.
_FRAMES_PER_PICTURE = {FORMAT_MP4: 250, FORMAT_WEBM: 128}
_PICTURE_SHARE = {"high": 1.3, "medium": 1.0, "low": 0.6}
_GIF_PICTURE_SHARE = 2.5
# ffmpeg still writes a one-pixel image and a delay for an unchanged frame.
_GIF_FRAME_BYTES = 25
_CHANGE_SHARE = 0.5
# Without the tags players guess, and SD sizes come out in other colours than HD.
_TO_YUV = ("scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
           "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")


def _number(value: Any, low: float, high: float, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return min(high, max(low, float(value)))


def rates_for(fmt: str) -> tuple[int, ...]:
    """The frame rates *fmt* is offered with."""
    return GIF_RATES if fmt == FORMAT_GIF else VIDEO_RATES


@dataclass(frozen=True)
class TimelapseSettings:
    """What the video should be; lengths are in seconds."""

    fmt: str = FORMAT_MP4
    length_s: float = _DEFAULT_LENGTH_S
    hold_s: float = 3.0
    fps: int = 30
    side: int = 1920
    quality: str = "high"
    show_brush: bool = False
    pace: str = PACE_EVEN

    @property
    def drawing_frames(self) -> int:
        """Frames the drawing takes, at least its start and its end."""
        return max(2, round(self.length_s * self.fps))

    @property
    def frames(self) -> int:
        """All frames, the finished picture's included."""
        return self.drawing_frames + round(self.hold_s * self.fps)

    def to_dict(self) -> dict[str, Any]:
        """Serialise for ``user_setting.json``."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> TimelapseSettings:
        """Read settings back; a missing or impossible value takes its default."""
        base = cls()
        data = data if isinstance(data, dict) else {}
        fmt = data.get("fmt") if data.get("fmt") in FORMATS else base.fmt
        rates = rates_for(fmt)
        return cls(
            fmt=fmt,
            length_s=_number(data.get("length_s"), MIN_LENGTH_S, MAX_LENGTH_S, base.length_s),
            hold_s=_number(data.get("hold_s"), 0.0, MAX_HOLD_S, base.hold_s),
            fps=data.get("fps") if data.get("fps") in rates else rates[1],
            side=data.get("side") if data.get("side") in SIDES else base.side,
            quality=data.get("quality") if data.get("quality") in QUALITIES else base.quality,
            show_brush=data.get("show_brush") is True,
            pace=data.get("pace") if data.get("pace") in PACES else base.pace,
        )


def default_length(painting_s: float) -> float:
    """Half a minute, or less when the painting itself was shorter."""
    return min(_DEFAULT_LENGTH_S, max(_SHORTEST_DEFAULT_S, round(painting_s)))


def output_size(canvas: tuple[int, int], side: int) -> tuple[int, int]:
    """*canvas* made to fit *side* (never enlarged), in the even sizes the encoders need."""
    scale = min(1.0, side / max(canvas)) if side else 1.0
    width, height = (max(2, round(edge * scale / 2) * 2) for edge in canvas)
    return width, height


def entry_shares(changes: Sequence[Change], pace: str) -> list[float]:
    """What each entry takes of the video: the length drawn, or the painting time until it."""
    if pace != PACE_PAINTED:
        return [change.length for change in changes]
    times = [change.at for change in changes]
    return [now - before for before, now in zip(times[:1] + times, times, strict=False)]


def plan_stops(shares: Sequence[float], frames: int) -> np.ndarray:
    """How many recorded entries each of *frames* video frames shows.

    The first frame is the starting canvas and the last the finished one; in
    between every frame adds the same amount of *shares* (:func:`entry_shares`).
    """
    return next(_stop_batches(shares, frames, max(1, frames)), np.empty(0, dtype=np.int32))


def _stop_batches(shares: Sequence[float], frames: int, batch: int,
                  samples: tuple[int, ...] | None = None) -> Iterator[np.ndarray]:
    if not shares:
        return
    drawn = np.cumsum(np.asarray(shares, dtype=np.float64))
    drawn -= drawn[0]
    frames = max(1, frames)
    step = float(drawn[-1]) / max(1, frames - 1)
    count = frames if samples is None else len(samples)
    for start in range(0, count, batch):
        end = min(start + batch, count)
        indices = (np.arange(start, end, dtype=np.float64) if samples is None
                   else np.asarray(samples[start:end], dtype=np.float64))
        stops = np.searchsorted(drawn, indices * step, side="right").astype(np.int32)
        if end == count:
            stops[-1] = len(shares)
        yield stops


def estimated_bytes(store: TimelapseStore, settings: TimelapseSettings) -> int:
    """About how large the video will be; right to a factor of a few, more often too much."""
    canvas = store.canvas_size
    width, height = output_size(canvas, settings.side)
    pixels = width * height
    overhead = 0
    if settings.fmt == FORMAT_GIF:
        pictures, share = 1, _GIF_PICTURE_SHARE
        overhead = settings.frames * _GIF_FRAME_BYTES
    else:
        pictures = 1 + settings.frames // _FRAMES_PER_PICTURE[settings.fmt]
        share = _PICTURE_SHARE[settings.quality]
    picture = pixels * store.detail * share
    area = canvas[0] * canvas[1]
    limit = area * store.detail * share / _CHANGE_SHARE
    between = store.change_bytes(limit) * _CHANGE_SHARE * pixels / area
    # Changes that share a frame cover each other.
    return overhead + round(pictures * picture + min(between, settings.drawing_frames * picture))


class FrameMaker:
    """Fits canvases, whatever their size, into one video frame."""

    def __init__(self, size: tuple[int, int], final_canvas: tuple[int, int]) -> None:
        self._size = size
        self._final = final_canvas

    def _place(self, canvas: tuple[int, int]) -> tuple[int, int, int, int]:
        """Where *canvas* goes: ``(x, y, width, height)``, centred when its shape differs."""
        width, height = self._size
        if canvas == self._final:
            return 0, 0, width, height
        scale = min(width / canvas[0], height / canvas[1])
        w, h = (max(1, round(edge * scale)) for edge in canvas)
        return (width - w) // 2, (height - h) // 2, w, h

    def frame(self, canvas: np.ndarray, brush: BrushMark | None = None) -> bytes:
        """Raw RGB of one frame, with a ring where the brush is when *brush* is given."""
        size = canvas.shape[1], canvas.shape[0]
        x, y, width, height = self._place(size)
        picture = Image.fromarray(canvas)
        if (width, height) != size:
            # Area averaging keeps thin lines from flickering as others are added.
            picture = picture.resize((width, height), Image.Resampling.BOX)
        if (width, height) != self._size:
            page = Image.new("RGB", self._size, _WHITE)
            page.paste(picture, (x, y))
            picture = page
        if brush is not None:
            _draw_ring(picture, brush, (x, y), width / size[0])
        return picture.tobytes()


def _draw_ring(picture: Image.Image, brush: BrushMark, offset: tuple[int, int],
               scale: float) -> None:
    """The brush outline: black inside white, so it shows on any colour."""
    cx, cy = offset[0] + brush.x * scale, offset[1] + brush.y * scale
    radius = max(_MIN_MARK_RADIUS, brush.radius * scale)
    draw = ImageDraw.Draw(picture)
    for grow, colour in ((1.0, _WHITE), (0.0, _BLACK)):
        reach = radius + grow
        draw.ellipse((cx - reach, cy - reach, cx + reach, cy + reach), outline=colour)


def video_frames(store: TimelapseStore, settings: TimelapseSettings, *,
                 cancelled: Callable[[], bool] | None = None) -> Iterator[bytes]:
    """Every frame of the video in order, the finished picture held at the end."""
    if not store.changes:
        return
    size = output_size(store.canvas_size, settings.side)
    yield from _render_frames(store, settings, size, cancelled)


@dataclass(frozen=True)
class PreviewClip:
    """Small RGB frames indexed by their positions in the exported video."""

    size: tuple[int, int]
    positions: tuple[int, ...]
    frames: tuple[bytes, ...]

    def frame_at(self, index: int) -> bytes:
        """The latest available sample at or before the requested frame."""
        return self.frames[max(0, bisect_right(self.positions, index) - 1)]


def make_preview(store: TimelapseStore, settings: TimelapseSettings, *,
                 progress: Callable[[int, int], None] | None = None,
                 cancelled: Callable[[], bool] | None = None) -> PreviewClip | None:
    """Sample the drawing from start to finish and keep one clean frame for the hold."""
    if not store.changes:
        return None
    size = output_size(output_size(store.canvas_size, settings.side), _PREVIEW_SIDE)
    drawing = settings.drawing_frames
    count = min(drawing, _PREVIEW_FRAMES)
    samples = tuple(round(i * (drawing - 1) / (count - 1)) for i in range(count))
    positions = samples + (drawing,) if settings.frames > drawing else samples
    frames = []
    for frame in _render_frames(store, settings, size, cancelled, samples):
        frames.append(frame)
        if progress:
            progress(len(frames), len(positions))
    return PreviewClip(size, positions, tuple(frames))


def _render_frames(store: TimelapseStore, settings: TimelapseSettings, size: tuple[int, int],
                   cancelled: Callable[[], bool] | None,
                   samples: tuple[int, ...] | None = None) -> Iterator[bytes]:
    shares = entry_shares(store.changes, settings.pace)
    batches = _stop_batches(shares, settings.drawing_frames, _PLAN_BATCH, samples)
    stops, replay_stops = tee(chain.from_iterable(batches))
    maker = FrameMaker(size, store.canvas_size)
    data, shown = b"", 0
    canvases = store.replay(replay_stops, cancelled=cancelled)
    for stop, canvas in zip(stops, canvases, strict=True):
        if stop != shown:
            brush = store.changes[stop - 1].brush if settings.show_brush else None
            data, shown = maker.frame(canvas, brush), stop
        yield data
    hold = settings.frames - settings.drawing_frames
    if hold and settings.show_brush:
        data = maker.frame(canvas)
    for _ in range(hold if samples is None else min(hold, 1)):
        yield data


def gif_palette(store: TimelapseStore, *, cancelled: Callable[[], bool] | None = None) -> bytes:
    """A 16x16 PNG of the colours the recording needs, taken from moments across it.

    ffmpeg can choose a palette itself, but only by holding every frame of the
    video in memory first.
    """
    count = len(store.changes)
    stops = sorted({max(1, round(count * (i + 1) / _PALETTE_SAMPLES))
                    for i in range(_PALETTE_SAMPLES)})
    samples = []
    for canvas in store.replay(stops, cancelled=cancelled):
        step = max(1, math.ceil(max(canvas.shape[:2]) / _SAMPLE_SIDE))
        samples.append(canvas[::step, ::step].reshape(-1, 3).copy())
    pixels = np.concatenate(samples)
    # The last entry stays transparent: the encoder marks unchanged pixels with it.
    quantized = Image.fromarray(pixels[None]).quantize(_GIF_COLORS - 1)
    colours = np.array(quantized.getpalette()[:3 * (_GIF_COLORS - 1)], dtype=np.uint8)
    table = np.zeros((_GIF_COLORS, 4), dtype=np.uint8)
    filled = colours.reshape(-1, 3)
    table[:len(filled), :3] = filled
    table[len(filled):, :3] = filled[-1]
    table[:-1, 3] = 255
    table[-1] = 0
    packed = io.BytesIO()
    Image.fromarray(table.reshape((_PALETTE_SIDE, _PALETTE_SIDE, 4))).save(packed, format="PNG")
    return packed.getvalue()


def encode_command(ffmpeg: str, output: str, size: tuple[int, int],
                   settings: TimelapseSettings, palette: str = "") -> list[str]:
    """The ffmpeg run that reads raw RGB frames on its standard input."""
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pixel_format", "rgb24",
               "-video_size", f"{size[0]}x{size[1]}",
               "-framerate", str(settings.fps), "-i", "pipe:0"]
    if settings.fmt == FORMAT_GIF:
        command += ["-i", palette, "-filter_complex",
                    "[0:v][1:v]paletteuse=dither=sierra2_4a:diff_mode=rectangle"]
    else:
        command += ["-vf", _TO_YUV]
    encoder = encoder_args(VideoExportSettings(fmt=settings.fmt, quality=settings.quality), False)
    return [*command, *encoder, "-f", MUXERS[settings.fmt], output]
