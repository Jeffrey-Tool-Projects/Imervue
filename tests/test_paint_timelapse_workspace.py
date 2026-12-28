"""The time-lapse inside the real Paint workspace: strokes, tabs and closing."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageSequence

from Imervue.paint import timelapse_controller as tc
from Imervue.paint import tool_state as ts
from Imervue.paint.canvas import PointerEvent
from Imervue.paint.paint_workspace import PaintWorkspace
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import TimelapseSettings
from Imervue.user_settings.user_setting_dict import user_setting_dict

from _qt_skip import pytestmark  # noqa: E402,F401


@pytest.fixture
def workspace(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(tc, "TimelapseStore", lambda: TimelapseStore(str(tmp_path)))
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    ws = PaintWorkspace()
    ws.state().set_tool("brush")
    ws.state().set_foreground((180, 0, 0))
    monkeypatch.setattr(ws.timelapse(), "_ask_settings", lambda: None)
    yield ws
    ws.timelapse().drop()
    ws.deleteLater()
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


def _stroke(workspace, y: float) -> None:
    canvas = workspace.canvas()
    for index in range(12):
        phase = "press" if index == 0 else "release" if index == 11 else "move"
        event = PointerEvent(phase, 50.0 + index * 30, y, 1, 0, 1.0)
        assert workspace._dispatcher(event)
        damage = workspace._dispatcher.last_damage
        canvas.document().mark_composite_dirty((damage.x, damage.y, damage.w, damage.h))


def _finished(store) -> np.ndarray:
    return next(iter(store.replay([len(store.changes)])))


def test_strokes_are_recorded_on_their_way_with_the_brush(workspace):
    timelapse = workspace.timelapse()
    assert timelapse.start()
    _stroke(workspace, 100)
    _stroke(workspace, 160)
    expected = workspace.canvas().document().composite()[..., :3].copy()
    timelapse.stop()
    store = timelapse.store
    assert len(store.changes) > 8
    np.testing.assert_array_equal(_finished(store), expected)
    assert store.changes[-1].brush.y == 160
    assert sum(change.length for change in store.changes) == pytest.approx(2 * 330, rel=0.1)


def test_undo_is_part_of_the_recording(workspace):
    timelapse = workspace.timelapse()
    blank = workspace.canvas().document().composite()[..., :3].copy()
    timelapse.start()
    _stroke(workspace, 100)
    timelapse._recorder.capture()
    workspace.undo()
    timelapse.stop()
    np.testing.assert_array_equal(_finished(timelapse.store), blank)


def test_a_paused_stroke_undone_before_resume_is_absent_from_the_gif(workspace, tmp_path):
    workspace.load_image(np.full((240, 440, 4), 255, dtype=np.uint8))
    lapse = workspace.timelapse()
    lapse.start()
    _stroke(workspace, 40)
    lapse._pause.trigger()
    _stroke(workspace, 90)
    workspace.undo()
    _stroke(workspace, 140)
    lapse._pause.trigger()
    _stroke(workspace, 190)
    lapse.stop(ask=False)
    path = tmp_path / "painting.gif"
    settings = TimelapseSettings(fmt="gif", fps=10, length_s=2, hold_s=0)
    worker = tc.TimelapseExportWorker(lapse.store, str(path), settings)
    worker.run()
    assert worker.job_state.snapshot().status == "succeeded"
    with Image.open(path) as gif:
        frames = [np.asarray(frame.convert("RGB")) for frame in ImageSequence.Iterator(gif)]
    assert len(frames) == 20 and frames[0].min() == 255
    assert all(frame[90, :, 1].min() == 255 for frame in frames)
    for y in (40, 140, 190):
        assert frames[-1][y, :, 1].min() < 100


def test_closing_the_recorded_tab_keeps_the_recording(workspace):
    workspace.new_tab()
    timelapse = workspace.timelapse()
    timelapse.start()
    _stroke(workspace, 100)
    assert workspace.close_tab(1, force=True)
    assert not timelapse.recording and timelapse.store is not None


def test_a_canvas_of_another_size_is_followed(workspace):
    timelapse = workspace.timelapse()
    timelapse.start()
    _stroke(workspace, 100)
    workspace.load_image(np.full((90, 70, 4), 255, dtype=np.uint8))
    timelapse.stop()
    assert timelapse.store.canvas_size == (70, 90)


def test_closing_asks_and_then_deletes_the_recording(workspace, monkeypatch):
    timelapse = workspace.timelapse()
    timelapse.start()
    _stroke(workspace, 100)
    workspace._tab_dirty.clear()
    folder = timelapse._recorder.store.folder
    monkeypatch.setattr(timelapse, "_may_lose", lambda _text: False)
    assert workspace.confirm_close() is False and timelapse.recording
    monkeypatch.setattr(timelapse, "_may_lose", lambda _text: True)
    assert workspace.confirm_close() is True
    assert not timelapse.recording and not folder.exists()
