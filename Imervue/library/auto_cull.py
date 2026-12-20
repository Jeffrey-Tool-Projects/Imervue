"""Auto-cull blurry images by sharpness score.

Scores each image with the Laplacian-variance blur metric and marks the ones
below a threshold as cull ``reject`` (the existing pick/reject workflow). The
scoring loop is pure when given a loader, so it is unit-tested with synthetic
arrays; the default loader downscales to grayscale for comparable scores.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np

from Imervue.image.read_errors import IMAGE_READ_ERRORS
from Imervue.image.sharpness import (
    DEFAULT_BLUR_THRESHOLD,
    select_blurry,
    sharpness_score,
)

_MAX_SIDE = 512


def score_paths(
    paths: Iterable[str], loader: Callable[[str], np.ndarray],
) -> list[tuple[str, float]]:
    """Return ``(path, sharpness)`` for each path; unreadable paths are skipped."""
    scores: list[tuple[str, float]] = []
    for path in paths:
        try:
            arr = loader(path)
        except IMAGE_READ_ERRORS:   # a huge file (DecompressionBombError) must not end the batch
            continue
        scores.append((path, sharpness_score(arr)))
    return scores


def _load_for_scoring(path: str) -> np.ndarray:
    """*path* as the viewer decodes it, at most 512 px on the long side.

    Upright, a camera RAW through its embedded preview, HEIC / JPEG XL read:
    ``Image.open`` scored a RAW by its tiny TIFF thumbnail, or not at all.
    """
    from Imervue.gpu_image_view.images.image_loader import decode_image
    gray = decode_image(path, max_edge=_MAX_SIDE).convert("L")
    return np.asarray(gray, dtype=np.float64)


def auto_cull_blurry(
    paths: Iterable[str],
    threshold: float = DEFAULT_BLUR_THRESHOLD,
    *,
    loader: Callable[[str], np.ndarray] | None = None,
) -> int:
    """Flag unflagged images below *threshold* sharpness as cull reject; return the count."""
    from Imervue.library import image_index
    scores = score_paths(paths, loader or _load_for_scoring)
    blurry = select_blurry(scores, threshold)
    # Only unflagged photos: a pick or reject made by hand stays as it is.
    return len(image_index.flag_unflagged(blurry, image_index.CULL_REJECT))
