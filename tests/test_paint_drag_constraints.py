"""Tests for Paint's Shift drag constraints."""
from __future__ import annotations

import pytest

from Imervue.paint.drag_constraints import (
    ESC_CANCELS,
    SHIFT_BIT,
    constrained,
    shift_held,
    snap_angle,
    square_corner,
)


def test_shift_held_reads_the_bit():
    assert shift_held(SHIFT_BIT) and shift_held(SHIFT_BIT | 0x04000000)
    assert not shift_held(0) and not shift_held(0x04000000)


@pytest.mark.parametrize(("end", "expected"), [
    ((30, 15), (30, 30)),         # the longer side wins
    ((15, 30), (30, 30)),
    ((-10, 4), (-10, 10)),        # keeps the side the drag went
    ((4, -20), (20, -20)),
    ((0, 0), (0, 0)),
    ((0, 7), (7, 7)),             # no horizontal travel: grows to the right
])
def test_square_corner(end, expected):
    assert square_corner((0, 0), end) == pytest.approx(expected)


@pytest.mark.parametrize(("end", "expected"), [
    ((10, 1), (10.0498756, 0.0)),
    ((10, 9), (9.5137, 9.5137)),
    ((-1, 10), (0.0, 10.0498756)),
    ((0, 0), (0, 0)),
])
def test_snap_angle_keeps_the_length(end, expected):
    assert snap_angle((0, 0), end) == pytest.approx(expected, abs=1e-3)


def test_constrained_only_with_shift():
    assert constrained((0, 0), (30, 15), 0) == (30, 15)
    assert constrained((0, 0), (30, 15), SHIFT_BIT) == pytest.approx((30, 30))
    assert constrained((0, 0), (30, 2), SHIFT_BIT, line=True)[1] == pytest.approx(0.0)


def test_esc_cancels_only_preview_tools():
    assert {"shape_rect", "select_rect", "crop"} <= ESC_CANCELS
    assert not {"brush", "eraser", "fill", "move"} & ESC_CANCELS
