"""Cached current and legacy content identities for recipe persistence."""

from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from Imervue.image.file_stat import file_id_from_stat, reconcile_file_stats

_IDENTITY_CHUNK = 4096
_IDENTITY_SALT = b"imervue-identity-2"
_IDENTITY_CACHE_LIMIT = 8192
_FileVersion = tuple[int, int, tuple[int, int] | None]
_IDENTITY_CACHE: OrderedDict[str, tuple[_FileVersion, tuple[str, str]]] = OrderedDict()
_CACHE_LOCK = Lock()


class RecipeSourceChangedError(Exception):
    """The file opened for sampling differs from the one measured at the path."""


def _file_version(info: os.stat_result) -> _FileVersion:
    return info.st_mtime_ns, info.st_size, file_id_from_stat(info)


def _identity_chunks(
    path: Path, observed: os.stat_result,
) -> tuple[tuple[bytes, bytes, bytes], os.stat_result]:
    """Sample the first, middle and last chunks with the matching handle's version."""
    with open(path, "rb") as f:
        matches, source = reconcile_file_stats(observed, os.fstat(f.fileno()))
        if not matches or source is None:
            raise RecipeSourceChangedError("Photo changed before its content could be sampled")
        size = source.st_size
        head = f.read(_IDENTITY_CHUNK)
        f.seek(max(0, size // 2 - _IDENTITY_CHUNK // 2))
        middle = f.read(_IDENTITY_CHUNK)
        f.seek(max(0, size - _IDENTITY_CHUNK))
        tail = f.read(_IDENTITY_CHUNK)
    return (head, middle, tail), source


def file_identities(path: str | Path) -> tuple[str, str]:
    """``(identity, pre-2 identity)`` of *path*; ``("", "")`` when it can't be read.

    The pre-2 identity (md5 of the first 4 KB and the size) is what recipes
    were stored under before; ``recipe_store`` moves such an entry to the
    current identity the first time the file is looked up.
    """
    try:
        return observed_file_identities(path)[0]
    except RecipeSourceChangedError:
        return "", ""


def observed_file_identities(
    path: str | Path, *, refresh: bool = False,
) -> tuple[tuple[str, str], os.stat_result | None]:
    """Pair content keys with their stat. Refresh resamples even when metadata is unchanged."""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return ("", ""), None
    key = str(p)
    if not refresh:
        version = _file_version(st)
        with _CACHE_LOCK:
            cached = _IDENTITY_CACHE.get(key)
            if cached is not None and cached[0] == version:
                _IDENTITY_CACHE.move_to_end(key)
                return cached[1], st
    try:
        (head, middle, tail), st = _identity_chunks(p, st)
    except OSError:
        return ("", ""), st
    size = st.st_size.to_bytes(8, "big")
    identity = hashlib.md5(
        _IDENTITY_SALT + head + middle + tail + size, usedforsecurity=False
    ).hexdigest()
    legacy = hashlib.md5(head + size, usedforsecurity=False).hexdigest()
    identities = identity, legacy
    version = _file_version(st)
    with _CACHE_LOCK:
        _IDENTITY_CACHE[key] = version, identities
        _IDENTITY_CACHE.move_to_end(key)
        if len(_IDENTITY_CACHE) > _IDENTITY_CACHE_LIMIT:
            _IDENTITY_CACHE.popitem(last=False)
    return identities, st


def file_identity(path: str | Path) -> str:
    """Stable per-content identity: md5 of the first, middle and last 4 KB and the file size.

    A pure mtime/path key would invalidate on every touch (backup tools, a
    copy, a rename), so the identity comes from the bytes. The first 4 KB
    alone were not enough: two scanned pages of one size in an uncompressed
    format (BMP, TIFF) share their header, their white top rows and their
    size, so every page showed the one recipe. The middle and the end of the
    file tell them apart. The first bytes hold a JPEG's EXIF, so a metadata
    rewrite or a lossless rotate changes the identity: Imervue's own rewrites
    carry the recipe over with ``recipe_store.carry_recipe``.

    The process reuses samples while mtime_ns, size and the available file ID agree.
    """
    return file_identities(path)[0]


def clear_identity_cache() -> None:
    """Drop the in-process identity cache. Used by tests."""
    with _CACHE_LOCK:
        _IDENTITY_CACHE.clear()
