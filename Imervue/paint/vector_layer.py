"""Vector strokes — non-destructive line layer.

Raster layers store finished pixels; vector layers store the strokes
themselves so the user can re-edit them later (move a control point,
change line width / colour, delete a stroke). The trade-off is the
extra rasterisation cost on every composite — kept manageable by
caching the rasterised image on the layer until the stroke list
changes.

A :class:`VectorStroke` is a polyline (list of control points) with
a uniform width + colour. Anti-aliased rasterisation is provided by
:func:`rasterise_strokes` which walks each segment and stamps a
disc-shaped kernel along the path; the kernel matches what
``round_brush_kernel`` produces so the visual style stays consistent
with the raster brush.

The module is Qt-free and operates on plain numpy arrays so it can
be unit-tested without a display server. The integration with
:class:`Imervue.paint.document.PaintDocument` lives in
:mod:`Imervue.paint.compositing` (the compositor checks
``Layer.vector_strokes`` and routes to the rasteriser).
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np

DEFAULT_VECTOR_WIDTH = 4.0
DEFAULT_VECTOR_COLOR = (0, 0, 0, 255)


@dataclass(frozen=True)
class VectorStroke:
    """A polyline stroke — points, width, colour, opacity.

    ``points`` is the ordered list of (x, y) control points. The
    rasteriser draws an anti-aliased line through them by stamping a
    disc-shaped kernel at each interpolated position. ``width`` is the
    stroke diameter in pixels (matches the raster brush's ``size``
    parameter). ``opacity`` (``[0, 1]``) is what the whole line covers and
    ``density`` how much of that one stamp lays down, as with the brush.

    ``widths`` is an optional per-point width array. When non-empty
    its length must match ``points`` and each entry must be > 0; the
    rasteriser interpolates width linearly between consecutive nodes.
    Empty (the default) means "uniform width = ``width``" and keeps
    older saved strokes loading unchanged.

    Empty / single-point strokes still rasterise — a single point
    stamps one dab so the user sees something at the click location.
    """

    points: tuple[tuple[float, float], ...]
    width: float = DEFAULT_VECTOR_WIDTH
    color: tuple[int, int, int, int] = DEFAULT_VECTOR_COLOR
    opacity: float = 1.0
    widths: tuple[float, ...] = ()
    density: float = 1.0

    def __post_init__(self) -> None:
        if self.width <= 0:
            raise ValueError(f"width must be positive, got {self.width!r}")
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError(
                f"opacity must be in [0, 1], got {self.opacity!r}",
            )
        if not 0.0 <= self.density <= 1.0:
            raise ValueError(f"density must be in [0, 1], got {self.density!r}")
        if len(self.color) != 4 or any(
            not 0 <= int(c) <= 255 for c in self.color
        ):
            raise ValueError(
                f"color must be a 4-tuple of 0..255 ints, got {self.color!r}",
            )
        if self.widths:
            if len(self.widths) != len(self.points):
                raise ValueError(
                    f"widths length {len(self.widths)} does not match "
                    f"points length {len(self.points)}",
                )
            if any(float(w) <= 0 for w in self.widths):
                raise ValueError(
                    f"per-node widths must be > 0, got {self.widths!r}",
                )

    def width_at(self, index: int) -> float:
        """Return the width at the node ``index`` — falls back to the
        uniform ``width`` when no per-node widths are set."""
        if not self.widths:
            return float(self.width)
        if not 0 <= index < len(self.widths):
            raise IndexError(f"node index {index} out of range")
        return float(self.widths[index])

    def to_dict(self) -> dict:
        out = {
            "points": [list(p) for p in self.points],
            "width": float(self.width),
            "color": list(self.color),
            "opacity": float(self.opacity),
        }
        if self.widths:
            out["widths"] = [float(w) for w in self.widths]
        if self.density < 1.0:
            out["density"] = float(self.density)
        return out

    @classmethod
    def from_dict(cls, raw: dict) -> VectorStroke:
        points = _parse_stroke_points(raw.get("points", ()))
        return cls(
            points=tuple(points),
            width=float(raw.get("width", DEFAULT_VECTOR_WIDTH)),
            color=tuple(
                max(0, min(255, int(c))) for c in raw.get(
                    "color", DEFAULT_VECTOR_COLOR,
                )
            ),
            opacity=max(0.0, min(1.0, float(raw.get("opacity", 1.0)))),
            widths=_parse_stroke_widths(raw.get("widths") or (), len(points)),
            density=max(0.0, min(1.0, float(raw.get("density", 1.0)))),
        )


def _parse_stroke_points(
    raw_points: object,
) -> list[tuple[float, float]]:
    """Coerce a JSON-decoded sequence of (x, y) pairs into floats.

    Bad entries (wrong shape, non-numeric values) are dropped so a
    corrupt sidecar still loads as much of the stroke as possible
    rather than collapsing the whole layer."""
    points: list[tuple[float, float]] = []
    if not isinstance(raw_points, list | tuple):
        return points
    for entry in raw_points:
        if not (isinstance(entry, list | tuple) and len(entry) == 2):
            continue
        try:
            points.append((float(entry[0]), float(entry[1])))
        except (TypeError, ValueError):
            continue
    return points


def _parse_stroke_widths(
    raw_widths: object, expected_count: int,
) -> tuple[float, ...]:
    """Per-node widths only survive the round-trip if the count
    matches the surviving point count — partial / mismatched
    arrays drop silently to "uniform width"."""
    if not (isinstance(raw_widths, list | tuple) and len(raw_widths) == expected_count):
        return ()
    try:
        return tuple(max(1e-3, float(w)) for w in raw_widths)
    except (TypeError, ValueError):
        return ()


@dataclass
class VectorLayerData:
    """Mutable container for a vector layer's stroke list.

    Layers stored on :class:`PaintDocument` are dataclass instances,
    so attaching a *mutable* container rather than putting strokes
    directly on the layer keeps the dataclass-comparison invariants
    intact. The compositor consults this container's strokes when
    rendering, and the rasterisation cache lives here too so multiple
    composites don't re-rasterise unchanged geometry.
    """

    strokes: list[VectorStroke] = field(default_factory=list)
    _cache: np.ndarray | None = None

    def add(self, stroke: VectorStroke) -> None:
        self.strokes.append(stroke)
        self._cache = None

    def remove(self, index: int) -> bool:
        if not 0 <= index < len(self.strokes):
            return False
        del self.strokes[index]
        self._cache = None
        return True

    def replace(self, index: int, stroke: VectorStroke) -> bool:
        if not 0 <= index < len(self.strokes):
            return False
        self.strokes[index] = stroke
        self._cache = None
        return True

    def map_points(
        self, move: Callable[[float, float], tuple[float, float]], *, scale: float = 1.0,
    ) -> None:
        """Send every point through *move* and multiply the widths by *scale*."""
        self.strokes = [
            replace(
                stroke,
                points=tuple(move(float(x), float(y)) for x, y in stroke.points),
                width=stroke.width * scale,
                widths=tuple(width * scale for width in stroke.widths),
            )
            for stroke in self.strokes
        ]
        self._cache = None

    def clear(self) -> None:
        self.strokes.clear()
        self._cache = None

    def invalidate_cache(self) -> None:
        self._cache = None

    def render(self, shape: tuple[int, int]) -> np.ndarray:
        """Return the rasterised RGBA image, using the cache if present.

        ``shape`` is ``(height, width)``. A shape mismatch invalidates
        the cache automatically so resizing the canvas re-renders.
        """
        if (
            self._cache is not None
            and self._cache.shape[:2] == shape
        ):
            return self._cache
        out = np.zeros((shape[0], shape[1], 4), dtype=np.uint8)
        rasterise_strokes(out, self.strokes)
        self._cache = out
        return out


# ---------------------------------------------------------------------------
# Rasterisation
# ---------------------------------------------------------------------------


def rasterise_strokes(
    canvas: np.ndarray,
    strokes,
) -> None:
    """Paint each stroke onto ``canvas`` (HxWx4 uint8) in place.

    Strokes are composited bottom-up using normal alpha blending.
    Each stroke is rendered by interpolating along its segments and
    stamping a soft round kernel at each step; spacing is set to a
    quarter of the stroke width so straight lines don't show gaps.
    """
    if canvas.ndim != 3 or canvas.shape[2] != 4 or canvas.dtype != np.uint8:
        raise ValueError(
            f"canvas must be HxWx4 uint8 RGBA, got {canvas.shape} {canvas.dtype}",
        )
    for stroke in strokes:
        _rasterise_one(canvas, stroke)


def realise_vector_layer(layer) -> bool:
    """Repaint ``layer.image`` from ``layer.vector_data.strokes``.

    Returns ``True`` if the layer actually has vector data — callers
    use the bool to skip the no-op for raster layers. The image is
    completely overwritten (zeroed first, then strokes painted on top)
    so removing a stroke shrinks the visible content correctly.
    """
    data = getattr(layer, "vector_data", None)
    if data is None:
        return False
    h, w = layer.image.shape[:2]
    rendered = data.render((h, w))
    np.copyto(layer.image, rendered)
    return True


def _rasterise_one(canvas: np.ndarray, stroke: VectorStroke) -> None:
    """Stamp dabs along every segment of *stroke*, the first point first."""
    if not stroke.points:
        return
    dab = _dab_painter(canvas, stroke)
    points = [(float(x), float(y)) for x, y in stroke.points]
    widths = [stroke.width_at(index) for index in range(len(points))]
    dab(*points[0], widths[0])
    for start, end, first, last in zip(points, points[1:], widths, widths[1:], strict=False):
        _stamp_segment(dab, start, end, (first, last))


def _dab_painter(
    canvas: np.ndarray, stroke: VectorStroke,
) -> Callable[[float, float, float], None]:
    """A function that puts one dab of *stroke* at ``(x, y)``, *width* pixels wide."""
    from Imervue.paint.brush_engine import (
        SOLID_TIP_MAX,
        round_brush_kernel,
        subpixel_kernel,
    )
    from Imervue.paint.stroke_wash import StrokeWash, lay_dab, needs_wash
    wash = StrokeWash() if needs_wash(stroke.opacity) else None
    color_rgb = (int(stroke.color[0]), int(stroke.color[1]), int(stroke.color[2]))
    # A stroke that is 1 or 2 px all along stays crisp, as the brush's lines do.
    smooth = max(stroke.widths or (stroke.width,)) > SOLID_TIP_MAX

    def dab(x: float, y: float, width: float) -> None:
        kernel = round_brush_kernel(max(1, int(round(width))), hardness=0.7)
        if smooth:
            kernel, x, y = subpixel_kernel(kernel, x, y)
        lay_dab(wash, canvas, x, y, kernel, color_rgb,
                opacity=stroke.opacity, flow=stroke.density)

    return dab


def _stamp_segment(
    dab: Callable[[float, float, float], None], start: tuple[float, float],
    end: tuple[float, float], widths: tuple[float, float],
) -> None:
    """Stamp from just after *start* to *end*, the width going from one of *widths* to the other."""
    first, last = widths
    # Spacing tracks the smaller of the two widths so a tapered
    # segment never thins past a visible gap.
    spacing = max(1.0, min(first, last) * 0.25)
    dx, dy = end[0] - start[0], end[1] - start[1]
    distance = math.hypot(dx, dy)
    if distance <= spacing:
        dab(*end, last)
        return
    steps = int(math.ceil(distance / spacing))
    for step in range(1, steps + 1):
        t = step / steps
        dab(start[0] + dx * t, start[1] + dy * t, first + (last - first) * t)
