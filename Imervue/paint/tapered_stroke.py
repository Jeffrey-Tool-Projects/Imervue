"""Brush strokes that start and end in a point.

The start is easy: a dab knows how far along the stroke it lies. The end is not,
because nobody knows where a stroke will stop. A tapered stroke therefore paints
at full width under the pen and keeps the pixels its last stretch covered. When
the pen lifts it puts them back and paints that stretch again, narrowing. So the
line never trails behind the pen.

The strokes of one gesture (mirrored drawing) paint over each other, so what they
covered can only be put back for all of them together: they share a
:class:`_Gesture`. Tapered strokes run on the CPU, which has the pixels at hand.
"""
from __future__ import annotations

import math
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from Imervue.paint.brush_dab import _union, dab_bbox
from Imervue.paint.brush_engine import (
    PRESSURE_SIZE_STEPS,
    BrushStroke,
    BrushStrokeOptions,
    DabResult,
    _Dab,
    spacing_from_brush,
)
from Imervue.paint.stroke_wash import StrokeWash

_NOTHING = DabResult(0, 0, 0, 0)
#: How far into its first pixel a stroke is measured, so the very ends of a
#: tapered line are a faint point instead of nothing.
_HALF_PIXEL = 0.5


@dataclass(frozen=True)
class TaperLengths:
    """Over how many pixels a stroke widens at its start and narrows at its end."""

    start: float = 0.0
    end: float = 0.0

    def fitted(self, total: float, size: float) -> TaperLengths:
        """The lengths for a stroke of *total* pixels with a brush *size* pixels wide.

        Without room for both they are shortened alike, so the widest place of a
        short stroke is still as wide as the brush. A click, or one that slipped
        a little, stays the dot it would be without a taper.
        """
        both = self.start + self.end
        if both <= total:
            return self
        if total < size / 2:
            return TaperLengths()
        return TaperLengths(self.start * total / both, self.end * total / both)

    def width_at(self, distance: float, total: float | None = None) -> float:
        """Share of the brush's width at *distance*; *total* is None while painting."""
        share = 1.0
        if self.start > 0:
            share = min(share, (distance + _HALF_PIXEL) / self.start)
        if self.end > 0 and total is not None:
            share = min(share, (total - distance + _HALF_PIXEL) / self.end)
        return max(0.0, share)


class _Point(NamedTuple):
    """A place the pen was at, *distance* pixels along the stroke."""

    x: float
    y: float
    pressure: float
    tilt: tuple[float, float]
    distance: float


class _Covered(NamedTuple):
    """The pixels a dab was painted over."""

    stroke: TaperedStroke
    distance: float
    x: int
    y: int
    pixels: np.ndarray
    laid: tuple[np.ndarray, ...]      # the paint of the gesture there, see StrokeWash.copy


class _Gesture:
    """What the strokes painted by one pen movement share."""

    def __init__(self, options: BrushStrokeOptions) -> None:
        self.wash = StrokeWash(varied=options.color_jitter > 0)
        self.strokes: list[TaperedStroke] = []
        self.covered: deque[_Covered] = deque()

    def forget_before(self, distance: float) -> None:
        """Drop the pixels that are too far back to be painted again."""
        while self.covered and self.covered[0].distance < distance:
            self.covered.popleft()

    def finish(self, canvas: np.ndarray) -> DabResult:
        """Paint the last stretch of the strokes again, now that all of them ended."""
        damage = _NOTHING
        if any(stroke.is_active for stroke in self.strokes):
            return damage
        first = next((index for index, item in enumerate(self.covered)
                      if item.distance >= item.stroke.repaint_from()), len(self.covered))
        since: dict[TaperedStroke, float] = {}
        for _ in range(len(self.covered) - first):        # newest first
            item = self.covered.pop()
            height, width = item.pixels.shape[:2]
            box = (slice(item.y, item.y + height), slice(item.x, item.x + width))
            canvas[box] = item.pixels
            self.wash.put_back(box, item.laid)
            damage = _union(damage, DabResult(item.x, item.y, width, height))
            since[item.stroke] = item.distance
        for stroke, distance in reversed(since.items()):
            damage = _union(damage, stroke.repaint(canvas, distance))
        self.covered.clear()
        return damage


