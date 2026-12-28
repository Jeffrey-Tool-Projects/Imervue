"""Choose source ranges and export settings for a preview of the finished edit."""
from __future__ import annotations

from dataclasses import dataclass, replace

from Imervue.video_edit.ffmpeg_command import GIF_DEFAULT_FPS, PREVIEW_HEIGHT, VideoEditError
from Imervue.video_edit.project import (
    FORMAT_GIF,
    FORMAT_MP4,
    Segment,
    VideoExportSettings,
    total_duration_ms,
)

PREVIEW_MS = 30_000


@dataclass(frozen=True)
class PreviewPlan:
    """Source ranges to render and the interval they cover on the output timeline."""

    segments: tuple[Segment, ...]
    settings: VideoExportSettings
    start_ms: int
    end_ms: int
    total_ms: int

    @property
    def is_partial(self) -> bool:
        """Whether the preview covers only part of the output."""
        return self.start_ms > 0 or self.end_ms < self.total_ms


def output_timeline(segments: tuple[Segment, ...], speed: float) -> tuple[Segment, ...]:
    """Place each numbered cut on the playback timeline, rounding only at joins."""
    intervals = []
    source = start = 0
    for segment in segments:
        source += segment.duration_ms
        end = round(source / speed)
        intervals.append(Segment(start, end))
        start = end
    return tuple(intervals)


def _slice_joined_segments(segments: tuple[Segment, ...], start: int,
                           end: int) -> tuple[Segment, ...]:
    kept = []
    cursor = 0
    for segment in segments:
        left = max(0, start - cursor)
        right = min(segment.duration_ms, end - cursor)
        if left < right:
            kept.append(Segment(segment.start_ms + left, segment.start_ms + right))
        cursor += segment.duration_ms
        if cursor >= end:
            break
    return tuple(kept)


def preview_plan(segments: tuple[Segment, ...], settings: VideoExportSettings, *,
                 at_ms: int | None = None) -> PreviewPlan:
    """Preview the whole edit or a window around an output position, including fades."""
    source_ms = total_duration_ms(segments)
    if source_ms <= 0:
        raise VideoEditError("no segments to preview")
    if settings.speed <= 0:
        raise VideoEditError("speed must be positive")

    total = round(source_ms / settings.speed)
    start, end = 0, total
    if at_ms is not None and total > PREVIEW_MS:
        start = max(0, min(at_ms - PREVIEW_MS // 2, total - PREVIEW_MS))
        end = start + PREVIEW_MS
        source_end_ms = source_ms if end == total else round(end * settings.speed)
        source_start_ms = source_end_ms - round(PREVIEW_MS * settings.speed)
        if start < round(settings.fade_in_s * 1000):
            start = source_start_ms = 0
        if total - end < round(settings.fade_out_s * 1000):
            end, source_end_ms = total, source_ms
        segments = _slice_joined_segments(segments, source_start_ms, source_end_ms)

    preview = replace(settings, quality="low",
                      fade_in_s=settings.fade_in_s if start == 0 else 0.0,
                      fade_out_s=settings.fade_out_s if end == total else 0.0)
    if settings.has_video:
        gif = settings.fmt == FORMAT_GIF
        preview = replace(preview, fmt=FORMAT_MP4,
                          height=min(settings.height or PREVIEW_HEIGHT, PREVIEW_HEIGHT),
                          fps=settings.fps or (GIF_DEFAULT_FPS if gif else 0),
                          mute=settings.mute or gif)
    return PreviewPlan(tuple(segments), preview, start, end, total)
