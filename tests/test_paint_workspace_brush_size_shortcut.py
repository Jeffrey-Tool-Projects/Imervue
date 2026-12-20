"""Tests for the ``[`` / ``]`` brush-size shortcut and its helper.

Phase 34e wires Photoshop / -style bracket-key brush sizing.
``step_brush_size`` clamps to the documented range, no-ops at the
boundary, and refreshes the status line so the change is visible.
"""
from __future__ import annotations

import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.paint_workspace import PaintWorkspace
from Imervue.user_settings.user_setting_dict import user_setting_dict

from _qt_skip import pytestmark  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _clean_state():
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    yield
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


def test_step_brush_size_increment(qapp):
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=12)   # noqa: SLF001
        new = ws.step_brush_size(+1)
        assert new == 13
        assert int(ws._state.brush.size) == 13   # noqa: SLF001
    finally:
        ws.deleteLater()


def test_step_brush_size_decrement(qapp):
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=12)   # noqa: SLF001
        new = ws.step_brush_size(-1)
        assert new == 11
        assert int(ws._state.brush.size) == 11   # noqa: SLF001
    finally:
        ws.deleteLater()


def test_step_brush_size_clamps_to_minimum(qapp):
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=2)   # noqa: SLF001
        ws.step_brush_size(-50)
        assert int(ws._state.brush.size) == ws.BRUSH_SIZE_MIN   # noqa: SLF001
    finally:
        ws.deleteLater()


def test_step_brush_size_clamps_to_maximum(qapp):
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=480)   # noqa: SLF001
        ws.step_brush_size(+999)
        assert int(ws._state.brush.size) == ws.BRUSH_SIZE_MAX   # noqa: SLF001
    finally:
        ws.deleteLater()


def test_step_brush_size_at_max_is_idempotent(qapp):
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=ws.BRUSH_SIZE_MAX)   # noqa: SLF001
        new = ws.step_brush_size(+1)
        # No further increase past the cap, helper returns the cap.
        assert new == ws.BRUSH_SIZE_MAX
    finally:
        ws.deleteLater()


def test_step_brush_size_returns_zero_when_state_missing(qapp):
    """The helper must degrade gracefully if ``_state`` was never built —
    a no-state shortcut press shouldn't crash the app."""
    ws = PaintWorkspace()
    try:
        ws._state = None    # noqa: SLF001
        assert ws.step_brush_size(+1) == 0
    finally:
        ws.deleteLater()


def test_bracket_keys_step_in_proportion_and_show_the_size(qapp):
    """The [ / ] shortcuts stepped 1 px without the on-canvas size readout."""
    ws = PaintWorkspace()
    try:
        ws._state.set_brush(size=100)
        bumps: list[int] = []
        hud = ws._canvas._size_hud  # noqa: SLF001
        original_bump = hud.bump
        hud.bump = lambda *a, **k: (bumps.append(1), original_bump(*a, **k))[1]
        assert ws.bump_brush_size(larger=True) == 115
        assert ws.bump_brush_size(larger=False) < 115
        assert len(bumps) == 2
    finally:
        ws.deleteLater()


def test_quick_mask_mode_drives_the_cursor_flag(qapp):
    """View > Quick Mask only recoloured the cursor; the real mode never did."""
    ws = PaintWorkspace()
    try:
        assert ws.enter_quick_mask()
        assert ws.state().quick_mask_active is True
        assert ws.exit_quick_mask()
        assert ws.state().quick_mask_active is False
    finally:
        ws.deleteLater()


def test_the_history_dock_lists_the_steps_and_jumps(qapp):
    """It always read "(no undo states yet)": nothing ever filled it."""
    ws = PaintWorkspace()
    try:
        layer = ws.canvas().document().active_layer()
        layer.image[0, 0] = (5, 0, 0, 255)
        ws._on_dispatcher_commit(label="Brush")   # noqa: SLF001
        layer.image[0, 0] = (9, 0, 0, 255)
        ws._on_dispatcher_commit(label="Fill")    # noqa: SLF001
        dock_list = ws._history_dock._list        # noqa: SLF001
        assert [dock_list.item(i).text() for i in range(dock_list.count())] == [
            "Opened", "Brush", "Fill"]
        assert dock_list.currentRow() == 2
        ws.jump_to_history_state(1)
        assert int(layer.image[0, 0, 0]) == 5
        assert dock_list.currentRow() == 1
    finally:
        ws.deleteLater()
