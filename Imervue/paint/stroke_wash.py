"""What one brush stroke has laid down so far, so its dabs do not add up.

The dabs of a stroke overlap: a pixel in the middle of a line is painted several
times. Composited one after the other they build up, so a brush at half opacity
paints a solid line, and one that multiplies turns black over its own paint. A
wash remembers the layer as it was before the stroke and how much of the stroke
lies on each pixel, and lays the paint of the whole stroke over it once:

* the *opacity* is the most a dab can bring a pixel to,
* the *flow* is how much of the way there it goes, and the kernel shapes that.

Strokes that paint at full opacity in the normal mode come out the same with and
without a wash; they go without, which is faster. The strokes of a mirrored
gesture share one, so they do not add up where they meet either.
"""
from __future__ import annotations

import numpy as np

from Imervue.paint.blend_modes import ERASE_MODE
from Imervue.paint.brush_dab import (
    DabResult,
    _composite_in_place,
    _composite_normal_u8,
    _erase_in_place,
    apply_dab,
    apply_erase_dab,
    clip_to_selection,
    dab_bbox,
)

#: The layer is remembered in squares of this many pixels, as the stroke reaches them.
TILE = 128

_NOTHING = DabResult(0, 0, 0, 0)
Box = tuple[slice, slice]


def needs_wash(opacity: float, blend_mode: str = "normal") -> bool:
    """Whether overlapping dabs of such a stroke would show."""
    return opacity < 1.0 or blend_mode not in ("normal", ERASE_MODE)


