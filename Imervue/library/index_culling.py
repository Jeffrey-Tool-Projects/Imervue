"""Pick/reject persistence and ordered image filtering."""
from __future__ import annotations

import time
from collections.abc import Iterable

from Imervue.library import index_connection as db
from Imervue.library.index_snapshot import _query_connection
from Imervue.library.index_snapshot import _read_snapshot, write_batch


CULL_PICK = "pick"


CULL_REJECT = "reject"


CULL_UNFLAGGED = "unflagged"


_VALID_CULL = {CULL_PICK, CULL_REJECT, CULL_UNFLAGGED}

# Bumped by every cull write, so a painter can cache the flags between frames.
_revision = 0
_states_cache: tuple[tuple, float, dict[str, str]] | None = None
# Other writers (renames, XMP imports) bypass the revision; the cache expires anyway.
_CACHE_SECONDS = 1.0


def set_cull_state(path: str, state: str) -> None:
    if state not in _VALID_CULL:
        raise ValueError(f"invalid culling state: {state}")
    global _revision
    _revision += 1
    with db._lock:
        c = db.conn()
        if state == CULL_UNFLAGGED:
            c.execute("DELETE FROM culling WHERE path = ?", (str(path),))
            return
        c.execute(
            "INSERT INTO culling(path, state) VALUES(?, ?)"
            " ON CONFLICT(path) DO UPDATE SET state=excluded.state",
            (str(path), state),
        )


def flag_unflagged(paths: Iterable[str], state: str) -> list[str]:
    """Give *state* to each of *paths* that has no pick / reject yet; return those flagged.

    The automatic culls (blurry, low quality, sharpest of a similar group) go
    through here so they never overrule the user: a photo marked by hand as a
    pick used to be turned into a reject, and then deleted with the rejects.
    """
    if state not in _VALID_CULL:
        raise ValueError(f"invalid culling state: {state}")
    flagged: list[str] = []
    with write_batch():
        for path in dict.fromkeys(str(p) for p in paths):
            if get_cull_state(path) == CULL_UNFLAGGED:
                set_cull_state(path, state)
                flagged.append(path)
    return flagged


def cull_states() -> dict[str, str]:
    """``{path: "pick" | "reject"}`` for every flagged image, read once per cull change.

    The thumbnail wall paints a pick / reject badge on every tile each frame;
    this keeps that to one query after each change instead of one per frame.
    """
    global _states_cache
    key = (_revision, str(db.get_db_path()))
    now = time.monotonic()
    cached = _states_cache
    if cached is not None and cached[0] == key and now - cached[1] < _CACHE_SECONDS:
        return cached[2]
    states = _all_cull_states()
    _states_cache = (key, now, states)
    return states


@_read_snapshot
def _all_cull_states() -> dict[str, str]:
    rows = _query_connection().execute("SELECT path, state FROM culling").fetchall()
    return {r["path"]: r["state"] for r in rows}


def forget_cull_cache() -> None:
    """Drop the cached flags (the database was switched or rewritten elsewhere)."""
    global _states_cache
    _states_cache = None


@_read_snapshot
def get_cull_state(path: str) -> str:
    row = _query_connection().execute(
        "SELECT state FROM culling WHERE path = ?", (str(path),)
    ).fetchone()
    return row["state"] if row else CULL_UNFLAGGED


@_read_snapshot
def paths_with_cull_state(state: str) -> list[str]:
    if state == CULL_UNFLAGGED:
        return []
    rows = _query_connection().execute(
        "SELECT path FROM culling WHERE state = ?", (state,)
    ).fetchall()
    return [r["path"] for r in rows]


@_read_snapshot
def filter_by_cull(paths: Iterable[str], state: str | None) -> list[str]:
    """Filter an image list by cull state; None means no filter."""
    paths = list(paths)
    if not state:
        return paths
    rows = _query_connection().execute("SELECT path, state FROM culling").fetchall()
    states = {r["path"]: r["state"] for r in rows}
    if state == CULL_UNFLAGGED:
        return [p for p in paths if p not in states]
    return [p for p in paths if states.get(p) == state]
