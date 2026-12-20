"""Tests for Paint's Qt-free clipboard rules."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint.clipboard_ops import (
    Clip,
    as_rgba,
    copy_pixels,
    cut_pixels,
    paste_centre,
    selection_bounds,
)


def _layer():
    image = np.zeros((10, 12, 4), dtype=np.uint8)
    image[..., 0] = np.arange(12, dtype=np.uint8)
    image[..., 3] = 255
    return image


class TestSelectionBounds:
    def test_no_mask_is_the_whole_canvas(self):
        assert selection_bounds(None, (10, 12)) == (0, 0, 12, 10)

    def test_a_mask_gives_its_box(self):
        mask = np.zeros((10, 12), dtype=bool)
        mask[2:5, 3] = True
        mask[4, 7] = True
        assert selection_bounds(mask, (10, 12)) == (3, 2, 5, 3)

    @pytest.mark.parametrize("mask", [np.zeros((10, 12), dtype=bool), np.ones((3, 3), dtype=bool)])
    def test_an_empty_or_mismatched_mask_gives_none(self, mask):
        assert selection_bounds(mask, (10, 12)) is None


class TestCopyAndCut:
    def test_copy_without_a_selection_takes_the_layer(self):
        layer = _layer()
        clip = copy_pixels(layer, None)
        assert clip.origin == (0, 0) and clip.canvas_shape == (10, 12)
        assert np.array_equal(clip.pixels, layer)
        clip.pixels[:] = 0
        assert layer[..., 3].all()                      # a copy, not a view

    def test_copy_crops_and_clears_outside_the_selection(self):
        mask = np.zeros((10, 12), dtype=bool)
        mask[1:3, 4:6] = True
        mask[2, 4] = False
        clip = copy_pixels(_layer(), mask)
        assert clip.origin == (4, 1) and clip.pixels.shape == (2, 2, 4)
        assert clip.pixels[1, 0, 3] == 0 and clip.pixels[0, 0, 3] == 255
        assert clip.pixels[0, 1, 0] == 5

    def test_copy_of_an_empty_selection_is_none(self):
        assert copy_pixels(_layer(), np.zeros((10, 12), dtype=bool)) is None
        assert cut_pixels(_layer(), np.zeros((10, 12), dtype=bool)) is None

    def test_cut_clears_only_the_selection(self):
        layer = _layer()
        mask = np.zeros((10, 12), dtype=bool)
        mask[0:2, 0:2] = True
        clip = cut_pixels(layer, mask)
        assert clip.pixels[..., 3].all()
        assert not layer[0:2, 0:2, 3].any() and layer[5, 5, 3] == 255

    def test_cut_without_a_selection_clears_the_layer(self):
        layer = _layer()
        cut_pixels(layer, None)
        assert not layer.any()


class TestPasteCentre:
    def test_our_own_copy_goes_back_where_it_came_from(self):
        clip = Clip(pixels=np.zeros((4, 6, 4), dtype=np.uint8), origin=(10, 20),
                    canvas_shape=(100, 200))
        assert paste_centre((4, 6), (100, 200), clip) == (13, 22)

    @pytest.mark.parametrize(("pixels_shape", "canvas_shape"), [
        ((5, 6), (100, 200)),       # another image: different size
        ((4, 6), (100, 201)),       # another canvas size
    ])
    def test_anything_else_lands_in_the_middle(self, pixels_shape, canvas_shape):
        clip = Clip(pixels=np.zeros((4, 6, 4), dtype=np.uint8), origin=(10, 20),
                    canvas_shape=(100, 200))
        assert paste_centre(pixels_shape, canvas_shape, clip) == (canvas_shape[1] // 2,
                                                                  canvas_shape[0] // 2)

    def test_without_a_copy_the_middle(self):
        assert paste_centre((4, 6), (100, 200), None) == (100, 50)


class TestAsRgba:
    def test_rgb_gets_an_opaque_alpha(self):
        out = as_rgba(np.full((2, 3, 3), 7, dtype=np.uint8))
        assert out.shape == (2, 3, 4) and (out[..., 3] == 255).all() and (out[..., 0] == 7).all()

    def test_grey_becomes_rgba(self):
        out = as_rgba(np.full((2, 2), 9, dtype=np.uint8))
        assert out.shape == (2, 2, 4) and (out[..., :3] == 9).all()

    def test_rgba_is_kept(self):
        rgba = np.arange(16, dtype=np.uint8).reshape(2, 2, 4)
        assert np.array_equal(as_rgba(rgba), rgba)
