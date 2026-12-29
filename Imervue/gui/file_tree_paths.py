"""Classify selected paths and allocate duplicate filenames."""

from __future__ import annotations

import os
import stat
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable
from pathlib import Path


def _next_duplicate_name(source: Path) -> Path:
    """Pick a sibling path for ``source`` that does not exist yet, in
    the form ``stem (copy).ext``, ``stem (copy 2).ext``, …"""
    parent = source.parent
    stem = source.stem
    suffix = source.suffix
    candidate = parent / f"{stem} (copy){suffix}"
    if not candidate.exists():
        return candidate
    n = 2
    while True:
        candidate = parent / f"{stem} (copy {n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def _delete_key(path: str) -> str:
    """Compare spellings lexically, without following a link to another target."""
    return os.path.normcase(os.path.abspath(path))


def _fold_name(name: str) -> str:
    """Group possible POSIX aliases without assuming the volume ignores case."""
    return unicodedata.normalize("NFD", name).casefold()


class _DeleteKeys:
    """Index lexical keys and verify only plausible aliases on POSIX volumes."""

    def __init__(self, keys: Iterable[str] = ()):
        self._exact = set(keys)
        self._variants: dict[str, list[str]] = {}
        self._stats: dict[str, os.stat_result] = {}
        self._directories: dict[str, Counter[str]] = {}
        if os.name != "nt":
            for key in self._exact:
                self._variants.setdefault(_fold_name(key), []).append(key)

    def add(self, key: str) -> None:
        """Remember a selection after it passes the existing-target check."""
        self._exact.add(key)
        if os.name != "nt":
            self._variants.setdefault(_fold_name(key), []).append(key)

    def __contains__(self, key: str) -> bool:
        return self.match(key) is not None

    def match(self, key: str) -> str | None:
        """Return the stored spelling of the same entry, including case-only aliases."""
        if key in self._exact:
            return key
        if self._variants:
            for other in self._variants.get(_fold_name(key), ()):
                if self._same_entry(key, other):
                    return other
        return None

    def _stat(self, path: str) -> os.stat_result:
        # Children of a retained folder all share a parent. Cache observations
        # for this selection only so the next command sees replacements.
        if path not in self._stats:
            self._stats[path] = os.lstat(path)
        return self._stats[path]

    def _same_entry(self, first: str, second: str) -> bool:
        # Check differing parents before descending. Two symlinks to the same
        # folder must not make their identically named children interchangeable.
        compare = []
        while first != second:
            if os.path.basename(first) != os.path.basename(second):
                compare.append((first, second))
            first, second = os.path.dirname(first), os.path.dirname(second)
        try:
            for left, right in reversed(compare):
                a, b = self._stat(left), self._stat(right)
                if not a.st_ino or not os.path.samestat(a, b):
                    return False
                # Hard links share the inode but are independent delete targets.
                if a.st_nlink > 1 and not stat.S_ISDIR(a.st_mode):
                    parent = os.path.dirname(left)
                    if parent not in self._directories:
                        self._directories[parent] = Counter(
                            _fold_name(n) for n in os.listdir(parent)
                        )
                    if self._directories[parent][_fold_name(os.path.basename(left))] != 1:
                        return False
        except OSError:
            return False
        return True


def _covered_by_parent(key: str, names: _DeleteKeys) -> bool:
    parent = os.path.dirname(key)
    while parent != key:
        if parent in names:
            return True
        key, parent = parent, os.path.dirname(parent)
    return False


def _held_ancestors(blocked: set[str]) -> _DeleteKeys:
    """Index each containing directory once, including parents shared by many children."""
    parents = set()
    for name in blocked:
        key, parent = name, os.path.dirname(name)
        while parent != key and parent not in parents:
            parents.add(parent)
            key, parent = parent, os.path.dirname(parent)
    return _DeleteKeys(parents)


def _delete_candidates(
    paths: Iterable[str], blocked: set[str], *, held: list[str] | None = None,
) -> list[str]:
    """Keep one existing target per name, excluding retained and selected subtrees."""
    pending = _DeleteKeys(blocked)
    ancestors = None
    seen = _DeleteKeys()
    targets = []
    skipped = False
    for path in paths:
        if not path:
            continue
        key = _delete_key(path)
        if key in seen or key in pending or (blocked and _covered_by_parent(key, pending)):
            continue
        candidate = Path(path)
        if not candidate.exists():
            continue
        seen.add(key)
        if blocked and candidate.is_dir():
            if ancestors is None:
                ancestors = _held_ancestors(blocked)
            if key in ancestors:
                if held is not None:
                    held.append(path)
                skipped = True
                continue
        targets.append((key, path))
    if len(targets) < 2:
        return [path for _, path in targets]
    # An existing selected ancestor covers a child even if it appeared later.
    selected = _DeleteKeys(key for key, _ in targets) if skipped else seen
    return [p for key, p in targets if not _covered_by_parent(key, selected)]


