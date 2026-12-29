"""Stat-backed image metadata cache for one browsing session.

``ImageMetadataIndex`` memoises file attributes (and, on demand, image
dimensions) plus a sampled content hash, skipping transient stat failures so
a locked or mid-move file is re-read later instead of sticking as a sentinel.
"""
from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from Imervue.image.file_times import local_date


@dataclass(frozen=True)
class ImageMeta:
    """Attributes of one observed version of a photo, with dimensions on demand."""

    path: str
    name: str
    suffix: str
    size: int
    mtime_ns: int
    mtime_date: date | None
    width: int | None = None
    height: int | None = None
    file_id: tuple[int, int] | None = field(default=None, kw_only=True)


def read_image_stat(path: str) -> ImageMeta:
    """Read file attributes once, preserving the error for callers that check absence."""
    p = Path(path)
    stat = p.stat()
    device, inode = getattr(stat, "st_dev", None), getattr(stat, "st_ino", None)
    file_id = None
    if isinstance(device, int) and isinstance(inode, int) and inode:
        file_id = (device, inode)
    return ImageMeta(path, p.name.lower(), p.suffix.lower(), stat.st_size, stat.st_mtime_ns,
                     local_date(stat.st_mtime), file_id=file_id)


class ImageMetadataIndex:
    """Cheap stat-backed metadata cache for one browsing session."""

    def __init__(self) -> None:
        self._items: dict[str, ImageMeta] = {}
        self._stat_items: dict[str, ImageMeta] = {}
        self._hashes: dict[str, str] = {}
        self._rename_hints: dict[str, ImageMeta] = {}

    def get(self, path: str) -> ImageMeta:
        meta = self._items.get(path)
        if meta is not None:
            return meta
        meta, cacheable = self._read(path)
        # Don't cache a transient stat failure (file mid-move, AV-locked, network
        # blip) — the zero-metadata sentinel would otherwise stick for the whole
        # session (dropping the image from date/size filters even after it
        # unlocks). Re-read next time instead.
        if cacheable:
            self._items[path] = meta
            self._stat_items.pop(path, None)
        return meta

    def peek(self, path: str) -> ImageMeta | None:
        """Return already cached metadata without opening or stat-ing a file."""
        return self._items.get(path) or self._stat_items.get(path)

    def get_stat(self, path: str) -> ImageMeta:
        """Read file attributes only; filtering and rename matching need no image headers."""
        meta = self.peek(path)
        if meta is not None:
            return meta
        meta, cacheable = self._read(path, with_dimensions=False)
        if cacheable:
            self._stat_items[path] = meta
        return meta

    def prime(self, paths: Iterable[str], *, limit: int | None = None) -> None:
        for i, path in enumerate(paths):
            if limit is not None and i >= limit:
                break
            self.get_stat(path)

    def unprimed(self, paths: Iterable[str], *, limit: int | None = None) -> list[str]:
        """The first *limit* of *paths* with nothing cached yet (no file is touched)."""
        out: list[str] = []
        for i, path in enumerate(paths):
            if limit is not None and i >= limit:
                break
            if self.peek(path) is None:
                out.append(path)
        return out

    @classmethod
    def read_stats(cls, paths: Iterable[str]) -> list[ImageMeta]:
        """Stat *paths* (any thread); transient failures are left out to be read again."""
        metas = []
        for path in paths:
            meta, cacheable = cls._read(path, with_dimensions=False)
            if cacheable:
                metas.append(meta)
        return metas

    def absorb_stats(self, metas: Iterable[ImageMeta]) -> None:
        """Keep stats read elsewhere, unless the path was cached meanwhile."""
        for meta in metas:
            if self.peek(meta.path) is None:
                self._stat_items[meta.path] = meta

    def previous_stat(self, path: str) -> ImageMeta | None:
        """Look up the last known version of a path that may have been renamed."""
        return self.peek(path) or self._rename_hints.get(path)

    def refresh_cached_stat(self, meta: ImageMeta) -> None:
        """Update a changed version without priming paths that were never cached."""
        cached = self.peek(meta.path)
        previous = cached or self._rename_hints.get(meta.path)
        if (previous and previous.size == meta.size and previous.mtime_ns == meta.mtime_ns
                and previous.file_id == meta.file_id):
            return
        self.discard(meta.path)  # Dimensions and content hashes belong to the old file.
        if cached is not None:
            self._stat_items[meta.path] = meta

    def observe_presence(self, metas: Iterable[ImageMeta], *,
                         snapshot: Mapping[str, ImageMeta]) -> None:
        """Refresh cached versions and keep rename evidence for this bounded scan only."""
        # A newly missing path still needs its last known version for rename matching.
        self._rename_hints = {p: m for p, m in self._rename_hints.items() if snapshot.get(p) is m}
        for meta in metas:
            path = meta.path
            previous = snapshot.get(path)
            cached = self.peek(path)
            # A newer read, discard or rename on the GUI thread takes precedence.
            if (cached or self._rename_hints.get(path)) is not previous:
                continue
            if previous is not None:
                self.refresh_cached_stat(meta)
            if cached is None:
                # Leave date and list lookups free to read the file when first needed.
                self._rename_hints[path] = meta

    def drop_missing(self) -> None:
        for path in [p for p in self._items.keys() | self._stat_items.keys()
                     if not Path(p).exists()]:
            self._items.pop(path, None)
            self._stat_items.pop(path, None)
            self._rename_hints.pop(path, None)

    def discard(self, path: str) -> None:
        """Forget the metadata and sampled content of one photo."""
        self._items.pop(path, None)
        self._stat_items.pop(path, None)
        self._hashes.pop(path, None)
        self._rename_hints.pop(path, None)

    def move(self, old_path: str, new_path: str) -> None:
        self._rename_hints.pop(old_path, None)
        self._rename_hints.pop(new_path, None)
        meta = self._items.pop(old_path, None)
        stat_meta = self._stat_items.pop(old_path, None)
        if meta is not None:
            # Mirror get(): don't cache a transient stat-failure sentinel for the
            # rename target (mid-move / AV-locked) — re-read next time instead of
            # dropping it from the date/size filters for the session.
            new_meta, cacheable = self._read(new_path)
            if cacheable:
                self._items[new_path] = new_meta
        elif stat_meta is not None:
            new_meta, cacheable = self._read(new_path, with_dimensions=False)
            if cacheable:
                self._stat_items[new_path] = new_meta
        digest = self._hashes.pop(old_path, None)
        if digest is not None:
            self._hashes[new_path] = digest

    def sample_hash(self, path: str) -> str:
        digest = self._hashes.get(path)
        if digest is not None:
            return digest
        digest = _sample_hash(path)
        if digest:
            self._hashes[path] = digest
        return digest

    @staticmethod
    def _read(path: str, *, with_dimensions: bool = True) -> tuple[ImageMeta, bool]:
        """Return ``(metadata, cacheable)``. ``cacheable`` is False when the
        ``stat`` failed transiently, so the caller shouldn't memoise the sentinel."""
        try:
            meta = read_image_stat(path)
        except OSError:
            p = Path(path)
            return ImageMeta(path, p.name.lower(), p.suffix.lower(), 0, 0, None), False
        if meta.size and with_dimensions:
            from Imervue.image.dimensions import image_dimensions
            # Not a readable image: the dimensions stay unknown.
            if dimensions := image_dimensions(path):
                meta = replace(meta, width=dimensions[0], height=dimensions[1])
        return meta, True


def _sample_hash(path: str, chunk: int = 64 * 1024) -> str:
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            head = fh.read(chunk)
            tail = b""
            if size > chunk:
                fh.seek(max(0, size - chunk))
                tail = fh.read(chunk)
    except OSError:
        return ""
    h = hashlib.sha256()
    h.update(str(size).encode())
    h.update(head)
    h.update(tail)
    return h.hexdigest()

