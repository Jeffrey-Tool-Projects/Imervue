"""Which button pans the Paint canvas, and which release ends the pan."""
from __future__ import annotations

from PySide6.QtCore import Qt

from Imervue.paint.pan_gesture import PanGesture

LEFT = Qt.MouseButton.LeftButton
MIDDLE = Qt.MouseButton.MiddleButton
RIGHT = Qt.MouseButton.RightButton


def test_middle_drag_always_pans():
    assert PanGesture().starts_pan(MIDDLE, "brush")


def test_left_drag_pans_only_with_the_hand_tool_or_space_held():
    gesture = PanGesture()
    assert not gesture.starts_pan(LEFT, "brush")
    assert gesture.starts_pan(LEFT, "hand")
    gesture.space_held = True
    assert gesture.starts_pan(LEFT, "brush")
    assert not gesture.starts_pan(RIGHT, "brush")


def test_alt_no_longer_belongs_to_the_pan():
    """Alt+drag panned, so the eyedropper, clone source and zoom-out never saw Alt."""
    assert not PanGesture().starts_pan(LEFT, "eyedropper")


def test_only_the_starting_buttons_release_ends_the_pan():
    """A Hand-tool drag never ended: its release did not look like a pan button."""
    gesture = PanGesture()
    gesture.begin(LEFT)
    assert gesture.active
    assert not gesture.ends_with(MIDDLE)
    assert gesture.ends_with(LEFT)
    gesture.end()
    assert not gesture.active
    assert not gesture.ends_with(LEFT)


def test_reset_forgets_space_and_the_pan():
    gesture = PanGesture(space_held=True)
    gesture.begin(MIDDLE)
    gesture.reset()
    assert not gesture.space_held and not gesture.active
