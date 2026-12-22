"""Pure-numpy brush rasterisation for the Paint workspace.

Three layers:

* :func:`round_brush_kernel` — builds an ``(N, N)`` float32 alpha kernel
  in ``[0, 1]`` with a hardness-controlled radial falloff. The kernel is
  the per-pixel coverage that the brush deposits in a single dab.
* :func:`apply_dab` — composites one kernel into an HxWx4 RGBA uint8
  canvas at integer ``(cx, cy)`` using the requested blend mode.
* :class:`BrushStroke` — accumulates pointer positions and stamps dabs
  along straight-line interpolation between successive samples so a
  fast cursor doesn't leave gaps.

The kernels and dab spacing live in :mod:`Imervue.paint.brush_kernels` and
the dab compositing in :mod:`Imervue.paint.brush_dab`; this module re-exports
both, so it stays the one import location for callers.

The module is Qt-free so the rasterisation can be unit-tested without
a display server. The Paint workspace's tool dispatcher feeds it
PointerEvents and reads back a damaged-rect that the canvas can use to
schedule a partial repaint.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np

from Imervue.paint.blend_modes import BLEND_MODES, blend_rgb
from Imervue.paint.brush_dab import (
    DabResult,
    _check_canvas,
    _composite_in_place,
    _composite_normal_u8,
    _union,
    apply_dab,
    apply_erase_dab,
    dab_bbox,
    sample_pixel,
)
from Imervue.paint.brush_kernels import (
    KERNEL_SIZE_MAX,
    KERNEL_SIZE_MIN,
    SOLID_TIP_MAX,
    _resolve_base_kernel,
    round_brush_kernel,
    spacing_from_brush,
    square_brush_kernel,
    stroke_dab_positions,
    subpixel_kernel,
)
from Imervue.paint.stroke_wash import StrokeWash, lay_dab, needs_wash

__all__ = [
    "BLEND_MODES",
    "KERNEL_SIZE_MAX",
    "KERNEL_SIZE_MIN",
    "PRESSURE_SIZE_STEPS",
    "SOLID_TIP_MAX",
    "BrushStroke",
    "BrushStrokeOptions",
    "DabResult",
    "_check_canvas",
    "_composite_in_place",
    "_composite_normal_u8",
    "_resolve_base_kernel",
    "_union",
    "apply_dab",
    "apply_erase_dab",
    "blend_rgb",
    "dab_bbox",
    "round_brush_kernel",
    "sample_pixel",
    "spacing_from_brush",
    "square_brush_kernel",
    "stroke_dab_positions",
    "subpixel_kernel",
]


# ---------------------------------------------------------------------------
# BrushStroke — state machine fed PointerEvents by a dispatcher
# ---------------------------------------------------------------------------


@dataclass
class BrushStrokeOptions:
    """Per-stroke parameters, frozen at stroke start."""

    color: tuple[int, int, int]
    size: int
    opacity: float                  # the most the whole stroke covers, however often it overlaps
    hardness: float
    blend_mode: str = "normal"
    density: float = 1.0            # how much of the way there one dab goes
    spacing: float | None = None    # None → spacing_from_brush(size, hardness)
    selection: np.ndarray | None = None   # bool HxW; paint clipped to True
    kind: str = "pen"               # pen / pencil / marker / airbrush / watercolor
    seed: int = 0                   # RNG seed for kind-specific noise
    tip_path: str | None = None     # custom PNG used as kernel; None = round
    # Pixel-art mode — when True, the kernel is forced to a hard
    # ``size x size`` square of 1.0s (no anti-aliased falloff), dab
    # positions snap to integer pixels, and tip / kind shaping is
    # bypassed. Matches raster paint apps' "ドット絵モード" / Aseprite's
    # pixel brush. Tests in test_paint_brush_engine.py exercise the
    # snap + kernel behaviour.
    pixel_art: bool = False
    # Fading — ramp the density over the first / last N dabs, at full
    # width. The last N dabs are held back until the stroke goes on or ends.
    taper_start_dabs: int = 0
    taper_end_dabs: int = 0
    # Tapering — the width grows from a point over the first N pixels and
    # shrinks to one over the last N. Only the strokes that
    # :func:`Imervue.paint.tapered_stroke.make_strokes` makes read these two.
    taper_start_px: float = 0.0
    taper_end_px: float = 0.0
    # Per-dab randomisation (``Imervue.paint.brush_random``): ``scatter``
    # moves each dab up to that fraction of ``size`` off the stroke,
    # ``color_jitter`` shifts each dab's colour in HSV, and ``follow_tilt``
    # shapes the kernel by the pen tilt given to :meth:`BrushStroke.set_tilt`.
    # Pixel-art strokes keep their hard square kernel and ignore the tilt.
    scatter: float = 0.0
    color_jitter: float = 0.0
    follow_tilt: bool = False


class _Dab(NamedTuple):
    """One dab of a stroke; ``strength`` scales the stroke's opacity there."""

    x: float
    y: float
    kernel: np.ndarray
    color: tuple[int, int, int]
    strength: float


