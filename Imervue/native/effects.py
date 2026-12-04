"""Wrappers for the later develop stages and the Paint brush blend (``_effects.cpp``).

Same contract as :mod:`Imervue.native`: every function returns ``None`` (or
``False`` for the in-place brush blend) when the extension is unavailable,
switched off with ``IMERVUE_NATIVE=0``, or handed an array it does not take,
and the caller then runs its NumPy code. RGBA functions take and return HxWx4
uint8 arrays with alpha unchanged. Results equal the NumPy stages; lens flare
may differ by 1 per 8-bit channel because its ``exp`` rounds differently.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from Imervue.native import _load, _rgba_stage

_RADIAL, _LINEAR, _BRUSH = 0, 1, 2
_NO_POINTS = np.zeros((0, 3), dtype=np.float64)


def lut3d(arr: np.ndarray, table: np.ndarray, domain_min: Sequence[float],
          domain_max: Sequence[float], intensity: float) -> np.ndarray | None:
    """Trilinear 3D LUT (``table`` n x n x n x 3, axes B, G, R) blended by ``intensity``."""
    grid = np.ascontiguousarray(table, dtype=np.float32)
    return _rgba_stage("lut3d", arr, grid, tuple(map(float, domain_min)),
                       tuple(map(float, domain_max)), float(intensity))


def _mask_alpha(shape: tuple[int, int], kind: int, params: tuple[float, ...],
                points: np.ndarray, feather: float) -> np.ndarray | None:
    core = _load()
    if core is None:
        return None
    alpha = np.empty(shape, dtype=np.float32)
    core.mask_alpha(alpha, kind, tuple(float(v) for v in params), points, float(feather))
    return alpha


def radial_alpha(shape: tuple[int, int], cx: float, cy: float, rx: float, ry: float,
                 inside: float) -> np.ndarray | None:
    """``masks._radial_alpha`` before invert / clip."""
    return _mask_alpha(shape, _RADIAL, (cx, cy, rx, ry, inside), _NO_POINTS, 0.0)


def linear_alpha(shape: tuple[int, int], origin: tuple[float, float],
                 direction: tuple[float, float], length_sq: float,
                 band: tuple[float, float, float]) -> np.ndarray | None:
    """``masks._linear_alpha``; ``band`` is ``(start, end, max(end - start, minimum))``."""
    params = (origin[0], origin[1], direction[0], direction[1], length_sq, *band)
    return _mask_alpha(shape, _LINEAR, params, _NO_POINTS, 0.0)


def brush_alpha(shape: tuple[int, int], points: list[tuple[float, float, float]],
                feather: float) -> np.ndarray | None:
    """``masks._brush_alpha`` for ``(x, y, radius)`` points, radius already at least 1."""
    rows = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    return _mask_alpha(shape, _BRUSH, (), np.ascontiguousarray(rows), feather)


def alpha_blend(base: np.ndarray, adjusted: np.ndarray, alpha: np.ndarray) -> np.ndarray | None:
    """``base * (1 - alpha) + adjusted * alpha`` on RGB, base alpha kept."""
    if adjusted.shape != base.shape or adjusted.dtype != np.uint8:
        return None
    weights = np.ascontiguousarray(alpha, dtype=np.float32)
    return _rgba_stage("alpha_blend", base, np.ascontiguousarray(adjusted), weights)


def box_blur(field: np.ndarray, radius: int) -> np.ndarray | None:
    """``film_grain._box_blur`` of a 2-D float32 field."""
    core = _load()
    if core is None or field.ndim != 2 or field.size == 0:
        return None
    src = np.ascontiguousarray(field, dtype=np.float32)
    out = np.empty_like(src)
    core.box_blur(src, out, max(1, int(radius)))
    return out


def add_noise(arr: np.ndarray, noise: np.ndarray) -> np.ndarray | None:
    """RGB plus float32 ``noise`` (HxW for one grain for all channels, or HxWx3), clipped."""
    field = noise[..., None] if noise.ndim == 2 else noise
    return _rgba_stage("add_noise", arr, np.ascontiguousarray(field, dtype=np.float32))


def lens_flare(arr: np.ndarray, centre: tuple[float, float],
               denominators: tuple[float, float, float], intensity: float,
               ghosts: Sequence[tuple[float, float, float]],
               colour: Sequence[int]) -> np.ndarray | None:
    """``lens_flare.apply_lens_flare`` once its geometry is known.

    ``denominators`` are ``2 * r ** 2`` of the sun, halo and ghost radii;
    ``ghosts`` the three ``(x, y, weight)`` ghosts.
    """
    params = (float(centre[0]), float(centre[1]), *map(float, denominators), float(intensity))
    return _rgba_stage("lens_flare", arr, params,
                       tuple(tuple(map(float, ghost)) for ghost in ghosts),
                       tuple(map(float, colour)))


def split_toning(arr: np.ndarray, pivot: float, shadow: Sequence[float],
                 highlight: Sequence[float], shadow_scale: float,
                 highlight_scale: float) -> np.ndarray | None:
    """``split_toning.apply_split_toning`` with its tints and scales worked out."""
    return _rgba_stage("split_toning", arr, float(pivot), tuple(map(float, shadow)),
                       tuple(map(float, highlight)), float(shadow_scale), float(highlight_scale))


def channel_mixer(arr: np.ndarray, matrix: np.ndarray, offsets: np.ndarray) -> np.ndarray | None:
    """3x3 ``matrix`` (output rows) times RGB plus ``offsets``, clipped."""
    return _rgba_stage("channel_mixer", arr,
                       tuple(float(v) for v in np.asarray(matrix, np.float32).ravel()),
                       tuple(float(v) for v in np.asarray(offsets, np.float32).ravel()))


def threshold(arr: np.ndarray, level: float) -> np.ndarray | None:
    """White where Rec.709 luma reaches ``level``, black elsewhere."""
    return _rgba_stage("threshold", arr, float(level))


def gradient_map(arr: np.ndarray, lut: np.ndarray, intensity: float,
                 full: bool) -> np.ndarray | None:
    """Luma through a 256 x 3 ``lut``, blended by ``intensity`` unless ``full``."""
    table = np.ascontiguousarray(lut, dtype=np.uint8)
    return _rgba_stage("gradient_map", arr, table, float(intensity), bool(full))


def brush_normal(dst_view: np.ndarray, alpha: np.ndarray, color: tuple[int, int, int]) -> bool:
    """``brush_dab._composite_normal_u8`` in place; False when it did not run."""
    core = _load()
    if (core is None or dst_view.dtype != np.uint8 or dst_view.ndim != 3
            or dst_view.shape[2] != 4 or dst_view.strides[1:] != (4, 1)):
        return False
    weights = np.ascontiguousarray(alpha, dtype=np.float32)
    core.brush_normal(dst_view, weights, tuple(int(c) for c in color))
    return True


# The modes paint/blend_modes.BLEND_MODES lists, in its order (the kernel's mode numbers).
_BRUSH_MODES = (
    "normal", "multiply", "screen", "overlay", "darken", "lighten", "color_dodge",
    "color_burn", "soft_light", "hard_light", "linear_burn", "linear_dodge",
)
_LAYER_MODES = {"multiply": 1, "screen": 2, "overlay": 3}


def brush_blend(dst_view: np.ndarray, alpha: np.ndarray, color: tuple[int, int, int],
                mode: str) -> bool:
    """``brush_dab._composite_in_place`` in place for ``mode``; False when it did not run."""
    core = _load()
    if (core is None or mode not in _BRUSH_MODES or dst_view.dtype != np.uint8
            or dst_view.ndim != 3 or dst_view.shape[2] != 4 or dst_view.strides[1:] != (4, 1)):
        return False
    weights = np.ascontiguousarray(alpha, dtype=np.float32)
    core.brush_blend(dst_view, weights, tuple(int(c) for c in color), _BRUSH_MODES.index(mode))
    return True


def layer_blend(base: np.ndarray, overlay: np.ndarray, mode: str,
                opacity: float) -> np.ndarray | None:
    """``layers._blend``: ``overlay`` on ``base`` by its alpha times ``opacity``."""
    if overlay.shape != base.shape or overlay.dtype != np.uint8:
        return None
    return _rgba_stage("layer_blend", base, np.ascontiguousarray(overlay),
                       _LAYER_MODES.get(mode, 0), float(opacity))
