"""Remember each video's cut list between sessions.

New entries keep the source's file identity, size and nanosecond timestamp.
Older entries have only a size and a floating-point modification time.
"""
from __future__ import annotations

import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
from Imervue.video_edit.file_state import FileState, source_file_state
from Imervue.video_edit.project import Segment

CUT_LISTS_KEY = "video_cut_lists"
MAX_REMEMBERED = 50


def _key(path: str) -> str | None:
    try:
        return os.path.normcase(str(Path(path).resolve()))
    except (OSError, RuntimeError, ValueError):
        return None


def _legacy_mtime(state: FileState) -> float:
    # Match stat.st_mtime without rounding the entire nanosecond count to a float.
    seconds, ns = divmod(state.mtime_ns, 1_000_000_000)
    return seconds + ns / 1_000_000_000


def _matches(entry: dict, state: FileState) -> bool:
    if type(entry.get("mtime")) not in (int, float) or entry["mtime"] != _legacy_mtime(state):
        return False
    if entry.keys().isdisjoint({"device", "inode", "mtime_ns"}):
        return type(entry.get("size")) is int and entry["size"] == state.size
    # A partial new stamp must never be treated as a legacy entry.
    return all(type(entry.get(key)) is int and entry[key] == value
               for key, value in asdict(state).items())


def _stored() -> dict[str, Any]:
    value = user_setting_dict.get(CUT_LISTS_KEY)
    return value if isinstance(value, dict) else {}


def remember_cut_list(path: str, segments: tuple[Segment, ...], *,
                      expected: FileState | None = None) -> bool:
    """Save or clear the cuts only for the expected source. Return whether it succeeded."""
    key = _key(path)
    state = source_file_state(path)
    if key is None or state is None or (expected is not None and state != expected):
        return False
    stored = dict(_stored())
    stored.pop(key, None)
    if segments:
        stored[key] = {**asdict(state), "mtime": _legacy_mtime(state),
                       "segments": [segment.to_dict() for segment in segments]}
    while len(stored) > MAX_REMEMBERED:
        stored.pop(next(iter(stored)))
    user_setting_dict[CUT_LISTS_KEY] = stored
    schedule_save()
    return True


def remembered_cut_list(path: str, duration_ms: int, *,
                        state: FileState | None = None) -> tuple[Segment, ...]:
    """Restore cuts, upgrading legacy metadata only after a verified probe."""
    stored = _stored()
    if not stored:
        return ()
    key = _key(path)
    entry = stored.get(key) if key is not None else None
    if not isinstance(entry, dict):
        return ()
    observed = state or source_file_state(path)
    if observed is None or not _matches(entry, observed):
        return ()
    raw = entry.get("segments")
    if not isinstance(raw, list):
        return ()
    segments = tuple(Segment.from_dict(item, duration_ms) for item in raw)
    if not segments or any(segment is None for segment in segments):
        return ()
    if state is not None and "inode" not in entry:
        if source_file_state(path) != state:
            return ()
        user_setting_dict[CUT_LISTS_KEY] = {**stored, key: {**entry, **asdict(state)}}
        schedule_save()
    return segments
