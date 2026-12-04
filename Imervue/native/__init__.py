"""Native (C++) kernels for the pixel loops that are slow as Python code.

The compiled extension ``Imervue.native._core`` (source ``_core.cpp`` beside
this file, built by ``setup.py``) is optional: every wrapper here returns
``None`` when it is not available, and the caller then runs its own NumPy
implementation, which stays the reference the native result is tested
against. Setting ``IMERVUE_NATIVE=0`` in the environment forces that
fallback, to compare the two or to rule the extension out.

Each wrapper allocates the output array and passes both arrays to the
extension through the buffer protocol; the extension releases the GIL while
it computes, so a worker thread does not stall the UI.
"""
from __future__ import annotations

import logging
import os
from types import ModuleType

import numpy as np

logger = logging.getLogger("Imervue.native")

_DISABLE_ENV = "IMERVUE_NATIVE"
_UNLOADED = object()
_kernels: ModuleType | None | object = _UNLOADED


def _load() -> ModuleType | None:
    """Import the extension once; None when it is missing or switched off."""
    global _kernels
    if _kernels is _UNLOADED:
        if os.environ.get(_DISABLE_ENV, "1") == "0":
            _kernels = None
        else:
            try:
                from Imervue.native import _core as module
            except ImportError as exc:
                logger.debug("Native kernels unavailable, using NumPy: %s", exc)
                module = None
            _kernels = module
    return _kernels  # type: ignore[return-value]


def available() -> bool:
    """True when the compiled kernels are loaded."""
    return _load() is not None


def reset() -> None:
    """Forget the cached import so the next call re-reads ``IMERVUE_NATIVE`` (tests)."""
    global _kernels
    _kernels = _UNLOADED


def _as_u8(mask: np.ndarray) -> np.ndarray:
    """A C-contiguous one-byte view of a bool / uint8 mask (no copy when already so)."""
    if mask.dtype not in (np.bool_, np.uint8):
        mask = mask != 0
    return np.ascontiguousarray(mask).view(np.uint8)


def flood_fill4(candidates: np.ndarray, sx: int, sy: int) -> np.ndarray | None:
    """Bool mask of the 4-connected region of ``candidates`` holding ``(sx, sy)``.

    None when the native kernels are unavailable. The seed must lie inside
    the array; a seed on a closed pixel yields an all-False mask.
    """
    core = _load()
    if core is None:
        return None
    out = np.zeros(candidates.shape, dtype=np.bool_)
    core.flood_fill4(_as_u8(candidates), out.view(np.uint8), int(sx), int(sy))
    return out


def label4(mask: np.ndarray) -> np.ndarray | None:
    """int32 grid labelling ``mask``'s 4-connected components 1..N in raster order.

    0 marks pixels outside the mask. None when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    labels = np.zeros(mask.shape, dtype=np.int32)
    core.label4(_as_u8(mask), labels)
    return labels


def polygon_mask(h: int, w: int, points) -> np.ndarray | None:
    """Even-odd fill of the closed polygon ``points`` into a new ``(h, w)`` bool mask.

    None when the native kernels are unavailable or a coordinate is not
    finite (the Python reference then decides how to fail).
    """
    core = _load()
    if core is None:
        return None
    pts = np.ascontiguousarray(np.asarray(points, dtype=np.float64).reshape(-1, 2))
    if not np.isfinite(pts).all():
        return None
    out = np.zeros((h, w), dtype=np.bool_)
    core.polygon_fill(pts, out.view(np.uint8))
    return out


def contours(mask: np.ndarray) -> list[list[tuple[float, float]]] | None:
    """Marching-squares polylines of ``mask``, as ``image_trace.find_contours`` returns them.

    None when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    raw_points, raw_offsets = core.contours(_as_u8(mask))
    flat = np.frombuffer(raw_points, dtype=np.float64).reshape(-1, 2).tolist()
    offsets = np.frombuffer(raw_offsets, dtype=np.int64).tolist()
    return [
        [(x, y) for x, y in flat[start:end]]
        for start, end in zip(offsets[:-1], offsets[1:], strict=True)
    ]


def block_features(
    gray: np.ndarray, *, block: int, pool: int, step: int, std_min: float,
) -> tuple[np.ndarray, np.ndarray] | None:
    """Pooled block features for copy-move detection, as ``copy_move._block_features``.

    Returns ``(feats int16[n, pool*pool], positions int64[n, 2])`` for every
    ``block``-sized patch on a ``step`` grid whose standard deviation is at
    least ``std_min``; None when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    g = np.ascontiguousarray(gray, dtype=np.float64)
    h, w = g.shape
    rows = ((h - block) // step + 1 if h >= block else 0) * (
        (w - block) // step + 1 if w >= block else 0)
    feats = np.empty((rows, pool * pool), dtype=np.int16)
    positions = np.empty((rows, 2), dtype=np.int64)
    n = core.block_features(g, block, pool, step, float(std_min), feats, positions)
    return feats[:n].copy(), positions[:n].copy()


def min_vertical_seam(energy: np.ndarray) -> np.ndarray | None:
    """int32 x-coordinate per row of the lowest-energy top-to-bottom seam.

    The seam moves at most one column per row; costs add up in float32 and
    ties go to the leftmost column, as ``numpy.argmin`` picks them. None
    when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    grid = np.ascontiguousarray(energy, dtype=np.float32)
    seam = np.zeros(grid.shape[0], dtype=np.int32)
    core.min_vertical_seam(grid, seam)
    return seam


