"""The dabs of one stroke do not add up past its opacity, nor blend with each other."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.bezier_path import BezierPath, PathNode
from Imervue.paint.blend_modes import BLEND_MODES, ERASE_MODE
from Imervue.paint.brush_engine import (
    BrushStroke,
    BrushStrokeOptions,
    apply_dab,
    round_brush_kernel,
)
from Imervue.paint.default_brush_presets import default_brush_presets, seed_default_brush_presets
from Imervue.paint.pointer_event import PointerEvent
from Imervue.paint.stroke_along_path import stroke_along_path
from Imervue.paint.stroke_wash import TILE, StrokeWash, erase_dab, lay_dab, needs_wash
from Imervue.paint.tapered_stroke import make_strokes
from Imervue.paint.tool_state import ToolState
from Imervue.paint.tool_state_settings_codec import _brush_from_dict, brush_to_dict
from Imervue.paint.tools.painting import BrushTool, EraserTool
from Imervue.paint.vector_layer import VectorStroke, rasterise_strokes

_RED = (200, 90, 60)


def _paper(color=(255, 255, 255, 255), size=(80, 320)) -> np.ndarray:
    return np.full((*size, 4), color, np.uint8)


def _options(**changes) -> BrushStrokeOptions:
    return BrushStrokeOptions(**{
        "color": (0, 0, 0), "size": 24, "opacity": 0.5, "hardness": 1.0, **changes})


def _line(canvas, options, *, stroke=None, pressure=1.0, y=40.0, back=False) -> np.ndarray:
    """One stroke from x=40 to x=280, and *back* over itself."""
    stroke = BrushStroke(options) if stroke is None else stroke
    stroke.set_pressure(pressure)
    stroke.begin(canvas, 40.0, y)
    xs = [*range(50, 281, 10), *(range(270, 39, -10) if back else ())]
    for x in xs:
        stroke.extend(canvas, float(x), y)
    stroke.end(canvas, float(xs[-1]), y)
    return canvas


def _middle(canvas) -> np.ndarray:
    return canvas[38:43, 60:260]


# --- opacity -----------------------------------------------------------------

@pytest.mark.parametrize("opacity", [0.2, 0.5, 0.85])
def test_a_stroke_covers_as_much_as_its_opacity(opacity):
    canvas = _line(_paper(), _options(opacity=opacity))
    assert np.abs(_middle(canvas)[..., 0].astype(int) - 255 * (1 - opacity)).max() <= 2


def test_it_gets_no_darker_where_it_crosses_itself():
    once, twice = _line(_paper(), _options()), _line(_paper(), _options(), back=True)
    np.testing.assert_array_equal(_middle(once), _middle(twice))


def test_a_second_stroke_does_add_up():
    canvas = _line(_line(_paper(), _options()), _options())
    assert _middle(canvas)[..., 0].astype(int) == pytest.approx(64, abs=2)


def test_a_stroke_can_be_used_again():
    stroke, canvas = BrushStroke(_options()), _paper()
    _line(canvas, None, stroke=stroke)
    _line(canvas, None, stroke=stroke)
    assert _middle(canvas)[..., 0].astype(int) == pytest.approx(64, abs=2)


def test_density_builds_up_to_the_opacity_and_not_past_it():
    canvas = _line(_paper(), _options(opacity=0.6, density=0.3), back=True)
    ink = 255 - _middle(canvas)[..., 0].astype(int)
    assert ink.min() >= 0.6 * 255 - 12 and ink.max() <= 0.6 * 255 + 1
    first = _paper()
    BrushStroke(_options(opacity=0.6, density=0.3)).begin(first, 160.0, 40.0)
    assert 255 - first[40, 160, 0] == pytest.approx(0.6 * 0.3 * 255, abs=2)


@pytest.mark.parametrize(("pressure", "ink"), [(1.0, 255), (0.7, 179), (0.3, 77)])
def test_a_lighter_pen_paints_a_lighter_line(pressure, ink):
    canvas = _line(_paper(), _options(opacity=1.0), pressure=pressure)
    assert 255 - canvas[40, 160, 0] == pytest.approx(ink, abs=2)


def test_a_lighter_dab_leaves_the_darker_paint_under_it():
    wash, canvas = StrokeWash(), _paper()
    kernel = np.ones((9, 9), np.float32)
    for opacity in (0.8, 0.3):
        wash.paint(canvas, 20.0, 20.0, kernel, (0, 0, 0), opacity=opacity)
    assert canvas[20, 20, 0] == pytest.approx(51, abs=2)


# --- blend modes ---------------------------------------------------------------

def test_multiply_does_not_multiply_the_stroke_with_itself():
    canvas = _line(_paper(), _options(opacity=1.0, color=_RED, blend_mode="multiply"))
    assert np.abs(_middle(canvas)[..., :3].astype(int) - _RED).max() <= 1
    _line(canvas, _options(opacity=1.0, color=_RED, blend_mode="multiply"))
    expected = [value * value / 255 for value in _RED]
    assert np.abs(_middle(canvas)[..., :3] - expected).max() <= 2


@pytest.mark.parametrize("mode", BLEND_MODES)
def test_an_empty_layer_takes_the_colour_as_picked(mode):
    canvas = _line(_paper((0, 0, 0, 0)), _options(opacity=1.0, color=_RED, blend_mode=mode))
    assert np.abs(_middle(canvas).astype(int) - (*_RED, 255)).max() <= 1


@pytest.mark.parametrize("mode", BLEND_MODES)
def test_every_mode_keeps_to_the_opacity(mode):
    once = _paper((120, 160, 220, 255))
    apply_dab(once, 160.0, 40.0, np.ones((24, 24), np.float32), _RED, opacity=0.5, blend_mode=mode)
    canvas = _line(_paper((120, 160, 220, 255)), _options(color=_RED, blend_mode=mode))
    assert np.abs(canvas[40, 160].astype(int) - once[40, 160]).max() <= 2


# --- colours that vary -----------------------------------------------------------

def test_a_stroke_of_changing_colours_keeps_to_its_opacity():
    canvas = _line(_paper((0, 0, 0, 0)), _options(color=_RED, color_jitter=0.6, seed=4))
    middle = _middle(canvas)
    assert middle[..., 3].astype(int) == pytest.approx(128, abs=2)
    assert len(np.unique(middle[..., :3].reshape(-1, 3), axis=0)) > 20


def test_one_colour_comes_out_the_same_either_way():
    plain, varied = _paper(), _paper()
    kernel = round_brush_kernel(15, 0.3)
    for wash, canvas in ((StrokeWash(), plain), (StrokeWash(varied=True), varied)):
        for x in range(20, 60, 4):
            wash.paint(canvas, float(x), 30.0, kernel, _RED, opacity=0.6, flow=0.5)
    assert np.abs(plain.astype(int) - varied).max() <= 1


# --- several strokes of one gesture -------------------------------------------

@pytest.mark.parametrize("taper", [0, 30])
def test_mirrored_strokes_do_not_add_up_where_they_meet(taper):
    options = _options(taper_start_px=taper, taper_end_px=taper)
    strokes, canvas = make_strokes(options, 2), _paper()
    for step, xs in enumerate(zip(range(60, 261, 10), range(260, 59, -10), strict=True)):
        for stroke, x in zip(strokes, xs, strict=True):
            (stroke.extend if step else stroke.begin)(canvas, float(x), 40.0)
    for stroke, x in zip(strokes, (260.0, 60.0), strict=True):
        stroke.end(canvas, x, 40.0)
    assert canvas[40, 100:220, 0].astype(int) == pytest.approx(128, abs=2)


def test_a_tapered_stroke_is_even_after_its_end_is_painted_again():
    canvas = _paper()
    (stroke,) = make_strokes(_options(taper_start_px=60, taper_end_px=80))
    _line(canvas, None, stroke=stroke)
    assert canvas[40, 60:240, 0].astype(int) == pytest.approx(128, abs=2)
    ink = (canvas[..., 0] < 250).sum(axis=0)
    assert ink[45] < ink[150] > ink[275]


def test_the_end_of_a_tapered_stroke_that_starts_firm_and_goes_light():
    canvas = _paper()
    (stroke,) = make_strokes(_options(opacity=1.0, taper_end_px=60))
    stroke.set_pressure(1.0)
    stroke.begin(canvas, 40.0, 40.0)
    for x in range(50, 281, 10):
        stroke.set_pressure(1.0 - (x - 50) / 460)
        stroke.extend(canvas, float(x), 40.0)
    stroke.end(canvas, 280.0, 40.0)
    ink = 255 - canvas[40, 60:225, 0].astype(int)
    assert (np.diff(ink) <= 1).all() and ink[0] > 240 and ink[-1] < 180


# --- taking away --------------------------------------------------------------------

def _drag(tool, canvas, pressure=1.0) -> np.ndarray:
    for index, x in enumerate(range(40, 281, 8)):
        phase = "move" if index else "press"
        tool.handle(PointerEvent(phase, float(x), 40.0, 1, 0, pressure), canvas)
    tool.handle(PointerEvent("release", 280.0, 40.0, 1, 0, 0.0), canvas)
    return canvas


@pytest.fixture
def state():
    made = ToolState()
    made.set_foreground(_RED)
    made.set_brush(size=24, opacity=0.5, hardness=1.0)
    return made


@pytest.mark.parametrize(("opacity", "pressure", "left"), [(0.5, 1.0, 128), (1.0, 0.4, 153), (1.0, 1.0, 0)])
def test_the_eraser_takes_away_as_much_as_its_opacity(state, opacity, pressure, left):
    state.set_brush(opacity=opacity)
    canvas = _drag(EraserTool(state), _paper(), pressure)
    assert canvas[40, 60:260, 3].astype(int) == pytest.approx(left, abs=2)


def test_the_eraser_starts_afresh_with_every_stroke(state):
    tool, canvas = EraserTool(state), _paper()
    _drag(tool, canvas)
    _drag(tool, canvas)
    assert canvas[40, 60:260, 3].astype(int) == pytest.approx(64, abs=2)


@pytest.mark.parametrize("preset", default_brush_presets(), ids=lambda preset: preset.name)
def test_every_shipped_brush_paints_or_erases(state, preset):
    seed_default_brush_presets(state)
    assert state.apply_sub_tool("brush", preset.name)
    before = _paper((120, 160, 220, 255))
    canvas = _drag(BrushTool(state), before.copy())
    if preset.settings.blend_mode == ERASE_MODE:
        assert canvas[36:45, 80:240, 3].mean() < 170
    else:
        assert (canvas[..., 3] == 255).all() and (canvas != before).any()


def test_an_erasing_brush_can_be_changed_and_is_saved(state):
    state.set_brush(blend_mode=ERASE_MODE)
    assert state.set_brush(size=30)
    assert _brush_from_dict(brush_to_dict(state.brush)) == state.brush
    with pytest.raises(ValueError, match="unknown blend mode"):
        state.set_brush(blend_mode="nonsense")


def test_shipped_erasers_that_came_back_as_paint_are_mended(state):
    seed_default_brush_presets(state)
    bucket = state.sub_tools["brush"]
    old = [_brush_from_dict({**brush_to_dict(entry.brush), "blend_mode": "unheard of"})
           for entry in bucket]
    bucket[:] = [ts.SubTool(name=entry.name, brush=brush, fill=entry.fill)
                 for entry, brush in zip(bucket, old, strict=True)]
    state.add_sub_tool("brush", "Mine")
    assert seed_default_brush_presets(state) == 0
    erasing = [entry.name for entry in state.list_sub_tools("brush")
               if entry.brush.blend_mode == ERASE_MODE]
    assert erasing == ["Eraser soft", "Eraser hard"]


# --- lines that are not drawn by hand --------------------------------------------------

def test_a_line_of_the_pen_tool_keeps_to_the_opacity():
    canvas = _paper()
    path = BezierPath(nodes=[PathNode(anchor=(40.0, 40.0)), PathNode(anchor=(280.0, 40.0))])
    stroke_along_path(canvas, path, _options())
    assert canvas[40, 60:260, 0].astype(int) == pytest.approx(128, abs=2)


def test_a_vector_line_keeps_to_its_opacity_and_density():
    canvas = _paper()
    rasterise_strokes(canvas, [VectorStroke(
        points=((40.0, 40.0), (280.0, 40.0)), width=24, color=(0, 0, 0, 255), opacity=0.5)])
    assert canvas[40, 60:260, 0].astype(int) == pytest.approx(128, abs=2)
    thin = VectorStroke(points=((40.0, 40.0),), opacity=0.8, density=0.25)
    assert VectorStroke.from_dict(thin.to_dict()) == thin
    assert "density" not in VectorStroke(points=((0.0, 0.0),)).to_dict()
    with pytest.raises(ValueError, match="density"):
        VectorStroke(points=((0.0, 0.0),), density=1.5)


# --- the wash itself ---------------------------------------------------------------------

def test_which_strokes_need_one():
    assert not needs_wash(1.0) and not needs_wash(1.0, ERASE_MODE)
    assert needs_wash(0.99) and needs_wash(1.0, "multiply")


def test_with_and_without_a_wash_full_strokes_are_alike():
    direct, washed, kernel = _paper(), _paper(), round_brush_kernel(21, 0.2)
    wash = StrokeWash()
    for x in range(20, 120, 5):
        for used, canvas in ((None, direct), (wash, washed)):
            lay_dab(used, canvas, float(x), 40.0, kernel, _RED, opacity=1.0, flow=0.4)
    assert np.abs(direct.astype(int) - washed).max() <= 4
    for used, canvas in ((None, direct), (StrokeWash(), washed)):
        erase_dab(used, canvas, 60.0, 40.0, kernel, opacity=0.5)
    assert np.abs(direct.astype(int) - washed).max() <= 4


def test_a_dab_over_the_edge_of_the_tiles_and_the_canvas():
    canvas, wash = _paper(size=(TILE + 20, 2 * TILE + 5)), StrokeWash()
    kernel = np.ones((31, 31), np.float32)
    for x, y in ((TILE, TILE), (2 * TILE + 4, 0), (0, TILE + 19), (TILE, TILE)):
        damage = wash.paint(canvas, float(x), float(y), kernel, (0, 0, 0), opacity=0.5)
        assert canvas[min(y, canvas.shape[0] - 1), min(x, canvas.shape[1] - 1), 0] in (127, 128)
        assert damage.x >= 0 and damage.x + damage.w <= canvas.shape[1]
    assert set(np.unique(canvas[..., 0])) <= {127, 128, 255}


def test_a_dab_that_misses_changes_nothing():
    canvas, wash, kernel = _paper(), StrokeWash(), np.ones((5, 5), np.float32)
    assert wash.paint(canvas, -50.0, 10.0, kernel, _RED, opacity=0.5).is_empty
    assert wash.paint(canvas, 10.0, 10.0, kernel, _RED, opacity=0.0).is_empty
    assert wash.erase(canvas, 10.0, 10.0, kernel, opacity=0.5, flow=0.0).is_empty
    assert (canvas == 255).all()


def test_the_selection_clips_every_dab():
    selection = np.zeros((80, 320), dtype=bool)
    selection[:, 150:] = True
    canvas = _line(_paper(), _options(selection=selection))
    assert (canvas[:, :150] == 255).all()
    assert canvas[40, 160:260, 0].astype(int) == pytest.approx(128, abs=2)
    with pytest.raises(ValueError, match="selection mask"):
        _line(_paper(), _options(selection=selection[:10]))


def test_what_was_laid_can_be_put_back():
    canvas, wash, kernel = _paper(), StrokeWash(varied=True), np.ones((9, 9), np.float32)
    box = (slice(10, 40), slice(10, 40))
    nothing, before = wash.copy(box), canvas[box].copy()
    wash.paint(canvas, 20.0, 20.0, kernel, _RED, opacity=0.5)
    canvas[box] = before
    wash.put_back(box, nothing)
    wash.paint(canvas, 20.0, 20.0, kernel, (0, 0, 0), opacity=0.5)
    assert canvas[20, 20, :3].astype(int) == pytest.approx(128, abs=2)


def test_a_canvas_of_another_size_starts_it_again():
    wash, kernel = StrokeWash(), np.ones((9, 9), np.float32)
    wash.paint(_paper(), 20.0, 20.0, kernel, _RED, opacity=0.5)
    canvas = _paper(size=(40, 50))
    wash.paint(canvas, 20.0, 20.0, kernel, (0, 0, 0), opacity=0.5)
    assert canvas[20, 20, 0] == pytest.approx(128, abs=2)
