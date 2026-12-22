"""Strokes that start and end in a point, and the density that thins each dab."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.bezier_path import PathNode, BezierPath
from Imervue.paint.brush_engine import BrushStroke, BrushStrokeOptions
from Imervue.paint.brush_presets import BrushPreset
from Imervue.paint.canvas import PointerEvent
from Imervue.paint.stroke_along_path import stroke_along_path
from Imervue.paint.tapered_stroke import TaperedStroke, TaperLengths, make_strokes
from Imervue.paint.tool_dispatcher import BrushTool, EraserTool
from Imervue.paint.tool_state_settings_codec import _brush_from_dict, brush_to_dict

_SIZE = 12


def _options(**changes) -> BrushStrokeOptions:
    return BrushStrokeOptions(**{
        "color": (0, 0, 0), "size": _SIZE, "opacity": 1.0, "hardness": 1.0, **changes})


def _canvas(width: int = 240, height: int = 60) -> np.ndarray:
    return np.full((height, width, 4), 255, dtype=np.uint8)


def _noise(width: int = 240, height: int = 60) -> np.ndarray:
    made = np.random.default_rng(5).integers(60, 255, (height, width, 4), dtype=np.uint8)
    made[..., 3] = 255
    return made


def _draw(canvas: np.ndarray, points, *, finish: bool = True, **changes):
    stroke = make_strokes(_options(**changes))[0]
    stroke.begin(canvas, *points[0])
    for point in points[1:]:
        stroke.extend(canvas, *point)
    if finish:
        stroke.end(canvas, *points[-1])
    return stroke


def _line(start: float = 20, stop: float = 220, step: float = 10, y: float = 30):
    return [(float(x), y) for x in np.arange(start, stop + step / 2, step)]


def _thickness(canvas: np.ndarray) -> np.ndarray:
    """Ink per column, in pixels."""
    return (255 - canvas[..., 0].astype(float)).sum(axis=0) / 255


# --- the lengths -------------------------------------------------------------------

def test_the_width_grows_at_the_start_and_shrinks_at_the_end():
    lengths = TaperLengths(10, 20)
    assert lengths.width_at(5) == pytest.approx(0.55)
    assert lengths.width_at(50) == 1.0                          # the end is not known yet
    assert lengths.width_at(90, 100) == pytest.approx(0.525)
    assert lengths.width_at(200, 100) == 0.0


@pytest.mark.parametrize(("total", "expected"), [
    (30, TaperLengths(10, 20)),                                 # just room enough
    (15, TaperLengths(5, 10)),
    (6, TaperLengths(2, 4)),
    (5.9, TaperLengths()),                                      # shorter than half the brush
    (0, TaperLengths()),
])
def test_short_strokes_shorten_both_ends(total, expected):
    assert TaperLengths(10, 20).fitted(total, _SIZE) == expected


# --- the line ----------------------------------------------------------------------

def test_both_ends_run_out_to_a_point():
    canvas = _canvas()
    _draw(canvas, _line(), taper_start_px=60, taper_end_px=80)
    width = _thickness(canvas)
    assert width[22] < 1.5 and width[218] < 1.5
    assert width[50] == pytest.approx(_SIZE / 2, abs=1)         # half way in
    assert width[180] == pytest.approx(_SIZE / 2, abs=1)        # half way out
    assert width[90:130] == pytest.approx(_SIZE, abs=0.3)
    assert (np.diff(width[22:80]) > -0.35).all() and (np.diff(width[145:218]) < 0.35).all()


@pytest.mark.parametrize(("changes", "first", "last"), [
    ({"taper_start_px": 60}, 1.5, _SIZE), ({"taper_end_px": 60}, _SIZE, 1.5)])
def test_one_end_only(changes, first, last):
    canvas = _canvas()
    _draw(canvas, _line(), **changes)
    width = _thickness(canvas)
    assert width[24] <= first + 0.5 and width[214] <= last + 0.5
    assert max(width[24], width[214]) == pytest.approx(_SIZE, abs=0.5)


def test_the_line_is_full_width_under_the_pen():
    canvas = _canvas()
    _draw(canvas, _line(), finish=False, taper_end_px=80)
    assert _thickness(canvas)[215] == pytest.approx(_SIZE, abs=0.3)


def test_the_cut_of_the_pointer_events_does_not_matter():
    coarse, fine = _canvas(), _canvas()
    changes = {"taper_start_px": 60, "taper_end_px": 80, "opacity": 0.4}
    _draw(coarse, _line(step=200), **changes)
    _draw(fine, _line(step=2), **changes)
    assert np.abs(coarse.astype(int) - fine).max() <= 2


def test_a_click_is_the_dot_it_always_was():
    tapered, plain = _canvas(), _canvas()
    _draw(tapered, [(100.0, 30.0)], taper_start_px=50, taper_end_px=50)
    stroke = BrushStroke(_options())
    stroke.begin(plain, 100.0, 30.0)
    np.testing.assert_array_equal(tapered, plain)


def test_a_short_stroke_is_still_as_wide_as_the_brush():
    canvas = _canvas()
    _draw(canvas, _line(100, 140), taper_start_px=100, taper_end_px=300)
    width = _thickness(canvas)
    assert width.max() == pytest.approx(_SIZE, abs=1)
    assert width[100] < _SIZE / 2 and width[139] < _SIZE / 4


def test_what_the_narrow_end_leaves_free_is_put_back():
    paper, white = _noise(), _canvas()
    canvas = paper.copy()
    changes = {"taper_start_px": 60, "taper_end_px": 120}
    _draw(canvas, _line(), **changes)
    _draw(white, _line(), **changes)
    free = (white == 255).all(axis=2)
    np.testing.assert_array_equal(canvas[free], paper[free])
    assert (canvas[30, 100] == (0, 0, 0, 255)).all()


def test_the_pressure_shapes_the_narrow_end_too():
    canvas = _canvas()
    stroke = make_strokes(_options(taper_end_px=60))[0]
    stroke.set_pressure(0.0)
    stroke.begin(canvas, 20.0, 30.0)
    stroke.extend(canvas, 220.0, 30.0)
    stroke.end(canvas, 220.0, 30.0)
    width = _thickness(canvas)
    assert width[100] < _SIZE * 0.5 and width[190] < width[100]


def test_whole_pixels_stay_whole():
    canvas = _canvas()
    _draw(canvas, _line(), pixel_art=True, taper_start_px=60, taper_end_px=60)
    assert set(np.unique(canvas[..., :3])) == {0, 255}


def test_the_selection_is_respected():
    canvas = _canvas()
    selection = np.zeros((60, 240), dtype=bool)
    selection[:, :120] = True
    _draw(canvas, _line(), selection=selection, taper_end_px=60)
    assert (canvas[:, 120:] == 255).all() and (canvas[:, :120] == 0).any()


def test_a_line_off_the_canvas_is_no_problem():
    canvas = _canvas()
    _draw(canvas, [(-50.0, -50.0), (-20.0, -40.0)], taper_start_px=20, taper_end_px=20)
    assert (canvas == 255).all()


# --- damage, memory, misuse ----------------------------------------------------------

def test_the_reported_boxes_cover_every_change():
    canvas = _noise()
    before = canvas.copy()
    stroke = make_strokes(_options(taper_start_px=40, taper_end_px=60))[0]
    stroke.begin(canvas, 20.0, 20.0)
    for x, y in ((60.0, 25.0), (120.0, 40.0), (200.0, 30.0)):
        stroke.extend(canvas, x, y)
    stroke.take_damage()
    painted = canvas.copy()
    stroke.end(canvas, 200.0, 30.0)
    for box, old in ((stroke.take_damage(), painted), (stroke.stroke_damage, before)):
        ys, xs = np.nonzero((canvas != old).any(axis=2))
        assert box.x <= xs.min() and xs.max() < box.x + box.w
        assert box.y <= ys.min() and ys.max() < box.y + box.h


def test_only_the_reach_of_the_tapers_is_kept():
    canvas = _canvas(3000)
    stroke = _draw(canvas, _line(20, 2900), finish=False, taper_start_px=30, taper_end_px=50)
    covered = stroke._gesture.covered
    assert covered[-1].distance - covered[0].distance <= 82
    started = _draw(canvas, _line(20, 2900), finish=False, taper_start_px=30)
    assert not started._gesture.covered                         # nothing left to change
    stroke.end(canvas, 2900.0, 30.0)
    assert not covered


def test_an_abandoned_stroke_lets_go():
    canvas = _canvas()
    stroke = _draw(canvas, _line(), finish=False, taper_end_px=50)
    stroke.dispose()
    assert not stroke.is_active and not stroke._gesture.covered


def test_calls_out_of_order_are_refused():
    canvas, stroke = _canvas(), TaperedStroke(_options(taper_end_px=5))
    with pytest.raises(RuntimeError):
        stroke.extend(canvas, 1, 1)
    with pytest.raises(RuntimeError):
        stroke.end(canvas, 1, 1)
    stroke.begin(canvas, 1, 1)
    with pytest.raises(RuntimeError):
        stroke.begin(canvas, 1, 1)


def test_strokes_without_a_taper_are_the_plain_ones():
    assert type(make_strokes(_options())[0]) is BrushStroke
    assert [type(s) for s in make_strokes(_options(), 2)] == [BrushStroke] * 2
    mirrored = make_strokes(_options(taper_start_px=1), 2)
    assert mirrored[0]._gesture is mirrored[1]._gesture


# --- in the tools --------------------------------------------------------------------

@pytest.fixture
def state():
    made = ts.ToolState()
    made.set_brush(size=_SIZE, opacity=1.0, hardness=1.0)
    return made


def _use(tool, canvas, points) -> None:
    for index, (x, y) in enumerate(points):
        phase = "press" if index == 0 else "move"
        assert tool.handle(PointerEvent(phase, x, y, 1, 0, 1.0), canvas)
    tool.handle(PointerEvent("release", *points[-1], 1, 0, 0.0), canvas)


def test_mirrored_strokes_that_cross_are_put_back_together(state):
    state.set_brush(taper_start=40, taper_end=70)
    state.set_symmetry_mode("horizontal")
    paper, white = _noise(200, 120), _canvas(200, 120)
    canvas = paper.copy()
    points = [(20.0 + 16 * i, 20.0 + 8 * i) for i in range(11)]   # across the axis
    for target in (canvas, white):
        _use(BrushTool(state), target, points)
    free = (white == 255).all(axis=2)
    np.testing.assert_array_equal(canvas[free], paper[free])
    ink = 255 - white[..., 0].astype(int)
    assert ink.sum() > 0
    assert np.abs(ink - ink[:, ::-1]).max() <= 60              # the same on both sides


def test_the_brush_tool_tapers_and_reports_the_change(state):
    state.set_brush(taper_end=80)
    tool, canvas = BrushTool(state), _canvas()
    for index, (x, y) in enumerate(_line()):
        tool.handle(PointerEvent("press" if index == 0 else "move", x, y, 1, 0, 1.0), canvas)
    painted = canvas.copy()
    tool.handle(PointerEvent("release", 220.0, 30.0, 1, 0, 0.0), canvas)
    assert _thickness(canvas)[216] < 2
    xs = np.nonzero((canvas != painted).any(axis=(0, 2)))[0]
    damage = tool.last_damage
    assert damage.x <= xs.min() and xs.max() < damage.x + damage.w


def test_the_density_thins_brush_eraser_and_pen_line(state):
    state.set_brush(density=0.5)
    canvas = _canvas()
    BrushTool(state).handle(PointerEvent("press", 50.0, 30.0, 1, 0, 1.0), canvas)
    assert canvas[30, 50, 0] == pytest.approx(128, abs=2)
    EraserTool(state).handle(PointerEvent("press", 150.0, 30.0, 1, 0, 1.0), canvas)
    assert canvas[30, 150, 3] == pytest.approx(128, abs=2)
    from Imervue.paint.pen_commit import _options_from_state
    state.set_brush(opacity=0.8, taper_start=7, taper_end=9)
    options = _options_from_state(state)
    assert (options.opacity, options.density) == (pytest.approx(0.8), pytest.approx(0.5))
    assert (options.taper_start_px, options.taper_end_px) == (7, 9)


def test_a_path_drawn_with_the_pen_tool_tapers():
    canvas = _canvas()
    path = BezierPath(nodes=[PathNode(anchor=(20.0, 30.0)), PathNode(anchor=(220.0, 30.0))])
    damage = stroke_along_path(canvas, path, _options(taper_start_px=60, taper_end_px=60))
    width = _thickness(canvas)
    assert width[22] < 2 and width[120] == pytest.approx(_SIZE, abs=0.3) and width[217] < 2
    assert damage.x <= 21 and damage.x + damage.w >= 218


# --- settings ------------------------------------------------------------------------

def test_the_lengths_are_kept_in_range_and_saved(state):
    state.set_brush(taper_start=9999, taper_end=-3)
    assert (state.brush.taper_start, state.brush.taper_end) == (ts.BRUSH_TAPER_MAX, 0)
    state.set_brush(taper_end=25)
    assert _brush_from_dict(brush_to_dict(state.brush)) == state.brush
    old = brush_to_dict(state.brush)
    del old["taper_start"], old["taper_end"]
    assert _brush_from_dict(old).taper_start == 0


def test_presets_carry_the_taper(state):
    state.set_brush(taper_start=11, taper_end=22)
    preset = BrushPreset.from_settings("inks", state.brush)
    again = BrushPreset.from_dict(preset.to_dict())
    assert again == preset and again.to_settings().taper_end == 22
    with pytest.raises(ValueError, match="taper_end"):
        BrushPreset(name="x", taper_end=ts.BRUSH_TAPER_MAX + 1)


def test_the_brush_dock_shows_and_changes_the_taper(qapp, state):
    from Imervue.paint.docks.brushes import BrushDock
    dock = BrushDock(state)
    try:
        assert dock._taper_start.text() == "Off"
        dock._taper_start.setValue(30)
        dock._taper_end.setValue(45)
        assert (state.brush.taper_start, state.brush.taper_end) == (30, 45)
        state.set_brush(taper_end=5)
        assert dock._taper_end.value() == 5 and dock._taper_end.text() == "5 px"
    finally:
        dock.deleteLater()


@pytest.mark.parametrize("height", [420, 900])
def test_recent_colours_stay_under_their_heading(qapp, state, height):
    from PySide6.QtWidgets import QLabel

    from Imervue.paint.docks.color import ColorDock
    dock = ColorDock(state)
    try:
        state.set_foreground((200, 0, 0), commit=True)
        body = dock.widget()
        body.resize(300, height)
        body.layout().activate()
        dock._history_grid.layout().activate()
        heading = next(label for label in body.findChildren(QLabel) if label.text() == "Recent")
        swatch = dock._history_grid.layout().itemAt(0).widget()
        gap = dock._history_grid.y() + swatch.y() - (heading.y() + heading.height())
        assert 0 <= gap <= 12 and heading.height() <= 40
        assert dock._history_grid.x() + swatch.x() <= 20
    finally:
        dock.deleteLater()
