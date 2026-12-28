"""Segments and export settings of the Video Edit tab: pure data, no Qt.

A video is cut into an ordered list of :class:`Segment` ranges of the source;
the export joins them in list order. :class:`VideoExportSettings` holds every
change applied on export. Both round-trip through plain dicts so the settings
persist in ``user_setting.json``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

# A segment shorter than this is a slip of the mouse, not an edit.
MIN_SEGMENT_MS = 100

FORMAT_MP4 = "mp4"
FORMAT_WEBM = "webm"
FORMAT_GIF = "gif"
FORMAT_M4A = "m4a"
OUTPUT_FORMATS: tuple[str, ...] = (FORMAT_MP4, FORMAT_WEBM, FORMAT_GIF, FORMAT_M4A)
EXTENSIONS: dict[str, str] = {
    FORMAT_MP4: ".mp4", FORMAT_WEBM: ".webm", FORMAT_GIF: ".gif", FORMAT_M4A: ".m4a",
}
SPEEDS: tuple[float, ...] = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
ROTATIONS: tuple[int, ...] = (0, 90, 180, 270)
# Output heights; 0 keeps the source size.
HEIGHTS: tuple[int, ...] = (0, 2160, 1440, 1080, 720, 480, 360, 240)
# Output frame rates; 0 keeps the source rate.
FRAME_RATES: tuple[int, ...] = (0, 60, 30, 25, 24, 15, 12, 10)
QUALITIES: tuple[str, ...] = ("high", "medium", "low")
MAX_VOLUME_PERCENT = 200
MAX_FADE_S = 10.0
SETTINGS_KEY = "video_edit"


@dataclass(frozen=True)
class Segment:
    """One kept range of the source, ``[start_ms, end_ms)``."""

    start_ms: int
    end_ms: int

    @property
    def duration_ms(self) -> int:
        """Length of the range in milliseconds."""
        return self.end_ms - self.start_ms

    def contains(self, ms: int) -> bool:
        """Whether ``ms`` falls inside the range (the end is excluded)."""
        return self.start_ms <= ms < self.end_ms

    def to_dict(self) -> dict[str, int]:
        """Serialise to ``{"start_ms": …, "end_ms": …}``."""
        return {"start_ms": self.start_ms, "end_ms": self.end_ms}

    @classmethod
    def from_dict(cls, data: Any, duration_ms: int = 0) -> Segment | None:
        """Read a segment back; a malformed or too-short one gives ``None``."""
        if not isinstance(data, dict):
            return None
        start, end = data.get("start_ms"), data.get("end_ms")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (start, end)):
            return None
        return make_segment(start, end, duration_ms)


def make_segment(a_ms: int, b_ms: int, duration_ms: int = 0) -> Segment | None:
    """The segment between ``a_ms`` and ``b_ms`` in either order, clamped to the video.

    ``duration_ms <= 0`` means the length is unknown, so only 0 bounds it.
    A range shorter than :data:`MIN_SEGMENT_MS` after clamping gives ``None``.
    """
    start, end = sorted((int(a_ms), int(b_ms)))
    start = max(0, start)
    end = max(0, end)
    if duration_ms > 0:
        start = min(start, duration_ms)
        end = min(end, duration_ms)
    if end - start < MIN_SEGMENT_MS:
        return None
    return Segment(start, end)


def whole_video(duration_ms: int) -> tuple[Segment, ...]:
    """One segment spanning the whole video, or none when the length is unknown."""
    segment = make_segment(0, duration_ms, duration_ms)
    return (segment,) if segment is not None else ()


def total_duration_ms(segments: tuple[Segment, ...]) -> int:
    """Sum of the segments' lengths: the output length at normal speed."""
    return sum(segment.duration_ms for segment in segments)


def segment_index_at(segments: tuple[Segment, ...], ms: int, *,
                     selected: int = -1) -> int | None:
    """Prefer the selected range, then the first range holding ``ms``."""
    if 0 <= selected < len(segments) and segments[selected].contains(ms):
        return selected
    for index, segment in enumerate(segments):
        if segment.contains(ms):
            return index
    return None


def duplicate_segment(segments: tuple[Segment, ...], index: int) -> tuple[Segment, ...]:
    """Insert a second copy of the range immediately after the original."""
    if not 0 <= index < len(segments):
        return segments
    return segments[:index + 1] + segments[index:]


def remove_segment(segments: tuple[Segment, ...], index: int) -> tuple[Segment, ...]:
    """The list without the segment at ``index``; an index out of range changes nothing."""
    if not 0 <= index < len(segments):
        return segments
    return segments[:index] + segments[index + 1:]


def move_segment(segments: tuple[Segment, ...], index: int,
                 delta: int) -> tuple[tuple[Segment, ...], int]:
    """Move the segment at ``index`` by ``delta`` places; return the list and its new index.

    The move stops at either end; an index out of range changes nothing.
    """
    if not 0 <= index < len(segments):
        return segments, index
    target = max(0, min(len(segments) - 1, index + delta))
    items = list(segments)
    items.insert(target, items.pop(index))
    return tuple(items), target