def diffuse(image: np.ndarray, mask: np.ndarray, iterations: int) -> np.ndarray | None:
    """Float64 copy of ``image`` (HxWxC) after ``iterations`` rounds of neighbour diffusion.

    Each round replaces every ``mask`` pixel by the mean of its four
    edge-clamped neighbours from the round before; other pixels stay fixed.
    None when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    out = np.array(image, dtype=np.float64, order="C")
    core.diffuse(out, _as_u8(mask), int(iterations))
    return out


def _grow4(mask: np.ndarray, radius: int, *, shrink: bool) -> np.ndarray:
    """Pack the mask 64 pixels per word, step it in C++, unpack it."""
    h, w = mask.shape
    packed = np.packbits(_as_u8(mask), axis=1, bitorder="little")
    words = -(-w // 64)
    if packed.shape[1] != words * 8:
        packed = np.pad(packed, ((0, 0), (0, words * 8 - packed.shape[1])))
    grid = np.ascontiguousarray(packed).view("<u8").astype(np.uint64)
    _load().grow_bits(grid, w, int(radius), shrink)
    as_bytes = grid.astype("<u8", copy=False).view(np.uint8)
    unpacked = np.unpackbits(as_bytes, axis=1, count=w, bitorder="little")
    return np.ascontiguousarray(unpacked).view(np.bool_)


def dilate4(mask: np.ndarray, radius: int) -> np.ndarray | None:
    """``mask`` grown ``radius`` times by its 4 neighbours (off-canvas stays False).

    The same pixels as ``radius`` one-step dilations, from one capped
    city-block distance transform. None when the native kernels are
    unavailable or the mask is empty.
    """
    if _load() is None or mask.size == 0:
        return None
    return _grow4(mask, radius, shrink=False)


def erode4(mask: np.ndarray, radius: int) -> np.ndarray | None:
    """``mask`` shrunk ``radius`` times by its 4 neighbours, off-canvas counting as False.

    None when the native kernels are unavailable or the mask is empty.
    """
    if _load() is None or mask.size == 0:
        return None
    return _grow4(mask, radius, shrink=True)


# ---------------------------------------------------------------------------
# Develop pipeline stages: each takes an HxWx4 uint8 RGBA array and returns a
# new one (alpha unchanged), or None when the kernels are unavailable or the
# array is not RGBA uint8. Results agree with the NumPy / Pillow stage to
# within 1 per 8-bit channel (in practice they are identical).
# ---------------------------------------------------------------------------
_ENHANCE_KINDS = {"brightness": 0, "contrast": 1, "color": 2}


def _rgba_stage(kernel: str, arr: np.ndarray, *params) -> np.ndarray | None:
    core = _load()
    if core is None or arr.ndim != 3 or arr.shape[2] != 4 or arr.dtype != np.uint8:
        return None
    src = np.ascontiguousarray(arr)
    dst = np.empty_like(src)
    getattr(core, kernel)(src, dst, *params)
    return dst


def channel_gain(arr: np.ndarray, gains: tuple[float, float, float]) -> np.ndarray | None:
    """RGB multiplied per channel in float32, clipped and truncated (white balance, exposure)."""
    return _rgba_stage("channel_gain", arr, *(float(g) for g in gains))


def highlights_shadows(arr: np.ndarray, highlights: float, shadows: float) -> np.ndarray | None:
    """``recipe_adjustments.apply_highlights_shadows`` in C++."""
    return _rgba_stage("highlights_shadows", arr, float(highlights), float(shadows))


def whites_blacks(
    arr: np.ndarray, black_out: float, black_in: float, scale: float,
) -> np.ndarray | None:
    """``black_out + (rgb / 255 - black_in) * scale`` clipped to [0, 1], back to bytes."""
    return _rgba_stage("whites_blacks", arr, float(black_out), float(black_in), float(scale))


def vibrance(arr: np.ndarray, amount: float) -> np.ndarray | None:
    """``recipe_adjustments.apply_vibrance`` in C++."""
    return _rgba_stage("vibrance", arr, float(amount))


def enhance(arr: np.ndarray, kind: str, factor: float) -> np.ndarray | None:
    """Pillow ``ImageEnhance.Brightness`` / ``Contrast`` / ``Color`` of an RGBA array."""
    return _rgba_stage("pil_enhance", arr, _ENHANCE_KINDS[kind], float(factor))


def tone_luts(arr: np.ndarray, rgb: np.ndarray, r: np.ndarray, g: np.ndarray,
              b: np.ndarray) -> np.ndarray | None:
    """The shared 256-entry curve, then each channel's own, applied to RGB."""
    luts = [np.ascontiguousarray(lut, dtype=np.uint8) for lut in (rgb, r, g, b)]
    return _rgba_stage("apply_luts", arr, *luts)
