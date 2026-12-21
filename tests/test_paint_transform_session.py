"""Tests for the Transform tool's Qt-free half: start box, overlay, warp."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from Imervue.paint.transform_handles import from_rect
from Imervue.paint.transform_session import (
    OVERLAY_KIND,
    TransformSession,
    content_rect,
    source_coordinates,
    warp_to_box,
)


def _layer(h=40, w=40):
    return np.zeros((h, w, 4), dtype=np.uint8)


class TestContentRect:
    def test_the_selection_wins(self):
        mask = np.zeros((40, 40), dtype=bool)
        mask[5:9, 10:30] = True
        assert content_rect(_layer(), mask) == (10, 5, 20, 4)

    def test_without_a_selection_the_visible_pixels(self):
        image = _layer()
        image[3:7, 2:4, 3] = 200
        assert content_rect(image, None) == (2, 3, 2, 4)

    def test_an_empty_selection_falls_back_to_the_visible_pixels(self):
        image = _layer()
        image[1, 1, 3] = 1
        assert content_rect(image, np.zeros((40, 40), dtype=bool)) == (1, 1, 1, 1)

    def test_a_transparent_layer_or_a_mismatched_mask_gives_the_whole_canvas(self):
        assert content_rect(_layer(30, 50), None) == (0, 0, 50, 30)
        assert content_rect(_layer(30, 50), np.ones((5, 5), dtype=bool)) == (0, 0, 50, 30)

    def test_an_image_without_alpha_gives_the_whole_canvas(self):
        assert content_rect(np.zeros((8, 6, 3), dtype=np.uint8), None) == (0, 0, 6, 8)


class TestSession:
    def test_begin_copies_a_selection_and_ignores_an_empty_one(self):
        mask = np.zeros((40, 40), dtype=bool)
        mask[0:10, 0:10] = True
        session = TransformSession.begin(_layer(), mask)
        mask[:] = False
        assert session.selection is not None and session.selection.any()
        assert TransformSession.begin(_layer(), np.zeros((40, 40), dtype=bool)).selection is None

    def test_changed_follows_the_box(self):
        session = TransformSession.begin(_layer(), None)
        assert not session.changed
        session.box = replace(session.box, cx=session.box.cx + 1)
        assert session.changed

    def test_the_overlay_has_the_outline_handles_and_stalk(self):
        session = TransformSession.begin(_layer(), None)
        overlay = session.overlay()
        assert overlay["kind"] == OVERLAY_KIND
        assert overlay["corners"] == [(0, 0), (40, 0), (40, 40), (0, 40)]
        assert len(overlay["handles"]) == 8
        assert overlay["top"] == (20, 0)
        assert overlay["rotate"][0] == pytest.approx(20) and overlay["rotate"][1] < 0

    def test_apply_without_a_selection_moves_the_boxed_pixels(self):
        image = _layer()
        image[0:10, 0:10] = 255
        session = TransformSession.begin(image, None)
        session.box = replace(session.box, cx=session.box.cx + 20)
        out, moved = session.apply(image)
        assert moved is None
        assert out[5, 25, 3] == 255 and out[5, 5, 3] == 0

    def test_apply_with_a_selection_returns_the_moved_selection(self):
        image = _layer()
        image[0:10, 0:10] = 255
        mask = image[:, :, 3] > 0
        session = TransformSession.begin(image, mask)
        session.box = replace(session.box, cy=session.box.cy + 20)
        out, moved = session.apply(image)
        assert moved is not None and moved[25, 5] and not moved[5, 5]
        assert out[25, 5, 3] == 255


class TestWarp:
    def test_the_identity_returns_copies(self):
        image = _layer()
        mask = np.ones((40, 40), dtype=bool)
        box = from_rect(0, 0, 40, 40)
        out, moved = warp_to_box(image, mask, box, box)
        assert out is not image and moved is not mask
        assert np.array_equal(out, image)

    def test_an_empty_mask_changes_nothing(self):
        image = _layer()
        image[:] = 9
        out, moved = warp_to_box(image, np.zeros((40, 40), dtype=bool),
                                 from_rect(0, 0, 10, 10), from_rect(20, 20, 10, 10))
        assert np.array_equal(out, image) and not moved.any()

    def test_a_wider_box_stretches_horizontally_only(self):
        image = _layer()
        image[0:10, 0:10] = 255
        mask = image[:, :, 3] > 0
        out, moved = warp_to_box(image, mask, from_rect(0, 0, 10, 10), from_rect(0, 0, 20, 10))
        assert out[5, 15, 3] == 255 and moved[5, 15]
        assert out[15, 5, 3] == 0

    def test_a_half_turn_maps_a_corner_to_the_opposite_one(self):
        source = from_rect(0, 0, 10, 10)
        target = replace(source, rotation_deg=180.0)
        xs, ys = source_coordinates(np.array([1.0]), np.array([1.0]), source, target)
        assert (xs[0], ys[0]) == pytest.approx((9.0, 9.0))

    def test_a_quarter_turn_reads_from_the_turned_position(self):
        source = from_rect(0, 0, 10, 10)
        target = replace(source, rotation_deg=90.0)
        # Clockwise on screen: the box's top-left lands at its top-right.
        xs, ys = source_coordinates(np.array([9.0]), np.array([1.0]), source, target)
        assert (xs[0], ys[0]) == pytest.approx((1.0, 1.0))
