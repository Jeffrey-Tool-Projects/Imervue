"""Brush kernels and dab spacing for the Paint brush engine.

* :func:`round_brush_kernel` / :func:`square_brush_kernel` build the ``(N, N)``
  float32 alpha kernel one dab deposits.
* :func:`spacing_from_brush` and :func:`stroke_dab_positions` decide where the
  dabs of a stroke segment land.
* :func:`subpixel_kernel` moves a kernel by the fraction of a pixel its dab
  lies off the pixel grid.
* :func:`_resolve_base_kernel` picks a stroke's base kernel from its options.

Re-exported by :mod:`Imervue.paint.brush_engine`, which stays the public
import location.
"""
from __future__ import annotations

from math import floor
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from Imervue.paint.brush_engine import BrushStrokeOptions

# ---------------------------------------------------------------------------
# Kernel construction
# ---------------------------------------------------------------------------

KERNEL_SIZE_MIN = 1
KERNEL_SIZE_MAX = 1024

#: Brushes up to this size are solid squares on whole pixels, for crisp 1 and
#: 2 px lines; larger ones have smooth edges and land between pixels.
SOLID_TIP_MAX = 2
#: A dab this close to the pixel grid (in pixels) counts as being on it.
_ON_GRID = 1e-3


def round_brush_kernel(size: int, hardness: float) -> np.ndarray:
    """Return an ``(N, N)`` float32 alpha kernel, normalised to ``[0, 1]``.

    The disc is ``size`` pixels across. ``hardness`` in ``[0, 1]`` says how much
    of the radius is solid: 1 gives a hard disc, 0 a gradient that starts at the
    centre, and a smooth-step falloff covers the rest. The falloff is at least a
    pixel wide, centred on the edge of a hard disc, so the edge is anti-aliased
    and a larger ``size`` always paints a wider line.

    ``size`` is clamped to :data:`KERNEL_SIZE_MIN`..:data:`KERNEL_SIZE_MAX`
    so callers can pass slider values without re-validating.
    """
    size = max(KERNEL_SIZE_MIN, min(KERNEL_SIZE_MAX, int(size)))
    hardness = max(0.0, min(1.0, float(hardness)))
    if size <= SOLID_TIP_MAX:
        return np.ones((size, size), dtype=np.float32)

    radius = size / 2.0
    soft = radius * (1.0 - hardness)
    falloff = max(1.0, soft)
    solid = radius + (falloff - soft) / 2.0 - falloff
    axis = np.arange(size, dtype=np.float32) + 0.5 - radius   # pixel centres
    dist = np.sqrt(axis[None, :] ** 2 + axis[:, None] ** 2)
    t = np.clip((dist - solid) / falloff, 0.0, 1.0)
    return (1.0 - t * t * (3.0 - 2.0 * t)).astype(np.float32, copy=False)


def subpixel_kernel(
    kernel: np.ndarray, cx: float, cy: float,
) -> tuple[np.ndarray, float, float]:
    """*kernel* moved to where ``(cx, cy)`` lies between the pixels.

    Returns the kernel, a row and a column larger unless the dab is on the pixel
    grid already, and the centre to stamp it at. That centre puts its cells on
    whole pixels, so the CPU and the GPU paint the same thing.
    """
    kh, kw = kernel.shape
    left, top = cx - kw / 2.0, cy - kh / 2.0
    if abs(left - round(left)) < _ON_GRID and abs(top - round(top)) < _ON_GRID:
        return kernel, round(left) + kw / 2.0, round(top) + kh / 2.0
    x0, y0 = floor(left), floor(top)
    fx, fy = np.float32(left - x0), np.float32(top - y0)
    wide = np.zeros((kh, kw + 1), dtype=np.float32)
    wide[:, :-1] = kernel * (1 - fx)
    wide[:, 1:] += kernel * fx
    moved = np.zeros((kh + 1, kw + 1), dtype=np.float32)
    moved[:-1] = wide * (1 - fy)
    moved[1:] += wide * fy
    return moved, x0 + (kw + 1) / 2.0, y0 + (kh + 1) / 2.0


def square_brush_kernel(size: int) -> np.ndarray:
    """Return an ``(N, N)`` float32 kernel with every cell at 1.0.

    The pixel-art kernel: hard square edges, no anti-aliased falloff.
    ``size`` is clamped to the documented brush range.
    """
    size = max(KERNEL_SIZE_MIN, min(KERNEL_SIZE_MAX, int(size)))
    return np.ones((size, size), dtype=np.float32)


# ---------------------------------------------------------------------------
# Stroke interpolation
# ---------------------------------------------------------------------------


def stroke_dab_positions(
    p0: tuple[float, float],
    p1: tuple[float, float],
    spacing: float,
) -> list[tuple[float, float]]:
    """Return dab centres along ``p0 → p1`` at ``spacing`` pixels apart.

    Includes ``p1`` so consecutive segments daisy-chain without gaps.
    Excludes ``p0`` so the caller is in charge of stamping the start
    point exactly once at stroke begin.
    """
    if spacing <= 0:
        raise ValueError(f"spacing must be > 0, got {spacing}")
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx = x1 - x0
    dy = y1 - y0
    distance = float(np.hypot(dx, dy))
    if distance <= spacing:
        return [(x1, y1)]
    n_steps = int(np.ceil(distance / spacing))
    out: list[tuple[float, float]] = []
    for i in range(1, n_steps + 1):
        t = i / n_steps
        out.append((x0 + dx * t, y0 + dy * t))
    return out


def spacing_from_brush(size: int, hardness: float) -> float:
    """full-featured default spacing — small for soft brushes, larger
    for hard brushes. Stays inside [1, size/2] so we always step at
    least one pixel and never skip half a brush.
    """
    size = max(KERNEL_SIZE_MIN, int(size))
    hardness = max(0.0, min(1.0, float(hardness)))
    fraction = 0.10 + 0.30 * (1.0 - hardness)  # softer brush → finer spacing
    return max(1.0, min(size * 0.5, size * fraction))


def _resolve_base_kernel(options: BrushStrokeOptions, size: int | None = None) -> np.ndarray:
    """Build the per-stroke base kernel — custom tip if set, else round.

    *size* stands in for the brush's own size, for a pen that presses it narrower.
    """
    pixels = options.size if size is None else size
    if options.pixel_art:
        # Pixel-art mode overrides every other kernel choice — hard
        # square with no falloff, regardless of hardness / kind / tip.
        return square_brush_kernel(pixels)
    if options.tip_path:
        try:
            from Imervue.paint.custom_brush import load_brush_tip
            return load_brush_tip(options.tip_path, pixels)
        except (OSError, ValueError):
            # Fall back to the default round kernel; never crash a stroke.
            return round_brush_kernel(pixels, options.hardness)
    return round_brush_kernel(pixels, options.hardness)
