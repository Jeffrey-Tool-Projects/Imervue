"""Browse-filter specification and path filtering.

``ImageFilterSpec`` holds the structured fields plus the raw query;
``filter_paths`` applies it through an optional metadata index, and
``refilter_keeping_current`` keeps an explicitly opened image visible.

The Filter menu's colour label, file type and cull state are fields here too,
so they combine with the filter row's name, tag, rating and dates and show
as its removable conditions rather than replacing the list on their own.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from Imervue.image.browser_state_index import ImageMetadataIndex
from Imervue.image.browser_state_query import _Query
from Imervue.image.formats import JPEG_EXTENSIONS, RAW_EXTENSIONS


@dataclass(frozen=True)
class ImageFilterSpec:
    filename: str = ""
    tag: str = ""
    rating: str = ""
    date_from: date | None = None
    date_to: date | None = None
    raw_query: str = ""
    color: str = ""      # a colour name, "any" or "none" (color_labels.filter_by_color)
    kind: str = ""       # a KIND_EXTENSIONS key
    cull: str = ""       # pick / reject / unflagged

    def is_empty(self) -> bool:
        return not any((
            self.filename.strip(),
            self.tag.strip(),
            self.rating.strip(),
            self.date_from,
            self.date_to,
            self.raw_query.strip(),
            self.color, self.kind, self.cull,
        ))


# Filter > By Extension groups: file type key -> suffixes (``None``: every file).
KIND_EXTENSIONS: dict[str, frozenset[str] | None] = {
    "all": None,
    "jpg": frozenset(JPEG_EXTENSIONS),
    "png": frozenset({".png"}),
    "bmp": frozenset({".bmp"}),
    "tiff": frozenset({".tiff", ".tif"}),
    "svg": frozenset({".svg"}),
    "raw": frozenset(RAW_EXTENSIONS),
}


def match_filter(path: str, spec: ImageFilterSpec,
                 index: ImageMetadataIndex | None = None) -> bool:
    """Check a single image. Colour and cull are applied in bulk by filter_paths."""
    query = _Query(spec, KIND_EXTENSIONS.get(spec.kind))
    if not query.matches_path(path, index):
        return False
    return not query.needs_date or _date_matches(path, spec, query, index)


def _date_matches(path: str, spec: ImageFilterSpec, query: _Query,
                  index: ImageMetadataIndex | None) -> bool:
    meta = (index.get_stat(path) if index is not None
            else ImageMetadataIndex._read(path, with_dimensions=False)[0])
    actual = meta.mtime_date
    if actual is None or (spec.date_from and actual < spec.date_from):
        return False
    if spec.date_to and actual > spec.date_to:
        return False
    if query.date_prefixes:
        stamp = actual.isoformat()
        return all(stamp.startswith(prefix) for prefix in query.date_prefixes)
    return True


def filter_paths(paths: Iterable[str], spec: ImageFilterSpec,
                 index: ImageMetadataIndex | None = None) -> list[str]:
    """Filter in input order, reading dates only for otherwise matching images."""
    if spec.is_empty():
        return list(paths)
    query = _Query(spec, KIND_EXTENSIONS.get(spec.kind), batch=True)
    if query.needs_path:
        kept = [path for path in paths if query.matches_path(path, index)]
    else:
        kept = list(paths)
    if spec.color:
        from Imervue.user_settings.color_labels import filter_by_color
        kept = filter_by_color(kept, spec.color)
    if spec.cull:
        from Imervue.library.index_culling import filter_by_cull
        kept = filter_by_cull(kept, spec.cull)
    if query.needs_date:
        kept = [path for path in kept if _date_matches(path, spec, query, index)]
    return kept


def refilter_keeping_current(base: list[str], filtered: list[str],
                             current: str | None) -> list[str]:
    """Return *filtered*, but force *current* back in at its folder position.

    Opening a specific file (a Modify save, an image-tab switch) rebuilds the
    list from the full folder and drops the active browse filter. Re-applying
    the filter restores it, but the explicitly-opened image must stay visible
    even when it doesn't match — you asked to see that file — rather than the
    filter navigating away from it. Insert it back at its position in *base* so
    the strip/list keeps folder order. A no-op when *current* is falsy, already
    kept, or not part of *base*.
    """
    if not current or current in filtered or current not in base:
        return filtered
    pos_of = {path: i for i, path in enumerate(base)}
    current_pos = pos_of[current]
    insert_at = sum(1 for path in filtered if pos_of.get(path, -1) < current_pos)
    result = list(filtered)
    result.insert(insert_at, current)
    return result

