"""Shared bounded viewport geometry for wall rendering, loading and eviction."""
from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from Imervue.gpu_image_view.tile_focus import scroll_offset_to_reveal
from Imervue.gpu_image_view.tile_layout import (
    centred_margin, clamp_grid_offset, tile_grid_layout,
)
from Imervue.system.ui_scale import scaled_px

if TYPE_CHECKING:
    import numpy as np
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

DEFAULT_TILE_BASE = 256
VIEWPORT_BUFFER = 1
# Room under each tile for its file name, at 100 % UI scale.
CAPTION_PX = 22


def caption_height() -> int:
    """Height of the file-name line under a tile, at the UI scale."""
    return scaled_px(CAPTION_PX)


@dataclass(frozen=True)
class TileViewport:
    """A frame's grid geometry and conservative maximum cached tile extent."""

    count: int
    cols: int
    cell: float
    draw_scale: float
    base: float
    width: float
    height: float
    offset_x: float
    offset_y: float
    extent: tuple[float, float]
    row_pitch: float = 0.0   # from one row to the next; 0: the same as ``cell``

    @property
    def pitch(self) -> float:
        """Distance between rows: a cell and the caption line under it."""
        return self.row_pitch or self.cell

    @property
    def box(self) -> float:
        """Side of the square each thumbnail stands in."""
        return self.base * self.draw_scale

    def indices(self, *, buffer: int = VIEWPORT_BUFFER) -> Iterator[int]:
        """Yield candidate indices by row/column, without scanning the library."""
        if self.count <= 0 or self.cell <= 0 or self.width <= 0 or self.height <= 0:
            return
        if not all(math.isfinite(v) for v in (
            self.cell, self.offset_x, self.offset_y, *self.extent,
        )):
            return
        pad = max(0, int(buffer))
        first_row, last_row = self._range(
            self.offset_y, self.extent[1], self.height,
            (self.count - 1) // self.cols, pad, self.pitch,
        )
        first_col, last_col = self._range(
            self.offset_x, self.extent[0], self.width, self.cols - 1, pad, self.cell,
        )
        for row in range(first_row, last_row + 1):
            start = row * self.cols
            for col in range(first_col, min(last_col + 1, self.count - start)):
                yield start + col

    @staticmethod
    def _range(offset, extent, viewport, last, pad, step):
        low = math.floor((-offset - extent) / step) + 1
        high = math.ceil((viewport - offset) / step) - 1
        return max(0, low - pad), min(last, high + pad)

    def origin(self, index: int) -> tuple[float, float]:
        """Return the screen origin for one model index."""
        row, col = divmod(index, self.cols)
        return col * self.cell + self.offset_x, row * self.pitch + self.offset_y

    def image_rect(self, index: int, shape: tuple[int, ...]) -> tuple[float, float, float, float]:
        """Screen rect of a decoded thumbnail (``array.shape``) in its square.

        Photos are centred across and stand on the square's bottom edge, so the
        names of a row share one line and each stays against its own photo. An
        image larger than the square (an SVG, the original size) keeps the
        square's top-left corner.
        """
        x, y = self.origin(index)
        width, height = shape[1] * self.draw_scale, shape[0] * self.draw_scale
        x += max(0.0, (self.box - width) / 2)
        y += max(0.0, self.box - height)
        return x, y, x + width, y + height


def base_tile_size(view: GPUImageView) -> float:
    """Keep the first original-size sample stable through cache eviction and refill."""
    size = getattr(view, "thumbnail_size", DEFAULT_TILE_BASE)
    sample = getattr(view, "_original_tile_base", None)
    if size is not None:
        if sample is not None:
            view._original_tile_base = None
        return size
    generation = getattr(view, "_load_generation", None)
    if sample is not None and sample[0] == generation:
        return sample[1]
    cache = getattr(view, "tile_cache", {})
    if cache:
        shape = getattr(next(iter(cache.values())), "shape", ())
        if len(shape) >= 2:
            if generation is not None:
                view._original_tile_base = (generation, shape[1])
            return shape[1]
    return DEFAULT_TILE_BASE


def record_tile_extent(view: GPUImageView, image: np.ndarray) -> None:
    """Keep an O(1) conservative extent for decoded images, including large SVGs."""
    shape = getattr(image, "shape", ())
    if len(shape) < 2:
        return
    width, height = getattr(view, "_tile_max_dimensions", (0, 0))
    view._tile_max_dimensions = (max(width, shape[1]), max(height, shape[0]))


def viewport_for(view: GPUImageView) -> TileViewport:
    """Build geometry, or reuse the renderer's immutable current-frame geometry."""
    frame = getattr(view, "_frame_tile_viewport", None)
    if isinstance(frame, TileViewport):
        return frame
    base = base_tile_size(view)
    width = getattr(view, "width", lambda: 512)()
    height = getattr(view, "height", lambda: 512)()
    dpr = getattr(view, "devicePixelRatio", lambda: 1.)()
    padding = getattr(view, "tile_padding", 0.)
    scale, cell, cols = tile_grid_layout(
        width, base, getattr(view, "tile_scale", 1.), padding, dpr)
    gap = padding / dpr if dpr > 0 else padding
    dimensions = getattr(view, "_tile_max_dimensions", None)
    if dimensions is None:
        # Legacy/fake views have no tracked extent; inspect the CACHE, never
        # the model list. Production landing paths maintain the bound in O(1).
        shapes = [image.shape[:2] for image in getattr(view, "tile_cache", {}).values()
                  if len(getattr(image, "shape", ())) >= 2]
        dimensions = (max((w for _, w in shapes), default=0),
                      max((h for h, _ in shapes), default=0))
    extent = (max(base, dimensions[0]) * scale, max(base, dimensions[1]) * scale)
    return TileViewport(
        len(view.model.images), cols, cell, scale, base, width, height,
        getattr(view, "grid_offset_x", 0.) + centred_margin(width, cols, cell, gap),
        getattr(view, "grid_offset_y", 0.) + gap, extent, cell + caption_height(),
    )


def _scroll_extent(frame: TileViewport, view: GPUImageView) -> float:
    """What a row needs below its scroll position: the tile, its caption and the wall's edges."""
    edge = frame.offset_y - getattr(view, "grid_offset_y", 0.)
    return frame.box + caption_height() + 2 * edge


def clamp_wall_scroll(view: GPUImageView) -> None:
    """Hold ``grid_offset_y`` inside the wall's content, as laid out right now."""
    frame = viewport_for(view)
    view.grid_offset_y = clamp_grid_offset(
        view.grid_offset_y, frame.count, frame.cols, frame.pitch,
        _scroll_extent(frame, view), frame.height)


def reveal_tile(view: GPUImageView, index: int) -> None:
    """Scroll the wall just enough to show tile *index* with its caption."""
    frame = viewport_for(view)
    view.grid_offset_y = scroll_offset_to_reveal(
        index, frame.cols, frame.pitch, _scroll_extent(frame, view),
        view.grid_offset_y, frame.height)


def scroll_to_tile(view: GPUImageView, index: int) -> None:
    """Jump to tile *index*, its row a third of the way down (Go to Image, Search)."""
    frame = viewport_for(view)
    view.grid_offset_y = -((index // frame.cols) * frame.pitch) + frame.height / 3
    clamp_wall_scroll(view)
