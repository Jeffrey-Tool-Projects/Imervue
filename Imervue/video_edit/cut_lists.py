"""Remember each video's cut list between sessions.

A cut list lived only as long as the Video Edit tab held that video: opening
another one, or restarting, lost every segment. The list is now kept per
source file in ``user_setting_dict["video_cut_lists"]`` and restored when the
same, unchanged file is opened again (its size and modification time must
match, so an edited or replaced video starts over).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
from Imervue.video_edit.project import Segment

CUT_LISTS_KEY = "video_cut_lists"
MAX_REMEMBERED = 50


def _key(path: str) -> str:
    return os.path.normcase(str(Path(path).resolve()))


def _stamp(path: str) -> tuple[int, float] | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return stat.st_size, stat.st_mtime


def _stored() -> dict[str, Any]:
    value = user_setting_dict.get(CUT_LISTS_KEY)
    return value if isinstance(value, dict) else {}


def remember_cut_list(path: str, segments: tuple[Segment, ...]) -> None:
    """Keep *segments* for *path*; an empty list forgets it. The oldest past 50 are dropped."""
    stored = dict(_stored())
    key = _key(path)
    stored.pop(key, None)
    stamp = _stamp(path)
    if segments and stamp is not None:
        stored[key] = {"size": stamp[0], "mtime": stamp[1],
                       "segments": [segment.to_dict() for segment in segments]}
    while len(stored) > MAX_REMEMBERED:
        stored.pop(next(iter(stored)))
    user_setting_dict[CUT_LISTS_KEY] = stored
    schedule_save()


def remembered_cut_list(path: str, duration_ms: int) -> tuple[Segment, ...]:
    """The cut list kept for *path*, or ``()`` if none, the file changed, or it is malformed."""
    entry = _stored().get(_key(path))
    stamp = _stamp(path)
    if not isinstance(entry, dict) or stamp is None:
        return ()
    if entry.get("size") != stamp[0] or entry.get("mtime") != stamp[1]:
        return ()
    raw = entry.get("segments")
    if not isinstance(raw, list):
        return ()
    segments = tuple(Segment.from_dict(item, duration_ms) for item in raw)
    if not segments or any(segment is None for segment in segments):
        return ()
    return segments