class TaperedStroke(BrushStroke):
    """A :class:`BrushStroke` whose ends run out to a point (see the module docstring)."""

    def __init__(self, options: BrushStrokeOptions, gesture: _Gesture | None = None) -> None:
        self._gesture = _Gesture(options) if gesture is None else gesture
        super().__init__(options, self._gesture.wash)
        self._shares_wash = gesture is not None
        self._lengths = TaperLengths(options.taper_start_px, options.taper_end_px)
        self._gesture.strokes.append(self)
        self._path: list[_Point] = []
        self._total: float | None = None     # known once the stroke has ended
        self._next = 0.0                     # distance of the dab after the last one
        self._share = 1.0                    # of the brush's width, for the dab being placed

    def begin(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        if self._active:
            raise RuntimeError("TaperedStroke.begin called while already active")
        self._active = True
        self._start_wash()
        self._stroke_damage = self._fresh_damage = self._taken_damage = _NOTHING
        self._path = [_Point(*self._snap_position(x, y), self._pressure, self._tilt, 0.0)]
        self._total, self._next = None, 0.0
        return self._walk(canvas)

    def extend(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        if not self._active:
            raise RuntimeError("TaperedStroke.extend called before begin()")
        x, y = self._snap_position(x, y)
        last = self._path[-1]
        length = math.hypot(x - last.x, y - last.y)
        if length > 0:
            self._path.append(_Point(x, y, self._pressure, self._tilt, last.distance + length))
        damage = self._walk(canvas)
        reach = self._lengths.start + self._lengths.end
        self._gesture.forget_before(self._path[-1].distance - reach - 1.0)
        return damage

    def end(self, canvas: np.ndarray, x: float, y: float) -> DabResult:
        """Finish the stroke; the last one of a gesture to end narrows the ends of all."""
        if not self._active:
            raise RuntimeError("TaperedStroke.end called before begin()")
        damage = self.extend(canvas, x, y)
        self._active = False
        tail = self._gesture.finish(canvas)
        self._add_damage(tail)
        return _union(damage, tail)

    def dispose(self) -> None:
        """Let go of the kept pixels when the stroke is abandoned; what is painted stays."""
        self._active = False
        self._gesture.covered.clear()

    def repaint_from(self) -> float:
        """From which distance the finished stroke differs from the one painted so far."""
        total = self._path[-1].distance
        if self._lengths.start + self._lengths.end > total:
            return 0.0
        return total - self._lengths.end if self._lengths.end > 0 else math.inf

    def repaint(self, canvas: np.ndarray, distance: float) -> DabResult:
        """Paint the stroke again from *distance* on, with both ends in place."""
        self._total = self._path[-1].distance
        self._lengths = self._lengths.fitted(self._total, self._options.size)
        self._next = distance
        return self._walk(canvas)

    # ---- placing the dabs ------------------------------------------------

    def _walk(self, canvas: np.ndarray) -> DabResult:
        """Paint every dab that is due up to where the pen is now."""
        damage = _NOTHING
        while self._next <= self._path[-1].distance:
            damage = _union(damage, self._paint_at(canvas, self._next))
            self._next += self._step()
        self._add_damage(damage)
        return damage

    def _paint_at(self, canvas: np.ndarray, distance: float) -> DabResult:
        point = self._point_at(distance)
        self._share = self._lengths.width_at(distance, self._total)
        self._dab_pressure, self._tilt = point.pressure, point.tilt
        dab = self._next_dab(*self._snap_position(point.x, point.y))
        if self._total is None:
            self._remember(canvas, dab, distance)
        return self._paint_dab(canvas, dab, fade=1.0)

    def _point_at(self, distance: float) -> _Point:
        """The pen at *distance*, between the two places it was seen at."""
        index = bisect_left(self._path, distance, key=lambda point: point.distance)
        after = self._path[min(index, len(self._path) - 1)]
        if index == 0:
            return after
        before = self._path[index - 1]
        part = (distance - before.distance) / (after.distance - before.distance)
        return _Point(
            before.x + (after.x - before.x) * part, before.y + (after.y - before.y) * part,
            before.pressure + (after.pressure - before.pressure) * part, after.tilt, distance)

    def _remember(self, canvas: np.ndarray, dab: _Dab, distance: float) -> None:
        """Keep the pixels under *dab*, unless no taper can reach it."""
        if self._lengths.end <= 0 and distance > self._lengths.start:
            return
        box = dab_bbox(canvas.shape[:2], dab.kernel.shape, dab.x, dab.y)
        if box is not None:
            x0, y0, x1, y1 = box[:4]
            under = (slice(y0, y1), slice(x0, x1))
            self._gesture.covered.append(_Covered(
                self, distance, x0, y0, canvas[under].copy(), self._gesture.wash.copy(under)))

    def _step(self) -> float:
        """Distance from the dab just placed to the next one: closer where it is thinner."""
        if self._options.spacing is not None:
            return max(1.0, self._options.spacing)
        return spacing_from_brush(self._size_at(self._dab_pressure), self._options.hardness)

    def _size_at(self, pressure: float) -> int:
        """Dab size at *pressure* and the taper, in steps coarse enough to reuse the kernels."""
        size = super()._size_at(pressure)
        step = max(1, int(self._options.size) // PRESSURE_SIZE_STEPS)
        return max(1, size - step * round(size * (1.0 - self._share) / step))

    def _next_dab(self, x: float, y: float) -> _Dab:
        """The next dab; one thinner than a pixel is a pixel wide and fainter instead."""
        dab = super()._next_dab(x, y)
        width = super()._size_at(self._dab_pressure) * self._share
        if width >= 1.0 or self._options.pixel_art:
            return dab
        return dab._replace(strength=dab.strength * width)


def make_strokes(options: BrushStrokeOptions, count: int = 1) -> list[BrushStroke]:
    """The *count* strokes one pen movement paints; more than one when it is mirrored.

    A GPU stroke cannot see what its siblings painted, so mirrored strokes stay
    on the CPU, as tapered ones do. They share one wash: where they meet, the
    gesture covers no more than its opacity.
    """
    if options.taper_start_px > 0 or options.taper_end_px > 0:
        gesture = _Gesture(options)
        return [TaperedStroke(options, gesture) for _ in range(count)]
    if count > 1:
        wash = StrokeWash(varied=options.color_jitter > 0)
        return [BrushStroke(options, wash) for _ in range(count)]
    from Imervue.paint.gpu_brush import make_brush_stroke
    return [make_brush_stroke(options) for _ in range(count)]
