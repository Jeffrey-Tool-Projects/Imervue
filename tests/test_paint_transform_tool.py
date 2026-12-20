"""Tests for the Transform tool: handles, Enter applies, Esc drops, one undo step."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.canvas import PointerEvent
from Imervue.paint.paint_workspace import PaintWorkspace
from Imervue.paint.tool_dispatcher import DispatcherHooks, ToolDispatcher, _TransformHandleTool
from Imervue.paint.transform_handles import HANDLE_E, HANDLE_ROTATE, handle_positions
from Imervue.user_settings.user_setting_dict import user_setting_dict

from _qt_skip import pytestmark  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _clean_state():
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    yield
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


@pytest.fixture
def state():
    return ts.load_tool_state()


@pytest.fixture
def canvas():
    return np.full((64, 64, 4), 255, dtype=np.uint8)


def _press(x, y):
    return PointerEvent(phase="press", x=x, y=y, button=1, modifiers=0, pressure=1.0)


def _move(x, y, button=1):
    return PointerEvent(phase="move", x=x, y=y, button=button, modifiers=0, pressure=1.0)


def _release(x, y):
    return PointerEvent(phase="release", x=x, y=y, button=0, modifiers=0, pressure=1.0)


class _Recorder:
    def __init__(self):
        self.overlays = []
        self.selections = []

    def overlay(self, value):
        self.overlays.append(value)

    def selection(self, mask):
        self.selections.append(mask)


def _tool(state, selection=None):
    rec = _Recorder()
    tool = _TransformHandleTool(state, rec.overlay, lambda: selection, rec.selection)
    return tool, rec


# ---------------------------------------------------------------------------
# The tool on its own
# ---------------------------------------------------------------------------


def test_a_hover_shows_the_box_around_the_canvas(state, canvas):
    tool, rec = _tool(state)
    assert tool.handle(_move(5, 5, button=0), canvas) is False
    box = tool.session.box
    assert (box.cx, box.cy, box.width, box.height) == pytest.approx((32, 32, 64, 64))
    assert rec.overlays[-1]["kind"] == "transform_box"
    assert len(rec.overlays[-1]["handles"]) == 8


def test_the_box_starts_around_the_selection(state, canvas):
    mask = np.zeros((64, 64), dtype=bool)
    mask[10:20, 30:50] = True
    tool, _ = _tool(state, mask)
    tool.handle(_move(0, 0, button=0), canvas)
    box = tool.session.box
    assert (box.cx, box.cy, box.width, box.height) == pytest.approx((40, 15, 20, 10))


def test_dragging_the_inside_moves_the_box_but_not_the_pixels(state, canvas):
    before = canvas.copy()
    tool, rec = _tool(state)
    tool.handle(_press(32, 32), canvas)
    tool.handle(_move(42, 37), canvas)
    assert (tool.session.box.cx, tool.session.box.cy) == pytest.approx((42, 37))
    assert np.array_equal(canvas, before)
    assert rec.overlays[-1]["corners"][0] == pytest.approx((10, 5))


def test_dragging_the_e_handle_widens_the_box(state, canvas):
    tool, _ = _tool(state)
    tool.handle(_move(0, 0, button=0), canvas)
    e_x, e_y = handle_positions(tool.session.box)[HANDLE_E]
    tool.handle(_press(e_x, e_y), canvas)
    tool.handle(_move(e_x + 10, e_y), canvas)
    assert (tool.session.box.width, tool.session.box.height) == pytest.approx((74, 64))


def test_dragging_the_rotate_handle_turns_the_box(state, canvas):
    tool, _ = _tool(state)
    tool.handle(_move(0, 0, button=0), canvas)
    rx, ry = handle_positions(tool.session.box)[HANDLE_ROTATE]
    tool.handle(_press(rx, ry), canvas)
    tool.handle(_move(rx + 20, ry), canvas)
    assert tool.session.box.rotation_deg != pytest.approx(0.0)


def test_a_press_off_the_box_or_a_move_after_release_leaves_it(state, canvas):
    tool, _ = _tool(state)
    tool.handle(_press(500, 500), canvas)
    tool.handle(_move(510, 510), canvas)
    assert tool.session.box == tool.session.source
    tool.handle(_press(32, 32), canvas)
    tool.handle(_release(32, 32), canvas)
    tool.handle(_move(50, 50), canvas)
    assert not tool.session.changed


def test_commit_moves_the_pixels_and_the_selection(state):
    image = np.zeros((40, 40, 4), dtype=np.uint8)
    image[0:20, 0:20] = (255, 0, 0, 255)
    mask = np.zeros((40, 40), dtype=bool)
    mask[0:20, 0:20] = True
    tool, rec = _tool(state, mask)
    tool.handle(_press(10, 10), image)              # the middle: away from every handle
    tool.handle(_move(25, 25), image)
    assert tool.commit(image) is True
    assert image[25, 25].tolist() == [255, 0, 0, 255]
    assert image[2, 2, 3] == 0                      # the old spot is cleared
    assert rec.selections[-1][25, 25] and not rec.selections[-1][2, 2]
    assert rec.overlays[-1] is None and tool.session is None


def test_commit_without_a_change_or_a_box_does_nothing(state, canvas):
    tool, _ = _tool(state)
    assert tool.commit(canvas) is False
    tool.handle(_move(1, 1, button=0), canvas)
    assert tool.commit(canvas) is False


def test_discard_and_a_tool_switch_drop_the_box(state, canvas):
    before = canvas.copy()
    tool, rec = _tool(state)
    assert tool.discard() is False
    tool.handle(_press(32, 32), canvas)
    tool.handle(_move(40, 40), canvas)
    assert tool.discard() is True
    assert tool.session is None and rec.overlays[-1] is None
    tool.handle(_move(1, 1, button=0), canvas)
    tool.cancel()
    assert tool.session is None
    assert np.array_equal(canvas, before)


# ---------------------------------------------------------------------------
# Through the dispatcher: Enter is one undo step, Esc changes nothing
# ---------------------------------------------------------------------------


def _dispatcher(state, image):
    commits = []
    disp = ToolDispatcher(state, image_provider=lambda: image,
                          hooks=DispatcherHooks(commit_undo=lambda: commits.append(1)))
    return disp, commits


def test_enter_applies_the_box_as_one_undo_step(state):
    image = np.zeros((40, 40, 4), dtype=np.uint8)
    image[0:20, 0:20] = 255
    disp, commits = _dispatcher(state, image)
    state.set_tool("transform")
    disp(_move(1, 1, button=0))
    disp(_press(10, 10))
    disp(_move(25, 25))
    disp(_release(25, 25))
    assert commits == []
    assert disp.commit_transform() is True
    assert commits == [1]
    assert image[25, 25, 3] == 255


def test_esc_drops_the_box_and_other_tools_ignore_the_keys(state, canvas):
    disp, commits = _dispatcher(state, canvas)
    assert disp.commit_transform() is False         # brush is active
    assert disp.discard_transform() is False
    state.set_tool("transform")
    disp(_press(32, 32))
    disp(_move(40, 40))
    assert disp.discard_transform() is True
    assert disp.commit_transform() is False
    assert commits == []


def test_the_workspace_wires_the_overlay_to_the_canvas(qapp):
    ws = PaintWorkspace()
    try:
        tool = ws._dispatcher._handlers["transform"]  # noqa: SLF001
        tool._overlay_setter({"kind": "transform_box"})  # noqa: SLF001
        assert ws._canvas._tool_overlay == {"kind": "transform_box"}  # noqa: SLF001
    finally:
        ws.deleteLater()