#: A pressure-driven stroke uses at most about this many kernel sizes, so the
#: kernels a wide brush keeps for one stroke stay within a few tens of MB.
PRESSURE_SIZE_STEPS = 64


def _resized_kernel(kernel: np.ndarray, size: int) -> np.ndarray:
    """*kernel* resampled to ``size x size``."""
    from PIL import Image
    image = Image.fromarray(kernel).resize((size, size), Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.float32)


class BrushStroke:
    """Stroke state machine.

    Construction is cheap; call :meth:`begin`, then :meth:`extend` for
    every PointerEvent.move, then :meth:`end` exactly once. Each call
    returns the union damage rect for the canvas repaint.
    """

    def __init__(self, options: BrushStrokeOptions, wash: StrokeWash | None = None):
        """*wash* is the one this stroke shares with the others of its gesture."""
        from Imervue.paint.brush_dynamics import stylise_kernel
        self._options = options
        self._shares_wash = wash is not None
        self._wash = StrokeWash(varied=options.color_jitter > 0) if wash is None else wash
        self._washing = False           # is this stroke painted through it?
        self._rng = np.random.default_rng(options.seed)
        # Dab counter for start-taper opacity ramp.
        self._dab_index = 0
        # End-taper buffer — when ``taper_end_dabs > 0`` the most
        # recent N dabs are queued here. Each new dab flushes the
        # oldest at full strength; on stroke end the buffer is
        # replayed with progressively lower density so the tail
        # fades out smoothly. Each entry is ``(x, y, kernel, color)``.
        self._tail_buffer: list[_Dab] = []
        # Pen pressure of the last event, of the one before it (a segment runs
        # from one to the other) and of the dab being placed.
        self._pressure = 1.0
        self._last_pressure = 1.0
        self._dab_pressure = 1.0
        # Pen tilt for ``follow_tilt`` and the kernel shaped for it, kept
        # until the tilt changes (shaping resamples the whole kernel).
        self._tilt = (0.0, 0.0)
        self._tilted: tuple[tuple[float, float], np.ndarray, np.ndarray] | None = None
        # Pencil and airbrush are restyled on every dab, so their grain varies
        # along the stroke. Pixel art keeps its hard square as it is.
        self._restyle_each_dab = (
            not options.pixel_art and options.kind in ("pencil", "airbrush"))
        # Kernel per dab size: the bare one when it is restyled on every dab,
        # else the finished one. Pen pressure asks for more than one size.
        self._kernels: dict[int, np.ndarray] = {}
        full = self._kernel_for(options.size)
        if self._restyle_each_dab:
            # The first grain is drawn and dropped: a seed keeps the texture it
            # has always given.
            stylise_kernel(full, options.kind, self._rng)
        self._last: tuple[float, float] | None = None
        self._active = False
        # Union of dab-damage rects since the last begin() — exposed
        # via :attr:`stroke_damage` so the canvas can request a
        # partial texture upload over only the touched region.
        self._stroke_damage: DabResult = DabResult(0, 0, 0, 0)
        # The part of it nobody has taken yet, and the part taken last.
        self._fresh_damage: DabResult = DabResult(0, 0, 0, 0)
        self._taken_damage: DabResult = DabResult(0, 0, 0, 0)

    @property
    def is_active(self) -> bool:
        return self._active

    def set_tilt(self, tilt_x: float, tilt_y: float) -> None:
        """Set the pen tilt (each axis in ``[-1, 1]``) that ``follow_tilt`` dabs follow."""
        self._tilt = (float(tilt_x), float(tilt_y))

    def set_pressure(self, pressure: float) -> None:
        """Set the pen pressure (``[0, 1]``) the next point is painted with.

        Call it before :meth:`begin` and before each :meth:`extend`: the dabs in
        between change size and opacity evenly from the last pressure to this one.
        """
        self._pressure = max(0.0, min(1.0, float(pressure)))

    def begin(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        if self._active:
            raise RuntimeError("BrushStroke.begin called while already active")
        self._active = True
        self._start_wash()
        self._last_pressure = self._dab_pressure = self._pressure
        x, y = self._snap_position(x, y)
        self._last = (x, y)
        self._stroke_damage = self._fresh_damage = self._taken_damage = DabResult(0, 0, 0, 0)
        damage = self._stage_dab(canvas, x, y)
        self._add_damage(damage)
        return damage

    def extend(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        if not self._active or self._last is None:
            raise RuntimeError("BrushStroke.extend called before begin()")
        x, y = self._snap_position(x, y)
        start, change = self._last_pressure, self._pressure - self._last_pressure
        positions = stroke_dab_positions(self._last, (x, y), self._segment_spacing())
        damage = DabResult(0, 0, 0, 0)
        for index, (raw_px, raw_py) in enumerate(positions, start=1):
            self._dab_pressure = start + change * index / len(positions)
            if self._options.pixel_art:
                dab_px = float(int(round(raw_px)))
                dab_py = float(int(round(raw_py)))
            else:
                dab_px = raw_px
                dab_py = raw_py
            d = self._stage_dab(canvas, dab_px, dab_py)
            damage = _union(damage, d)
        self._last = (x, y)
        self._last_pressure = self._pressure
        self._add_damage(damage)
        return damage

    def _segment_spacing(self) -> float:
        """Dab spacing for the next segment, close enough for its thinner end."""
        if self._options.spacing is not None:
            return self._options.spacing
        size = self._size_at(min(self._last_pressure, self._pressure))
        return spacing_from_brush(size, self._options.hardness)

    def _size_at(self, pressure: float) -> int:
        """Dab size at *pressure*, in steps coarse enough to reuse the kernels."""
        from Imervue.paint.brush_dynamics import pressure_size_factor
        full = int(self._options.size)
        step = max(1, full // PRESSURE_SIZE_STEPS)
        shrink = full * (1.0 - pressure_size_factor(pressure))
        return max(1, full - step * int(round(shrink / step)))

    def _stage_dab(
        self, canvas: np.ndarray, x: float, y: float,
    ) -> DabResult:
        """Apply a dab — directly when no end-taper, otherwise via the
        tail buffer that defers the most recent N dabs."""
        dab = self._next_dab(x, y)
        end_taper = int(self._options.taper_end_dabs)
        if end_taper <= 0:
            damage = self._paint_dab(canvas, dab, fade=1.0)
            self._dab_index += 1
            return damage
        # Buffer this dab. If the buffer is full, the oldest one
        # gets painted at full opacity (it's no longer in the tail
        # window) and the new dab takes its slot.
        damage = DabResult(0, 0, 0, 0)
        self._tail_buffer.append(dab)
        if len(self._tail_buffer) > end_taper:
            damage = self._paint_dab(canvas, self._tail_buffer.pop(0), fade=1.0)
            self._dab_index += 1
        return damage

    def _next_dab(self, x: float, y: float) -> _Dab:
        """Position, kernel and colour of the next dab, randomised as the options ask."""
        from Imervue.paint.brush_dynamics import pressure_opacity_factor
        from Imervue.paint.brush_random import jitter_color, scatter_offset
        options = self._options
        size = self._size_at(self._dab_pressure)
        if options.scatter > 0:
            dx, dy = scatter_offset(size, options.scatter, self._rng)
            x, y = self._snap_position(x + dx, y + dy)
        kernel, x, y = self._next_kernel(size, x, y)
        color = jitter_color(options.color, options.color_jitter, self._rng)
        return _Dab(x, y, kernel, color, pressure_opacity_factor(self._dab_pressure))

    def _paint_dab(self, canvas: np.ndarray, dab: _Dab, *, fade: float) -> DabResult:
        opacity = self._options.opacity * dab.strength
        self._washing = self._washing or needs_wash(opacity, self._options.blend_mode)
        return lay_dab(
            self._wash if self._washing else None,
            canvas, dab.x, dab.y, dab.kernel, dab.color,
            opacity=opacity, flow=self._flow(fade),
            blend_mode=self._options.blend_mode,
            selection=self._options.selection,
        )

    def _start_wash(self) -> None:
        """Begin a stroke that has not laid anything down."""
        self._washing = False
        if not self._shares_wash:
            self._wash.clear()

    def _flow(self, fade: float) -> float:
        """How much the next dab lays down: the density, faded at either end."""
        ramp = int(self._options.taper_start_dabs)
        progress = 1.0 if ramp <= 0 else min(1.0, (self._dab_index + 1) / float(ramp))
        return self._options.density * progress * float(fade)

    def _flush_tail(self, canvas: np.ndarray) -> DabResult:
        """Drain the end-taper buffer with progressively lower density."""
        damage = DabResult(0, 0, 0, 0)
        if not self._tail_buffer:
            return damage
        n = len(self._tail_buffer)
        for i, dab in enumerate(self._tail_buffer):
            # Fade from near-full at the first buffered dab down to
            # near-zero at the last; (n - i) / (n + 1) keeps both
            # endpoints non-trivial so the transition is smooth.
            fade = max(0.0, (n - i) / float(n + 1))
            d = self._paint_dab(canvas, dab, fade=fade)
            damage = _union(damage, d)
            self._dab_index += 1
        self._tail_buffer = []
        return damage

    def _snap_position(self, x: float, y: float) -> tuple[float, float]:
        """Snap ``(x, y)`` to integer pixels when pixel-art mode is on."""
        if not self._options.pixel_art:
            return (x, y)
        return (float(int(round(x))), float(int(round(y))))

    @property
    def stroke_damage(self) -> DabResult:
        """Union of every dab damage rect since the last :meth:`begin`."""
        return self._stroke_damage

    def _add_damage(self, damage: DabResult) -> None:
        self._stroke_damage = _union(self._stroke_damage, damage)
        self._fresh_damage = _union(self._fresh_damage, damage)

    def take_damage(self) -> DabResult:
        """What was painted since the last call, or that call's box when nothing was.

        The canvas flattens this box again for every pointer event; the whole
        stroke's box made each event slower than the one before it. An empty
        box would mean "anywhere" there, and flatten everything.
        """
        if self._fresh_damage.w > 0:
            self._taken_damage = self._fresh_damage
            self._fresh_damage = DabResult(0, 0, 0, 0)
        return self._taken_damage

    def _kernel_for(self, size: int) -> np.ndarray:
        """The stroke's kernel at *size*, built once per size (see ``_kernels``)."""
        from Imervue.paint.brush_dynamics import stylise_kernel
        kernel = self._kernels.get(size)
        if kernel is not None:
            return kernel
        options = self._options
        full = self._kernels.get(options.size)
        if options.kind == "sumi" and full is not None and not options.pixel_art:
            # The hairs are random: shrink the ones this stroke has, instead of
            # drawing new ones for every width the pen presses out.
            kernel = _resized_kernel(full, size)
        else:
            sized: BrushStrokeOptions = replace(options, size=size)
            kernel = _resolve_base_kernel(sized)
            if not options.pixel_art and not self._restyle_each_dab:
                kernel = stylise_kernel(kernel, options.kind, self._rng)
        self._kernels[size] = kernel
        return kernel

    def _next_kernel(
        self, size: int, x: float, y: float,
    ) -> tuple[np.ndarray, float, float]:
        """The kernel for a *size* pixel dab at ``(x, y)``, and the centre to stamp it at.

        For deterministic kinds (pen / marker / watercolor) the stylised kernel
        is computed once per size and reused. For grainy kinds (pencil /
        airbrush) we re-stylise on every dab so the noise pattern shifts along
        the stroke — without that, a long line would show the same dot pattern
        repeated. The grain goes on last, on whole pixels, so moving the dab
        between pixels does not smooth it away.
        """
        from Imervue.paint.brush_dynamics import stylise_kernel
        options = self._options
        kernel = self._kernel_for(size)
        if options.pixel_art:
            return kernel, x, y
        if options.follow_tilt:
            kernel = self._tilted_kernel(kernel)
        if options.size > SOLID_TIP_MAX:
            kernel, x, y = subpixel_kernel(kernel, x, y)
        if self._restyle_each_dab:
            kernel = stylise_kernel(kernel, options.kind, self._rng)
        return kernel, x, y

    def _tilted_kernel(self, kernel: np.ndarray) -> np.ndarray:
        """*kernel* shaped by the current pen tilt, reusing the last result while both hold."""
        from Imervue.paint.brush_random import tilt_kernel
        cached = self._tilted
        if cached is not None and cached[0] == self._tilt and cached[1] is kernel:
            return cached[2]
        shaped = tilt_kernel(kernel, *self._tilt)
        self._tilted = (self._tilt, kernel, shaped)
        return shaped

    def end(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        if not self._active:
            raise RuntimeError("BrushStroke.end called before begin()")
        result = self.extend(canvas, x, y)
        # Flush whatever end-taper buffer remains so the final stroke
        # tail fades naturally instead of cutting off at full opacity.
        tail_damage = self._flush_tail(canvas)
        result = _union(result, tail_damage)
        self._add_damage(tail_damage)
        self._active = False
        self._last = None
        return result

    def dispose(self) -> None:
        """Release any resources the stroke holds when abandoned mid-way.

        A CPU stroke draws straight onto the layer buffer and owns nothing to
        free, so the base is a no-op. GPU strokes override this to free their
        framebuffer/textures when a tool switch cancels a stroke before ``end``.
        """
