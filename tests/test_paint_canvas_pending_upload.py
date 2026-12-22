"""A whole stroke reaches the screen even when no paint happens between its events."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.damage import EMPTY
from Imervue.paint.paint_workspace import PaintWorkspace
from Imervue.user_settings.user_setting_dict import user_setting_dict

from _qt_skip import pytestmark  # noqa: E402,F401


@pytest.fixture
def workspace(qapp):
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    made = PaintWorkspace()
    made.state().set_tool("brush")
    made.state().set_foreground((180, 0, 0))
    yield made
    made.deleteLater()
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


@pytest.mark.parametrize("taper", [0, 60])
def test_the_waiting_box_covers_the_whole_stroke(workspace, taper):
    workspace.state().set_brush(size=10, taper_start=taper, taper_end=taper)
    canvas = workspace.canvas()
    before = canvas.document().composite().copy()
    canvas._needs_upload, canvas._pending_damage = False, EMPTY      # as after a paint
    for index in range(12):
        phase = "press" if index == 0 else "release" if index == 11 else "move"
        x, y = 50.0 + index * 40, 100.0 + index * 20
        canvas._dispatch_pointer(
            phase, canvas._pan_x + x * canvas._zoom, canvas._pan_y + y * canvas._zoom,
            button=1, modifiers=0, pressure=1.0)
    box = canvas._pending_damage
    ys, xs = np.nonzero((canvas.document().composite() != before).any(axis=2))
    assert canvas._needs_upload and not box.is_empty
    assert box.x <= xs.min() and xs.max() < box.x2
    assert box.y <= ys.min() and ys.max() < box.y2
    assert xs.max() - xs.min() > 400