def split_segments(segments: tuple[Segment, ...], at_ms: int, *,
                   index: int | None = None) -> tuple[Segment, ...]:
    """Split only the given segment. Omit ``index`` to choose the first one holding ``at_ms``.

    Nothing changes when no segment holds it, or when either part would be
    shorter than :data:`MIN_SEGMENT_MS`.
    """
    if index is None:
        index = segment_index_at(segments, at_ms)
    if index is None or not 0 <= index < len(segments) or not segments[index].contains(at_ms):
        return segments
    segment = segments[index]
    first = make_segment(segment.start_ms, at_ms)
    second = make_segment(at_ms, segment.end_ms)
    if first is None or second is None:
        return segments
    return segments[:index] + (first, second) + segments[index + 1:]


def _choice(value: Any, allowed: tuple, default: Any) -> Any:
    """``value`` when it is one of ``allowed`` (bools never pass for numbers), else ``default``."""
    if isinstance(value, bool) and not isinstance(default, bool):
        return default
    return value if value in allowed else default


def _flag(value: Any, default: bool) -> bool:
    """``value`` when it is a real bool (``1`` and ``"yes"`` are not), else ``default``."""
    return value if isinstance(value, bool) else default


def _number(value: Any, low: float, high: float, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return max(low, min(high, float(value)))


@dataclass(frozen=True)
class VideoExportSettings:
    """Everything the export changes: format, speed, geometry, quality and sound."""

    fmt: str = FORMAT_MP4
    speed: float = 1.0
    rotation: int = 0
    flip_h: bool = False
    flip_v: bool = False
    height: int = 0
    fps: int = 0
    quality: str = "medium"
    mute: bool = False
    volume: int = 100
    fade_in_s: float = 0.0
    fade_out_s: float = 0.0

    @property
    def has_video(self) -> bool:
        """Whether the output carries a picture (everything but audio-only)."""
        return self.fmt != FORMAT_M4A

    def keeps_audio(self, source_has_audio: bool) -> bool:
        """Whether the output has sound: the source has some, kept, in a format that holds it."""
        return source_has_audio and not self.mute and self.fmt != FORMAT_GIF

    @property
    def extension(self) -> str:
        """File extension of the output format, with the dot."""
        return EXTENSIONS[self.fmt]

    def with_changes(self, **changes: Any) -> VideoExportSettings:
        """A copy with ``changes`` applied, then validated like :meth:`from_dict`."""
        return VideoExportSettings.from_dict({**self.to_dict(), **changes})

    def to_dict(self) -> dict[str, Any]:
        """Serialise for ``user_setting.json``."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> VideoExportSettings:
        """Read settings back; a missing, malformed or out-of-range value takes its default."""
        base = cls()
        if not isinstance(data, dict):
            return base
        return cls(
            fmt=_choice(data.get("fmt"), OUTPUT_FORMATS, base.fmt),
            speed=float(_choice(data.get("speed"), SPEEDS, base.speed)),
            rotation=int(_choice(data.get("rotation"), ROTATIONS, base.rotation)),
            flip_h=_flag(data.get("flip_h"), base.flip_h),
            flip_v=_flag(data.get("flip_v"), base.flip_v),
            height=int(_choice(data.get("height"), HEIGHTS, base.height)),
            fps=int(_choice(data.get("fps"), FRAME_RATES, base.fps)),
            quality=_choice(data.get("quality"), QUALITIES, base.quality),
            mute=_flag(data.get("mute"), base.mute),
            volume=int(_number(data.get("volume"), 0, MAX_VOLUME_PERCENT, base.volume)),
            fade_in_s=_number(data.get("fade_in_s"), 0.0, MAX_FADE_S, base.fade_in_s),
            fade_out_s=_number(data.get("fade_out_s"), 0.0, MAX_FADE_S, base.fade_out_s),
        )


def ms_to_x(ms: int, duration_ms: int, width: int) -> int:
    """Horizontal pixel of ``ms`` on a timeline ``width`` pixels wide."""
    if duration_ms <= 0 or width <= 0:
        return 0
    ms = max(0, min(duration_ms, int(ms)))
    return round(ms * (width - 1) / duration_ms)


def x_to_ms(x: float, duration_ms: int, width: int) -> int:
    """Position in ms under pixel ``x`` of a timeline ``width`` pixels wide, clamped."""
    if duration_ms <= 0 or width <= 1:
        return 0
    x = max(0.0, min(float(width - 1), float(x)))
    return round(x * duration_ms / (width - 1))


def format_time_ms(ms: int) -> str:
    """``m:ss.mmm`` (``h:mm:ss.mmm`` past an hour) for a position; negative is 0."""
    ms = max(0, int(ms))
    seconds, millis = divmod(ms, 1000)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}.{millis:03d}"
    return f"{minutes}:{seconds:02d}.{millis:03d}"
