"""Paint's Cut / Copy / Paste, Qt-free: which pixels go out and where they come back.

Copy takes the selected pixels of the active layer (the whole layer when
nothing is selected), cropped to the selection's bounds with everything
outside the selection made transparent. Cut does the same and clears them.
Paste puts an image on a new layer: back where it was copied from when it is
our own copy on a canvas of the same size, otherwise in the canvas centre.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_ALPHA = 3


@dataclass(frozen=True)
class Clip:
    """Pixels on their way to the clipboard and the canvas spot they came from."""

    pixels: np.ndarray                  # HxWx4 uint8 RGBA
    origin: tuple[int, int]             # top-left (x, y) on the source canvas
    canvas_shape: tuple[int, int]       # (height, width) of the source canvas


def selection_bounds(mask: np.ndarray | None,
                     shape: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """(x, y, w, h) of *mask*, the whole *shape* for no mask, ``None`` for an empty one."""
    if mask is None:
        return (0, 0, shape[1], shape[0])
    if mask.shape != shape or not mask.any():
        return None
    ys = np.flatnonzero(mask.any(axis=1))
    xs = np.flatnonzero(mask.any(axis=0))
    return (int(xs[0]), int(ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1))


def copy_pixels(layer: np.ndarray, selection: np.ndarray | None) -> Clip | None:
    """The selected pixels of *layer* as a :class:`Clip`; ``None`` for an empty selection."""
    shape = layer.shape[:2]
    bounds = selection_bounds(selection, shape)
    if bounds is None:
        return None
    x, y, w, h = bounds
    pixels = layer[y:y + h, x:x + w].copy()
    if selection is not None:
        pixels[~selection[y:y + h, x:x + w]] = 0
    return Clip(pixels=pixels, origin=(x, y), canvas_shape=(int(shape[0]), int(shape[1])))


def cut_pixels(layer: np.ndarray, selection: np.ndarray | None) -> Clip | None:
    """Copy like :func:`copy_pixels`, then clear those pixels of *layer* in place."""
    clip = copy_pixels(layer, selection)
    if clip is None:
        return None
    if selection is None:
        layer[...] = 0
    else:
        layer[selection] = 0
    return clip


def paste_centre(pixels_shape: tuple[int, int], canvas_shape: tuple[int, int],
                 clip: Clip | None) -> tuple[int, int]:
    """Where the pasted image's centre goes on a canvas of *canvas_shape*.

    *clip* is the last copy made here: when the image being pasted is that copy
    (same size) and the canvas is the size it was copied from, it goes back to
    the same spot; anything else lands in the middle of the canvas.
    """
    h, w = int(pixels_shape[0]), int(pixels_shape[1])
    if (clip is not None and clip.pixels.shape[:2] == (h, w)
            and clip.canvas_shape == (int(canvas_shape[0]), int(canvas_shape[1]))):
        return (clip.origin[0] + w // 2, clip.origin[1] + h // 2)
    return (int(canvas_shape[1]) // 2, int(canvas_shape[0]) // 2)


def as_rgba(pixels: np.ndarray) -> np.ndarray:
    """*pixels* as HxWx4 uint8, adding an opaque alpha to an RGB or grey image."""
    arr = np.asarray(pixels)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    if arr.shape[2] == _ALPHA:
        alpha = np.full(arr.shape[:2] + (1,), 255, dtype=np.uint8)
        arr = np.concatenate([arr.astype(np.uint8), alpha], axis=-1)
    return np.ascontiguousarray(arr[:, :, :4].astype(np.uint8))
