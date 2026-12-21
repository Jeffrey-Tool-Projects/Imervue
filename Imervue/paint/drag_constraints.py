"""Shift while dragging a shape: a square / circle, or a line at a 45° step.

Qt-free, so the shape and selection tools share one rule and the tests need
no display. Esc's "drop what is being dragged" uses :data:`ESC_CANCELS`.
"""
from __future__ import annotations

import math

# Qt.KeyboardModifier.ShiftModifier.value; PointerEvent carries plain ints.
SHIFT_BIT = 0x02000000

# Tools whose drag only previews until it is let go (or closed), so Esc can
# drop it without having painted anything.
ESC_CANCELS = frozenset({
    "shape_rect", "shape_ellipse", "shape_line", "shape_polygon",
    "select_rect", "select_lasso", "bezier_pen", "speech_bubble", "crop",
})

_STEP = math.pi / 4.0


def shift_held(modifiers: int) -> bool:
    """True when Shift is in a PointerEvent's modifier bits."""
    return bool(int(modifiers) & SHIFT_BIT)


def square_corner(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
    """*end* moved so the box from *start* is square, on the side the drag went.

    The longer side wins, so the shape never shrinks under the cursor.
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    side = max(abs(dx), abs(dy))
    return (start[0] + math.copysign(side, dx or 1.0), start[1] + math.copysign(side, dy or 1.0))


def snap_angle(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
    """*end* turned about *start* onto the nearest multiple of 45°, keeping the length."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0.0:
        return end
    angle = round(math.atan2(dy, dx) / _STEP) * _STEP
    return (start[0] + round(length * math.cos(angle), 9),
            start[1] + round(length * math.sin(angle), 9))


def constrained(start: tuple[float, float], end: tuple[float, float], modifiers: int, *,
                line: bool = False) -> tuple[float, float]:
    """*end* as the drag should use it: unchanged without Shift, else squared or snapped."""
    if not shift_held(modifiers):
        return end
    return snap_angle(start, end) if line else square_corner(start, end)
