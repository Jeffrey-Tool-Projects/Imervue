"""Thin strokes: as wide as the brush says, and placed between pixels."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import gpu_brush
from Imervue.paint.bezier_path import BezierPath, PathNode
from Imervue.paint.brush_dab import dab_origin
from Imervue.paint.brush_engine import BrushStroke, BrushStrokeOptions, round_brush_kernel
from Imervue.paint.brush_kernels import subpixel_kernel
from Imervue.paint.pointer_event import PointerEvent
from Imervue.paint.stamp_tool import StampState, stamp_dab
from Imervue.paint.stroke_along_path import stroke_along_path
from Imervue.paint.tool_state import ToolState
from Imervue.paint.tools.painting import BrushTool, EraserTool
from Imervue.paint.vector_layer import VectorStroke, _rasterise_one


def _options(size: int, **overrides) -> BrushStrokeOptions:
    return BrushStrokeOptions(**{
        "color": (0, 0, 0), "size": size, "opacity": 1.0, "hardness": 1.0, **overrides})


#: Overlapping dabs fill an edge pixel in more than its share, by up to this much.
_BUILD_UP = 0.13


def _line(size: int, x: float, **overrides) -> np.ndarray:
    """Alpha across a vertical line at *x*, averaged over its middle."""
    canvas = np.zeros((160, 60, 4), np.uint8)
    stroke = BrushStroke(_options(size, **overrides))
    stroke.begin(canvas, x, 20.0)
    stroke.end(canvas, x, 140.0)
    return canvas[40:120, :, 3].mean(axis=0)


def _ink(row: np.ndarray) -> float:
    return float(row.sum()) / 255.0


def _centre(row: np.ndarray) -> float:
    return float((row * (np.arange(len(row)) + 0.5)).sum() / row.sum())


# --- the width -------------------------------------------------------------

@pytest.mark.parametrize("size", range(1, 21))
def test_a_hard_line_is_as_wide_as_the_brush(size):
    middle = 30.5 if size % 2 else 30.0
    assert _ink(_line(size, middle)) == pytest.approx(size, abs=0.1)


@pytest.mark.parametrize("hardness", [1.0, 0.8, 0.4, 0.0])
def test_a_larger_brush_paints_a_wider_line(hardness):
    widths = [
        _ink(_line(size, 30.5 if size % 2 else 30.0, hardness=hardness)) for size in range(3, 30)]
    assert all(np.diff(widths) > 0)


@pytest.mark.parametrize("hardness", [1.0, 0.5, 0.0])
def test_a_kernel_is_symmetric_and_fades_outwards(hardness):
    for size in (3, 4, 9, 10):
        kernel = round_brush_kernel(size, hardness)
        assert kernel.shape == (size, size)
        np.testing.assert_allclose(kernel, kernel[::-1])
        np.testing.assert_allclose(kernel, kernel.T)
        half = kernel[size // 2, size // 2:]
        assert all(np.diff(half) <= 1e-6)


def test_a_hard_edge_is_anti_aliased():
    kernel = round_brush_kernel(20, 1.0)
    assert kernel[10, 10] == 1.0
    assert ((kernel > 0.05) & (kernel < 0.95)).any()


# --- the place -------------------------------------------------------------

@pytest.mark.parametrize("size", [3, 4, 7, 12])
def test_a_line_lies_where_it_was_drawn(size):
    for x in (30.0, 30.25, 30.5, 30.75, 31.1):
        row = _line(size, x)
        assert _centre(row) == pytest.approx(x, abs=_BUILD_UP)
        assert size - 0.2 <= _ink(row) <= size + 0.9


def test_quarter_pixel_steps_give_different_lines():
    rows = [tuple(_line(3, x, hardness=0.8)) for x in (30.0, 30.25, 30.5, 30.75)]
    assert len(set(rows)) == 4


@pytest.mark.parametrize("size", [1, 2])
def test_the_smallest_brushes_stay_crisp(size):
    for x in (30.0, 30.3, 30.7):
        assert set(np.unique(_line(size, x))) == {0, 255}


def test_pixel_art_stays_on_whole_pixels():
    for x in (30.0, 30.3, 30.7):
        row = _line(5, x, pixel_art=True)
        assert set(np.unique(row)) == {0, 255}
        assert (row > 0).sum() == 5


def test_a_grain_is_not_smoothed_by_the_move():
    canvas = np.zeros((60, 60, 4), np.uint8)
    BrushStroke(_options(31, kind="pencil", seed=3)).begin(canvas, 30.0, 30.0)
    grain = canvas[25:35, 25:35, 3].astype(int)
    assert grain.std() > 25       # noise between half and full ink


def test_moving_a_kernel_keeps_its_ink_and_its_centre():
    kernel = round_brush_kernel(5, 1.0)
    moved, cx, cy = subpixel_kernel(kernel, 20.3, 9.9)
    assert moved.shape == (6, 6)
    assert moved.sum() == pytest.approx(kernel.sum(), rel=1e-5)
    left, top = dab_origin(cx, cy, 6, 6)
    cells = np.arange(6) + 0.5
    assert left + (moved.sum(axis=0) * cells).sum() / moved.sum() == pytest.approx(20.3, abs=1e-4)
    assert top + (moved.sum(axis=1) * cells).sum() / moved.sum() == pytest.approx(9.9, abs=1e-4)


@pytest.mark.parametrize(("size", "centre"), [(4, 20.0), (5, 20.5), (5, 20.5004)])
def test_a_kernel_on_the_grid_is_left_alone(size, centre):
    kernel = round_brush_kernel(size, 0.6)
    same, cx, cy = subpixel_kernel(kernel, centre, centre)
    assert same is kernel
    assert (cx, cy) == (pytest.approx(centre, abs=1e-3),) * 2


@pytest.mark.parametrize("size", [1, 2, 3, 4, 9])
def test_the_gpu_quad_covers_the_pixels_of_the_cpu_dab(size):
    for centre in (12.0, 12.3, 12.5, 12.8):
        kernel, cx, cy = subpixel_kernel(np.ones((size, size), np.float32), centre, centre)
        height, width = kernel.shape
        quad = gpu_brush._dab_quad_vertices(cx, cy, width, height).reshape(4, 4)
        left, top = dab_origin(cx, cy, width, height)
        assert quad[0, :2].tolist() == [left, top]
        assert quad[2, :2].tolist() == [left + width, top + height]


# --- the other ways to a stroke --------------------------------------------

def _dragged(tool, canvas, x: float) -> np.ndarray:
    for phase, y in (("press", 10.0), ("move", 50.0), ("release", 50.0)):
        tool.handle(PointerEvent(phase=phase, x=x, y=y, button=1, modifiers=0, pressure=1.0), canvas)
    return canvas[30, :, 3].astype(int)


def test_the_eraser_lies_where_it_was_drawn():
    state = ToolState()
    state.set_brush(size=5, hardness=1.0)
    for x in (30.0, 30.25, 30.5):
        gone = 255 - _dragged(EraserTool(state), np.full((60, 60, 4), 255, np.uint8), x)
        assert _centre(gone) == pytest.approx(x, abs=_BUILD_UP)


def test_snap_to_pixel_paints_and_erases_whole_pixels():
    state = ToolState()
    state.set_foreground((0, 0, 0))
    state.set_brush(size=5, hardness=0.5)
    state.snap_to_pixel = True
    painted = _dragged(BrushTool(state), np.zeros((60, 60, 4), np.uint8), 30.3)
    erased = _dragged(EraserTool(state), np.full((60, 60, 4), 255, np.uint8), 30.3)
    assert set(np.unique(painted)) == {0, 255}
    np.testing.assert_array_equal(erased, 255 - painted)


@pytest.mark.parametrize("x", [30.0, 30.25, 30.5])
def test_a_pen_path_lies_where_it_was_drawn(x):
    canvas = np.zeros((60, 60, 4), np.uint8)
    path = BezierPath(nodes=[PathNode(anchor=(x, 10.0)), PathNode(anchor=(x, 50.0))])
    stroke_along_path(canvas, path, _options(5))
    assert _centre(canvas[30, :, 3].astype(int)) == pytest.approx(x, abs=_BUILD_UP)


@pytest.mark.parametrize("x", [30.0, 30.25, 30.5])
def test_a_vector_stroke_lies_where_it_was_drawn(x):
    canvas = np.zeros((60, 60, 4), np.uint8)
    _rasterise_one(canvas, VectorStroke(points=((x, 10.0), (x, 50.0)), width=5.0, color=(0, 0, 0, 255)))
    assert _centre(canvas[30, :, 3].astype(int)) == pytest.approx(x, abs=_BUILD_UP)


def test_a_thin_vector_stroke_stays_crisp():
    canvas = np.zeros((60, 60, 4), np.uint8)
    _rasterise_one(canvas, VectorStroke(points=((30.3, 10.0), (30.3, 50.0)), width=1.0,
                                          color=(0, 0, 0, 255)))
    assert set(np.unique(canvas[30, :, 3])) == {0, 255}


def test_a_clone_stamp_copies_from_the_same_distance_at_every_place():
    canvas = np.zeros((40, 80, 4), np.uint8)
    canvas[..., 0] = np.arange(80)
    canvas[..., 3] = 255
    state = StampState()
    state.set_source((10.0, 20.0))
    state.begin_stroke((40.0, 20.0))
    for x in np.arange(40.0, 46.0, 0.3):
        stamp_dab(canvas, state, float(x), 20.0, size=3, hardness=1.0)
    assert canvas[20, 40:46, 0].tolist() == [10, 11, 12, 13, 14, 15]
