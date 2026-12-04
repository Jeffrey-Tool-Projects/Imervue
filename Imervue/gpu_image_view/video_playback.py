"""Pure playback arithmetic for the in-viewer video player.

Everything the :mod:`Imervue.gpu_image_view.video_player` overlay computes that
does not need Qt lives here: timecode text, seek and speed stepping, volume
from the mouse wheel, the letterbox rectangle a frame is drawn into, and the
persisted player preferences (volume, mute, loop). Kept Qt-free so it is
tested without a media backend.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Speeds offered by the speed keys, slowest to fastest; 1.0 is normal speed.
PLAYBACK_RATES: tuple[float, ...] = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
NORMAL_RATE = 1.0
# How far one seek key press jumps, in milliseconds.
SEEK_STEP_MS = 5000
# Volume change for one wheel notch (120 eighths of a degree).
_WHEEL_NOTCH = 120
WHEEL_VOLUME_STEP = 0.05
DEFAULT_VOLUME = 0.8
SETTINGS_KEY = "video_player"

_MS_PER_SECOND = 1000
_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = 3600


def format_timecode(ms: int) -> str:
    """Return ``m:ss`` (or ``h:mm:ss`` past an hour) for a position in ms; negative is 0."""
    total = max(0, int(ms)) // _MS_PER_SECOND
    hours, rest = divmod(total, _SECONDS_PER_HOUR)
    minutes, seconds = divmod(rest, _SECONDS_PER_MINUTE)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def position_text(position_ms: int, duration_ms: int) -> str:
    """Return the ``position / duration`` label shown beside the seek bar."""
    return f"{format_timecode(position_ms)} / {format_timecode(duration_ms)}"


def clamp_position(ms: int, duration_ms: int) -> int:
    """Clamp a seek target into ``[0, duration]``; an unknown duration (<= 0) only floors at 0."""
    ms = max(0, int(ms))
    if duration_ms <= 0:
        return ms
    return min(ms, int(duration_ms))


def seek_target(position_ms: int, delta_ms: int, duration_ms: int) -> int:
    """Return where a relative seek of ``delta_ms`` from ``position_ms`` lands."""
    return clamp_position(int(position_ms) + int(delta_ms), duration_ms)


def step_rate(current: float, steps: int) -> float:
    """Move ``steps`` places along :data:`PLAYBACK_RATES` from the rate nearest ``current``.

    The result stays within the slowest and fastest offered rate, so pressing
    "faster" at the top keeps the top speed.
    """
    nearest = min(range(len(PLAYBACK_RATES)),
                  key=lambda i: abs(PLAYBACK_RATES[i] - current))
    index = max(0, min(len(PLAYBACK_RATES) - 1, nearest + int(steps)))
    return PLAYBACK_RATES[index]


def clamp_volume(volume: float) -> float:
    """Clamp a linear volume into ``[0.0, 1.0]``."""
    return max(0.0, min(1.0, float(volume)))


def volume_after_wheel(volume: float, angle_delta_y: int) -> float:
    """Return the volume after a wheel turn of ``angle_delta_y`` eighths of a degree."""
    notches = angle_delta_y / _WHEEL_NOTCH
    return round(clamp_volume(volume + notches * WHEEL_VOLUME_STEP), 4)


def letterbox_rect(src_size: tuple[int, int],
                   dst_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """Return ``(x, y, w, h)`` fitting a ``src`` frame inside ``dst``, centred, aspect kept.

    An empty source or destination yields an empty rectangle at the origin.
    """
    src_w, src_h = src_size
    dst_w, dst_h = dst_size
    if src_w <= 0 or src_h <= 0 or dst_w <= 0 or dst_h <= 0:
        return 0, 0, 0, 0
    scale = min(dst_w / src_w, dst_h / src_h)
    width = max(1, round(src_w * scale))
    height = max(1, round(src_h * scale))
    return (dst_w - width) // 2, (dst_h - height) // 2, width, height


def player_is_stale(player_path: str | None, shown_path: str | None, *,
                    grid_mode: bool, has_image: bool, loading: bool) -> bool:
    """Whether a playing video no longer belongs on screen and must be stopped.

    True when the viewer now shows another path, or went back to the tile
    wall with no deep-zoom image shown or loading (deleting the last image
    takes that route without clearing the deep-zoom path).
    """
    if player_path is None:
        return False
    if shown_path != player_path:
        return True
    return grid_mode and not has_image and not loading


@dataclass(frozen=True)
class VideoPlayerPrefs:
    """Player preferences kept across sessions: volume, mute and loop."""

    volume: float = DEFAULT_VOLUME
    muted: bool = False
    loop: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Serialise for ``user_setting.json``."""
        return {"volume": self.volume, "muted": self.muted, "loop": self.loop}

    @classmethod
    def from_dict(cls, data: Any) -> VideoPlayerPrefs:
        """Read prefs back; a missing, malformed or out-of-range value falls back to its default."""
        if not isinstance(data, dict):
            return cls()
        volume = data.get("volume", DEFAULT_VOLUME)
        if isinstance(volume, bool) or not isinstance(volume, (int, float)):
            volume = DEFAULT_VOLUME
        muted = data.get("muted", False)
        loop = data.get("loop", True)
        return cls(
            volume=clamp_volume(volume),
            muted=muted if isinstance(muted, bool) else False,
            loop=loop if isinstance(loop, bool) else True,
        )
