"""Tests for holding a Paint tool key to borrow the tool."""
from __future__ import annotations

from Imervue.paint.spring_tool import HOLD_MS, SpringTool


def test_a_held_key_returns_to_the_previous_tool():
    spring = SpringTool()
    spring.picked("eraser", "brush", 1000)
    assert spring.armed
    assert spring.released("eraser", 1000 + HOLD_MS) == "brush"
    assert not spring.armed


def test_a_tap_keeps_the_new_tool():
    spring = SpringTool()
    spring.picked("eraser", "brush", 1000)
    assert spring.released("eraser", 1000 + HOLD_MS - 1) is None
    assert not spring.armed


def test_auto_repeat_keeps_the_first_press():
    spring = SpringTool()
    spring.picked("eraser", "brush", 1000)
    spring.picked("eraser", "eraser", 1100)            # the key repeating
    spring.picked("eraser", "eraser", 1200)
    assert spring.released("eraser", 1000 + HOLD_MS) == "brush"


def test_another_key_going_up_changes_nothing():
    spring = SpringTool()
    spring.picked("eraser", "brush", 0)
    assert spring.released("fill", 5000) is None
    assert spring.released(None, 5000) is None
    assert spring.armed


def test_picking_the_active_tool_or_clearing_disarms():
    spring = SpringTool()
    spring.picked("brush", "brush", 0)
    assert not spring.armed
    spring.picked("eraser", "brush", 0)
    spring.clear()
    assert spring.released("eraser", 5000) is None


def test_a_second_tool_key_replaces_the_borrow():
    spring = SpringTool()
    spring.picked("eraser", "brush", 0)
    spring.picked("fill", "eraser", 100)
    assert spring.released("fill", 100 + HOLD_MS) == "eraser"
