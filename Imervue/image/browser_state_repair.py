"""Missing-file detection, repair matching and load-error classification."""
from __future__ import annotations

import os
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path


def missing_paths(paths: Iterable[str]) -> list[str]:
    return [path for path in paths if not Path(path).exists()]


def confirmed_missing(paths: Iterable[str]) -> Iterator[str]:
    """Check each distinct path once and yield confirmed absences in folder order."""
    return (path for path in dict.fromkeys(paths) if path and is_missing_path(path))


def remove_missing(paths: Iterable[str]) -> list[str]:
    """Keep every surviving occurrence, including files that could not be checked."""
    rows = list(paths)
    missing = set(confirmed_missing(rows))
    return [path for path in rows if path not in missing]


def is_missing_path(path: str) -> bool:
    """Only a confirmed absence permits moving saved data to another photo."""
    try:
        Path(path).stat()
    except FileNotFoundError:
        return True
    except (OSError, ValueError):
        return False
    return False


def _path_key(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def _unique_targets(mapping: dict[str, str]) -> dict[str, str]:
    counts = Counter(_path_key(new) for new in mapping.values())
    return {old: new for old, new in mapping.items() if counts[_path_key(new)] == 1}


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except (OSError, ValueError):
        return False


def confirmed_relinks(mapping: dict[str, str], active: set[str],
                      pending: set[str]) -> dict[str, str]:
    """Recheck a chooser's results against the live folder before changing saved data."""
    blocked = {_path_key(path) for path in pending}
    candidates = _unique_targets(mapping)
    # Qt may return forward slashes for a path already listed with backslashes.
    unmatched = {_path_key(new) for new in candidates.values() if new not in active}
    listed = {}
    if unmatched:
        for path in active:
            key = _path_key(path)
            if key in unmatched:
                listed[key] = path
    valid = {}
    for old, new in candidates.items():
        if old not in active or _path_key(old) in blocked or _path_key(new) in blocked:
            continue
        target = new if new in active else listed.get(_path_key(new), str(Path(new)))
        if is_missing_path(old) and _is_file(Path(target)):
            valid[old] = target
    return valid


def relink_paths(paths: list[str], mapping: dict[str, str]) -> tuple[list[str], list[int]]:
    """Keep rediscovered files in place and report the removed rows in original order."""
    present = set(paths)
    kept, removed = [], []
    for row, path in enumerate(paths):
        if path in mapping and mapping[path] in present:
            removed.append(row)
        else:
            kept.append(mapping.get(path, path))
    return kept, removed


def auto_match_same_name(missing: Iterable[str], folder: str) -> dict[str, str]:
    """Pair basenames only when both sides of the match are unambiguous."""
    if not folder:
        return {}
    by_name: dict[str, Path | None] = {}
    try:
        for child in Path(folder).iterdir():
            name = child.name.lower()
            by_name[name] = None if name in by_name else child
    except OSError:
        return {}
    return _unique_targets({
        old: str(new) for old in missing
        if (new := by_name.get(Path(old).name.lower())) is not None and _is_file(new)
    })


def relocate_root(paths: Iterable[str], old_root: str, new_root: str) -> dict[str, str]:
    """Map missing files from *old_root* to an equivalent path below *new_root*."""
    old_base = Path(old_root)
    new_base = Path(new_root)
    out: dict[str, str] = {}
    for raw in paths:
        path = Path(raw)
        try:
            rel = path.relative_to(old_base)
        except ValueError:
            rel = Path(path.name)
        candidate = new_base / rel
        if _is_file(candidate):
            out[raw] = str(candidate)
    return _unique_targets(out)


def is_missing_file_error(message: str) -> bool:
    """FileNotFoundError-style messages → the quiet 'Missing' tile state.

    Distinguishes a vanished file (unplugged drive, deleted / moved image)
    from a genuine decode failure so the wall shows 'Missing' instead of a
    red 'Load failed' panel and skips the pointless retry."""
    text = (message or "").lower()
    return any(
        token in text
        for token in (
            "no such file or directory",
            "cannot find the file",
            "cannot find the path",
            "file not found",
            "does not exist",
        )
    )


def is_transient_load_error(message: str) -> bool:
    text = (message or "").lower()
    return any(
        token in text
        for token in (
            "being used",
            "locked",
            "permission",
            "temporarily",
            "resource busy",
            "busy",
            "access is denied",
            "cannot access",
        )
    )