def _leaf_name(path: str) -> str:
    """Cheap candidate check only. Ambiguous endings still need the full path key."""
    leaf = path.rpartition(os.sep)[2]
    if os.name == "nt":
        leaf = leaf.rpartition("/")[2].rstrip(" .")
        if ":" in leaf:  # drive-relative name or alternate stream
            return ""
        return leaf.lower() if leaf.isascii() else os.path.normcase(leaf)
    return "" if leaf in (".", "..") else _fold_name(leaf)


def _viewer_names(paths: list[str], images: Iterable[str], full: Iterable[str]) -> dict[str, str]:
    """Resolve only the requested names and retain the viewer's original spelling."""
    wanted = set(paths)
    matches = {}
    sources = []
    for source in (images, full):
        if not wanted:
            return matches
        if sources and source == sources[0]:
            continue
        names = source if isinstance(source, Collection) else tuple(source)
        sources.append(names)
        if len(wanted) == 1:
            path = next(iter(wanted))
            if path in names:
                matches[path] = path
                return matches
        else:
            for path in wanted.intersection(names):
                matches[path] = path
                wanted.remove(path)
    if wanted:
        matches.update(_alias_names(wanted, sources))
    return matches


def _alias_names(wanted: set[str], sources: list[Collection[str]]) -> dict[str, str]:
    # Only unmatched spellings need normalization. A filtered photo can be
    # an exact hit in the full folder even when the visible list missed it.
    if len(wanted) == 1:
        selected = next(iter(wanted))
        native = os.path.normpath(selected)
        spellings = [native]
        if os.altsep:
            spellings.append(native.replace(os.sep, os.altsep))
        for path in spellings:
            if path != selected and any(path in source for source in sources):
                return {selected: path}

    matches = {}
    unresolved = {_delete_key(path): path for path in wanted}
    candidates = _DeleteKeys(unresolved)
    leaves = {_leaf_name(key) for key in unresolved}
    # For a single ASCII miss, avoid splitting every Windows filename.
    # Directory endings and trailing dots/spaces need the lexical check.
    suffixes = (*leaves, ".", " ", "/", "\\") if os.name == "nt" and len(leaves) == 1 else ()
    checked = set()
    for source in sources:
        for name in source:
            if suffixes and name.isascii() and not name.lower().endswith(suffixes):
                continue
            leaf = _leaf_name(name)
            if (leaf and leaf not in leaves) or name in checked:
                continue
            checked.add(name)
            key = candidates.match(_delete_key(name))
            path = unresolved.pop(key, None) if key is not None else None
            if path is not None:
                matches[path] = name
                if not unresolved:
                    return matches
    return matches


def _partition_delete_batch(
    paths: Iterable[str],
    images: Iterable[str],
    full: Iterable[str] = (),
) -> tuple[list[str], list[str], list[str]]:
    """Split a delete batch into (viewer-list files, folders, loose files).

    Viewer-list files soft-delete in memory (no disk I/O until shutdown),
    folders soft-delete through the app Recycle Bin, and loose files are the
    only group that needs OS-trash calls right away.
    """
    folders: list[str] = []
    files: list[str] = []
    for path in paths:
        if Path(path).is_dir():
            folders.append(path)
        else:
            files.append(path)
    matches = _viewer_names(files, images, full)
    in_list = [matches[p] for p in files if p in matches]
    loose = [p for p in files if p not in matches]
    return in_list, folders, loose


def _dedupe_paths(paths: Iterable[str]) -> list[str]:
    """Order-preserving de-duplication of paths, dropping empty strings.

    The selection model yields one index per selected row but a path can
    repeat (e.g. the same file reachable through an expanded + collapsed
    branch); the batch ops need each path exactly once.
    """
    seen: set[str] = set()
    out: list[str] = []
    for path in paths:
        if path and path not in seen:
            seen.add(path)
            out.append(path)
    return out