class StrokeWash:
    """The paint of one stroke, or of the strokes one gesture paints together."""

    def __init__(self, *, varied: bool = False) -> None:
        """*varied* says the dabs differ in colour, so each pixel keeps its own."""
        self._varied = varied
        self.clear()

    def clear(self) -> None:
        """Forget the stroke; the next dab starts a new one."""
        self._before: np.ndarray | None = None
        self._kept: np.ndarray | None = None        # per tile: is it in _before?
        self._laid: np.ndarray | None = None        # 0..1, how much of the stroke lies there
        self._ink: np.ndarray | None = None         # its colour times the weight in the last plane

    def paint(self, canvas: np.ndarray, x: float, y: float, kernel: np.ndarray,
              color: tuple[int, int, int], *, opacity: float, flow: float = 1.0,
              blend_mode: str = "normal", selection: np.ndarray | None = None) -> DabResult:
        """Lay one dab of *color* and bring *canvas* up to date under it."""
        dab = self._lay(canvas, x, y, kernel, opacity, flow, selection)
        if dab is None:
            return _NOTHING
        box, weight, damage = dab
        view = self._before[box].copy()
        laid = self._laid[box]
        if self._varied:
            color = self._mix(box, weight, color)
        _lay_over(view, laid, color, blend_mode)
        canvas[box] = view
        return damage

    def erase(self, canvas: np.ndarray, x: float, y: float, kernel: np.ndarray, *,
              opacity: float, flow: float = 1.0,
              selection: np.ndarray | None = None) -> DabResult:
        """Take one dab off the alpha of *canvas*."""
        dab = self._lay(canvas, x, y, kernel, opacity, flow, selection)
        if dab is None:
            return _NOTHING
        box, _weight, damage = dab
        view = self._before[box].copy()
        _erase_in_place(view, self._laid[box])
        canvas[box] = view
        return damage

    def copy(self, box: Box) -> tuple[np.ndarray, ...]:
        """What lies in *box*, for :meth:`put_back`."""
        return tuple(plane[box].copy() for plane in (self._laid, self._ink) if plane is not None)

    def put_back(self, box: Box, planes: tuple[np.ndarray, ...]) -> None:
        """Undo the dabs laid in *box* since :meth:`copy` returned *planes*."""
        for index, plane in enumerate(p for p in (self._laid, self._ink) if p is not None):
            plane[box] = planes[index] if index < len(planes) else 0.0

    # ---- steps of a dab --------------------------------------------------

    def _lay(self, canvas, x, y, kernel, opacity, flow, selection):
        """Add a dab to the wash; returns its box, its weights and its damage, or None."""
        opacity = max(0.0, min(1.0, float(opacity)))
        flow = max(0.0, min(1.0, float(flow)))
        clipped = dab_bbox(canvas.shape[:2], kernel.shape, x, y)
        if clipped is None or opacity <= 0.0 or flow <= 0.0:
            return None
        x0, y0, x1, y1, kx0, ky0, kx1, ky1 = clipped
        self._remember(canvas, x0, y0, x1, y1)
        box = (slice(y0, y1), slice(x0, x1))
        weight = np.minimum(kernel[ky0:ky1, kx0:kx1] * flow, 1.0).astype(np.float32, copy=False)
        weight = clip_to_selection(weight, selection, canvas.shape[:2], box)
        laid = self._laid[box]
        # A lighter dab over a darker one leaves it as it is.
        laid += np.maximum(opacity - laid, 0.0) * weight
        return box, weight, DabResult(x0, y0, x1 - x0, y1 - y0)

    def _remember(self, canvas: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> None:
        """Keep the layer under the box, unless the stroke has been there already."""
        height, width = canvas.shape[:2]
        if self._laid is None or self._laid.shape != (height, width):
            self._before = np.empty_like(canvas)
            self._kept = np.zeros((height // TILE + 1, width // TILE + 1), dtype=bool)
            self._laid = np.zeros((height, width), dtype=np.float32)
            self._ink = np.zeros((height, width, 4), dtype=np.float32) if self._varied else None
        first_row, first_column = y0 // TILE, x0 // TILE
        kept = self._kept[first_row:(y1 - 1) // TILE + 1, first_column:(x1 - 1) // TILE + 1]
        for row, column in np.argwhere(~kept):
            top, left = (first_row + row) * TILE, (first_column + column) * TILE
            tile = (slice(top, top + TILE), slice(left, left + TILE))
            self._before[tile] = canvas[tile]
        kept[...] = True

    def _mix(self, box: Box, weight: np.ndarray, color: tuple[int, int, int]) -> np.ndarray:
        """Lay *color* over the colours of the stroke in *box*; returns them, 0..255."""
        ink = self._ink[box]
        ink += (np.array([*color, 1.0], dtype=np.float32) - ink) * weight[..., None]
        return ink[..., :3] / np.maximum(ink[..., 3:], 1e-6)


def lay_dab(wash: StrokeWash | None, canvas: np.ndarray, x: float, y: float,
            kernel: np.ndarray, color: tuple[int, int, int], *, opacity: float,
            flow: float = 1.0, blend_mode: str = "normal",
            selection: np.ndarray | None = None) -> DabResult:
    """Paint one dab of a stroke: through its *wash*, or straight onto *canvas* without one."""
    if blend_mode == ERASE_MODE:
        return erase_dab(wash, canvas, x, y, kernel, opacity=opacity, flow=flow,
                         selection=selection)
    if wash is None:
        return apply_dab(canvas, x, y, kernel, color, opacity=opacity * flow,
                         blend_mode=blend_mode, selection=selection)
    return wash.paint(canvas, x, y, kernel, color, opacity=opacity, flow=flow,
                      blend_mode=blend_mode, selection=selection)


def erase_dab(wash: StrokeWash | None, canvas: np.ndarray, x: float, y: float,
              kernel: np.ndarray, *, opacity: float, flow: float = 1.0,
              selection: np.ndarray | None = None) -> DabResult:
    """The same for a stroke that takes away."""
    if wash is None:
        return apply_erase_dab(canvas, x, y, kernel, opacity=opacity * flow, selection=selection)
    return wash.erase(canvas, x, y, kernel, opacity=opacity, flow=flow, selection=selection)


def _lay_over(view: np.ndarray, laid: np.ndarray, color, blend_mode: str) -> None:
    """Composite *color* (one, or one per pixel) onto *view* by *laid*, in-place."""
    one_color = not isinstance(color, np.ndarray)
    if blend_mode == "normal" and one_color:
        _composite_normal_u8(view, laid, color)
        return
    if blend_mode == "normal":
        _composite_in_place(view, laid, color, blend_mode)
        return
    # There is nothing to blend with where the layer is empty: the paint is as picked.
    empty = view[..., 3] == 0
    if empty.any():
        _lay_over(view, laid * empty, color, "normal")
        laid = laid * ~empty
    _composite_in_place(view, laid, color, blend_mode)
