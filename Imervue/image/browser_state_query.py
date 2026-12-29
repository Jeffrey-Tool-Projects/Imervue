"""Parse browse conditions once per list, keeping date tests separate from path tests.

Tags and ratings are read from the library and settings at call time, so the
predicates always see the current library state.
"""
from __future__ import annotations

import operator
import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from Imervue.user_settings import user_setting_dict as settings

if TYPE_CHECKING:
    from Imervue.image.browser_state_filter import ImageFilterSpec
    from Imervue.image.browser_state_index import ImageMetadataIndex


class _Query:
    """Group structured fields and case-sensitive token prefixes by what they need."""

    def __init__(self, spec: ImageFilterSpec, suffixes: frozenset[str] | None, *,
                 batch: bool = False) -> None:
        self.suffixes = suffixes
        filename = spec.filename.strip().lower()
        tag = spec.tag.strip().lower()
        rating = spec.rating.strip()
        self.names = [filename] if filename else []
        self.tags = [tag] if tag else []
        self.ratings = [rating] if rating else []
        self.date_prefixes: list[str] = []
        for token in (spec.raw_query or "").split():
            if token.startswith("tag:"):
                self.tags.append(token[4:].lower())
            elif token.startswith("rating:"):
                self.ratings.append(token[7:])
            elif token.startswith("date:"):
                self.date_prefixes.append(token[5:])
            else:
                self.names.append(token.lower())
        self.favourites = _batch_favourites() if batch and FAVOURITES in self.ratings else None
        self.needs_path = suffixes is not None or bool(self.names or self.tags or self.ratings)
        self.needs_date = bool(self.date_prefixes or spec.date_from or spec.date_to)

    def matches_path(self, path: str, index: ImageMetadataIndex | None) -> bool:
        if self.suffixes is not None:
            dot = path.rfind(".")
            if dot < 0 or path[dot:].lower() not in self.suffixes:
                return False
        if self.names:
            cached = index.peek(path) if index is not None else None
            name = cached.name if cached is not None else _filename(path)
            for term in self.names:
                if term not in name:
                    return False
        for expr in self.ratings:
            if not _rating_matches(path, expr, self.favourites):
                return False
        if self.tags:
            from Imervue.user_settings.tags import get_tags_for_image
            tags = [item.lower() for item in get_tags_for_image(path)]
            return all(any(term in item for item in tags) for term in self.tags)
        return True


def _filename(path: str) -> str:
    """Match the index's Path(path).name.lower() without touching the filesystem."""
    path = os.fspath(path)
    name = path.rpartition(os.sep)[2]
    if os.altsep:
        name = name.rpartition(os.altsep)[2]
        # Let pathlib resolve drive-relative paths and UNC roots.
        if ":" in name or path.startswith((os.sep, os.altsep)):
            return Path(path).name.lower()
    return (Path(path).name if name in ("", ".") else name).lower()


# The rating condition Filter > Rating > Favourites sets: a favourite or any rating.
FAVOURITES = "fav"
_COMPARISONS = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}


def _batch_favourites() -> set[str] | None:
    """Index a profile's favourites once for this pass through the folder."""
    saved = settings.user_setting_dict.get("image_favorites")
    if not isinstance(saved, (list, tuple)):
        return None
    try:
        return set(saved)
    except TypeError:
        # Unhashable entries in an old profile still allow direct list membership.
        return None


@lru_cache(maxsize=32)
def _parse_rating(expr: str) -> tuple[Callable[[int, int], bool], int] | None:
    """Reuse only the comparison, never the image's live rating or favourites."""
    comparison = operator.eq
    for prefix, op in _COMPARISONS.items():
        if expr.startswith(prefix):
            comparison = op
            expr = expr[len(prefix):]
            break
    try:
        return comparison, int(expr)
    except ValueError:
        return None


def _rating_matches(path: str, expr: str, favourites: set[str] | None = None) -> bool:
    profile = settings.user_setting_dict
    try:
        rating = int((profile.get("image_ratings") or {}).get(path, 0))
    except (TypeError, ValueError):
        rating = 0
    if expr == FAVOURITES:
        if rating > 0:
            return True
        if favourites is not None:
            return path in favourites
        return path in (profile.get("image_favorites") or ())
    parsed = _parse_rating(expr)
    if parsed is None:
        return True
    comparison, target = parsed
    return comparison(rating, target)

