"""Work out an auto-cull without flagging anything: which photos to pick, which to reject.

Auto-culling came in three places that each did their own thing: the Culling
dialog kept the sharpest of each group of similar shots on a worker thread,
while the right-click "Auto-cull Blurry" and "Auto-cull Low Quality" scored
every selected photo on the GUI thread, freezing the window for a large
selection. One dialog now offers the three methods; this module plans any of
them off the GUI thread, and the dialog flags the result (only unflagged
photos) back on it.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

METHOD_SIMILAR = "similar"
METHOD_BLURRY = "blurry"
METHOD_LOW_QUALITY = "low_quality"
METHODS = (METHOD_SIMILAR, METHOD_BLURRY, METHOD_LOW_QUALITY)
SIMILAR_THRESHOLD = 5   # max Hamming distance for grouping near-duplicates

Loader = Callable[[str], np.ndarray]


def _plan_similar(paths: Sequence[str]) -> tuple[list[str], list[str]]:
    from Imervue.gui._apply_save import load_rgba
    from Imervue.image.perceptual_hash import find_similar
    from Imervue.image.sharpness import sharpness_score
    from Imervue.library.group_cull import plan_cull_for_paths
    return plan_cull_for_paths(
        list(paths),
        group_fn=lambda group: find_similar(group, SIMILAR_THRESHOLD),
        score_fn=lambda path: sharpness_score(load_rgba(path)),
    )


def _plan_blurry(paths: Sequence[str], loader: Loader | None) -> list[str]:
    from Imervue.image.sharpness import select_blurry
    from Imervue.library import auto_cull
    return select_blurry(auto_cull.score_paths(paths, loader or auto_cull._load_for_scoring))


def _plan_low_quality(paths: Sequence[str], loader: Loader | None) -> list[str]:
    from Imervue.image.quality_score import select_low_quality
    from Imervue.library import quality_cull
    scores = quality_cull.score_paths_quality(paths, loader or quality_cull._load_for_scoring)
    return select_low_quality(scores, quality_cull.DEFAULT_FRACTION)


def plan_auto_cull(method: str, paths: Sequence[str], *,
                   loader: Loader | None = None) -> tuple[list[str], list[str]]:
    """``(picks, rejects)`` for *method*; only the similar-shots method picks."""
    if method == METHOD_SIMILAR:
        return _plan_similar(paths)
    if method == METHOD_BLURRY:
        return [], _plan_blurry(paths, loader)
    if method == METHOD_LOW_QUALITY:
        return [], _plan_low_quality(paths, loader)
    raise ValueError(f"Unknown auto-cull method: {method!r}")
