"""One run of Paint's Transform tool: the box being dragged, its overlay, its result.

The Transform tool (Ctrl+T) shows a box with handles around the selection, or
around the layer's visible pixels when nothing is selected. Dragging a handle
only changes the box; Enter warps the pixels into it (one undo step) and Esc
drops it. This module is the Qt-free part: where the box starts, what the
canvas draws, and the warp itself.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from Imervue.paint.selection_transform import bilinear_sample_rgba, bilinear_sample_scalar
from Imervue.paint.transform_handles import (
    HANDLE_N,
    HANDLE_ROTATE,
    TransformBox,
    from_rect,
    handle_positions,
)

# The overlay kind the canvas draws for a transform box.
OVERLAY_KIND = "transform_box"
_ALPHA = 3


def content_rect(canvas: np.ndarray, selection: np.ndarray | None) -> tuple[int, int, int, int]:
    """The (x, y, w, h) the box starts around: the selection, else the visible pixels.

    An empty selection or a fully transparent layer falls back to the whole
    canvas, so the tool always has something to grab.
    """
    h, w = canvas.shape[:2]
    if selection is not None and selection.shape == (h, w) and selection.any():
        mask = selection
    elif canvas.ndim == 3 and canvas.shape[2] > _ALPHA:
        mask = canvas[:, :, _ALPHA] > 0
    else:
        mask = None
    if mask is None or not mask.any():
        return (0, 0, w, h)
    ys = np.flatnonzero(mask.any(axis=1))
    xs = np.flatnonzero(mask.any(axis=0))
    return (int(xs[0]), int(ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1))


@dataclass
class TransformSession:
    """The box as it was when the tool started, and as the user has dragged it."""

    source: TransformBox
    box: TransformBox
    selection: np.ndarray | None = None

    @classmethod
    def begin(cls, canvas: np.ndarray, selection: np.ndarray | None) -> TransformSession:
        """Start a box around the selection, or the layer's visible pixels."""
        box = from_rect(*content_rect(canvas, selection))
        usable = selection if selection is not None and selection.any() else None
        return cls(source=box, box=box, selection=None if usable is None else usable.copy())

    @property
    def changed(self) -> bool:
        """True once a drag moved, resized or turned the box."""
        return self.box != self.source

    def overlay(self) -> dict:
        """What the canvas draws: the outline, the handles and the rotation stalk."""
        points = handle_positions(self.box)
        corners = [points[k] for k in ("nw", "ne", "se", "sw")]
        handles = [xy for k, xy in points.items() if k != HANDLE_ROTATE]
        return {
            "kind": OVERLAY_KIND,
            "corners": corners,
            "handles": handles,
            "rotate": points[HANDLE_ROTATE],
            "top": points[HANDLE_N],
        }

    def apply(self, canvas: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        """The layer with the boxed pixels warped into the box, and the moved selection."""
        mask = self.selection
        if mask is None:
            x, y, w, h = _rect_of(self.source)
            mask = np.zeros(canvas.shape[:2], dtype=bool)
            mask[y:y + h, x:x + w] = True
        image, moved = warp_to_box(canvas, mask, self.source, self.box)
        return image, (moved if self.selection is not None else None)


def _rect_of(box: TransformBox) -> tuple[int, int, int, int]:
    x = int(round(box.cx - box.width / 2.0))
    y = int(round(box.cy - box.height / 2.0))
    return (max(0, x), max(0, y), int(round(box.width)), int(round(box.height)))


def source_coordinates(xs: np.ndarray, ys: np.ndarray, source: TransformBox,
                       target: TransformBox) -> tuple[np.ndarray, np.ndarray]:
    """Where each output pixel (xs, ys) reads from, mapping *target* back onto *source*.

    The inverse of: scale the source box to the target's size, turn it by the
    target's rotation about its centre, and move it to the target's centre.
    """
    rad = math.radians(target.rotation_deg - source.rotation_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    dx = xs - target.cx
    dy = ys - target.cy
    local_x = cos_a * dx + sin_a * dy
    local_y = -sin_a * dx + cos_a * dy
    return (source.cx + local_x * (source.width / target.width),
            source.cy + local_y * (source.height / target.height))


def warp_to_box(image: np.ndarray, mask: np.ndarray, source: TransformBox,
                target: TransformBox) -> tuple[np.ndarray, np.ndarray]:
    """Move the *mask*ed pixels of *image* from the *source* box into the *target* box.

    Returns ``(new_image, new_mask)`` and leaves the inputs alone. Where the
    pixels came from becomes transparent unless the warped pixels land there.
    """
    if source == target or not mask.any():
        return image.copy(), mask.copy()
    h, w = image.shape[:2]
    ys, xs = np.indices((h, w), dtype=np.float32)
    src_x, src_y = source_coordinates(xs, ys, source, target)
    cut = np.zeros_like(image)
    cut[mask] = image[mask]
    sampled = bilinear_sample_rgba(cut, src_x.astype(np.float32), src_y.astype(np.float32))
    moved = bilinear_sample_scalar(mask.astype(np.float32), src_x.astype(np.float32),
                                   src_y.astype(np.float32)) > 0.5
    out = image.copy()
    out[mask] = 0
    out[moved] = sampled[moved]
    return out, moved
