"""Pen pressure along a stroke: every dab follows it, not only the first one."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from Imervue.paint import brush_engine, gpu_brush
from Imervue.paint.brush_engine import BrushStroke, BrushStrokeOptions
from Imervue.paint.gpu_brush import make_brush_stroke
from Imervue.paint.pointer_event import PointerEvent
from Imervue.paint.tool_state import ToolState
from Imervue.paint.tools.painting import BrushTool, EraserTool

_RAMP = [*np.linspace(0.1, 1.0, 21), *np.linspace(1.0, 0.1, 21)[1:]]


def _state(**brush) -> ToolState:
    state = ToolState()
    state.set_foreground((200, 30, 30))
    state.set_brush(**{"size": 30, "hardness": 1.0, **brush})
    return state


def _event(phase: str, x: float, pressure: float, y: float = 40.0) -> PointerEvent:
    return PointerEvent(phase=phase, x=x, y=y, button=1, modifiers=0, pressure=pressure)


def _draw(tool, canvas, pressures, *, end_x=None, end_pressure=0.0) -> np.ndarray:
    """Drag *tool* from x=40 to x=440 with *pressures* spread evenly along the way."""
    xs = np.linspace(40.0, 440.0, len(pressures))
    for index, (x, pressure) in enumerate(zip(xs, pressures, strict=True)):
        tool.handle(_event("move" if index else "press", float(x), float(pressure)), canvas)
    tool.handle(_event("release", 440.0 if end_x is None else end_x, end_pressure), canvas)
    return canvas


def _canvas() -> np.ndarray:
    return np.zeros((80, 480, 4), np.uint8)


def _width(canvas: np.ndarray, x: int) -> int:
    return int((canvas[:, x, 3] > 20).sum())


def _options(**overrides) -> BrushStrokeOptions:
    return BrushStrokeOptions(**{
        "color": (200, 30, 30), "size": 30, "opacity": 1.0, "hardness": 1.0, **overrides})


# --- the brush -------------------------------------------------------------

def test_a_line_swells_and_thins_with_the_pen():
    canvas = _draw(BrushTool(_state()), _canvas(), _RAMP)
    start, quarter, middle, last, end = (_width(canvas, x) for x in (45, 140, 240, 340, 435))
    assert start < quarter < middle
    assert end < last < middle
    assert middle >= 27
    assert max(start, end) <= 14


def test_full_pressure_keeps_the_brush_at_its_size():
    canvas = _draw(BrushTool(_state()), _canvas(), [1.0] * 10)
    assert {_width(canvas, x) for x in range(60, 420, 20)} <= {27, 28, 29, 30}


def test_a_light_press_does_not_thin_what_follows():
    canvas = _draw(BrushTool(_state()), _canvas(), [0.05, *[1.0] * 9])
    assert _width(canvas, 240) >= 27


def test_lifting_the_pen_does_not_pinch_the_tail():
    canvas = _draw(BrushTool(_state()), _canvas(), [1.0, 1.0], end_x=460.0, end_pressure=0.0)
    assert _width(canvas, 458) >= 27


def test_the_stabiliser_delays_the_pressure_with_the_line():
    canvas = _draw(BrushTool(_state(stabilizer=0.7)), _canvas(), _RAMP)
    widths = [_width(canvas, x) for x in range(45, 436)]
    widest = [45 + i for i, width in enumerate(widths) if width == max(widths)]
    assert abs(np.mean(widest) - 240) < 15


def test_a_stabilised_line_ends_at_the_pressure_it_was_drawn_with():
    canvas = _draw(BrushTool(_state(stabilizer=0.9)), _canvas(), [1.0] * 6, end_pressure=0.0)
    assert _width(canvas, 435) >= 27


def test_mirrored_strokes_follow_the_pressure_too():
    state = _state(size=12)
    state.set_symmetry_mode("horizontal")
    canvas = np.zeros((80, 960, 4), np.uint8)
    _draw(BrushTool(state), canvas, _RAMP)
    for middle, end in ((240, 435), (959 - 240, 959 - 435)):
        assert _width(canvas, middle) > _width(canvas, end) > 0


def test_the_smallest_brush_stays_visible_at_any_pressure():
    canvas = _draw(BrushTool(_state(size=1)), _canvas(), [0.0, 0.0, 1.0])
    assert (canvas[..., 3] > 0).any(axis=0)[41:439].all()


# --- the stroke, on the CPU and the GPU ------------------------------------

class _StampSession:
    """Records what the GPU stroke stamps."""

    stamps: list[tuple[np.ndarray, float, float, float]] = []
    opened = 0

    def __init__(self, _layer):
        type(self).stamps = []
        type(self).opened += 1

    def stamp(self, kernel, _color, opacity, x, y):
        type(self).stamps.append((kernel, opacity, x, y))

    def read_back(self, _into):
        """Nothing was drawn, so there is nothing to copy back."""

    def dispose(self):
        """No GL objects were made."""


def _cpu_stamps(monkeypatch, run) -> list[tuple[np.ndarray, float, float, float]]:
    stamps: list[tuple[np.ndarray, float, float, float]] = []
    real = brush_engine.lay_dab

    def record(wash, canvas, x, y, kernel, color, **kwargs):
        stamps.append((kernel, kwargs["opacity"], x, y))
        return real(wash, canvas, x, y, kernel, color, **kwargs)

    monkeypatch.setattr(brush_engine, "lay_dab", record)
    run()
    return stamps


def _sizes(monkeypatch, run) -> list[int]:
    """The brush sizes *run* paints with, dab by dab."""
    sizes: list[int] = []
    real = BrushStroke._next_kernel

    def record(self, size, x, y):
        sizes.append(size)
        return real(self, size, x, y)

    monkeypatch.setattr(BrushStroke, "_next_kernel", record)
    run()
    return list(sizes)


def _ramped(stroke: BrushStroke) -> None:
    canvas = _canvas()
    stroke.set_pressure(0.2)
    stroke.begin(canvas, 40.0, 40.0)
    stroke.set_pressure(0.8)
    stroke.end(canvas, 200.0, 40.0)


def test_size_and_opacity_change_evenly_between_two_points(monkeypatch):
    sizes = _sizes(monkeypatch, lambda: _ramped(BrushStroke(_options(opacity=0.5))))
    stamps = _cpu_stamps(monkeypatch, lambda: _ramped(BrushStroke(_options(opacity=0.5))))
    opacities = [opacity for _kernel, opacity, _x, _y in stamps]
    assert (sizes[0], sizes[-1]) == (13, 26)
    assert sizes == sorted(sizes)
    assert max(np.diff(sizes)) <= 1
    assert (opacities[0], opacities[-1]) == (pytest.approx(0.1), pytest.approx(0.4))
    assert max(np.diff(opacities)) < 0.02


@pytest.fixture
def gpu_stroke(monkeypatch):
    monkeypatch.setattr(gpu_brush, "gpu_available", lambda: True)
    monkeypatch.setattr(gpu_brush, "GPUDabSession", _StampSession)
    monkeypatch.setattr(_StampSession, "opened", 0)
    stroke = make_brush_stroke(_options())
    assert type(stroke) is not BrushStroke
    return stroke


def _straight(stroke: BrushStroke) -> None:
    canvas = _canvas()
    stroke.begin(canvas, 40.0, 40.0)
    stroke.end(canvas, 200.0, 40.0)


def test_a_light_stroke_is_painted_on_the_cpu(gpu_stroke):
    canvas, expected = _canvas(), _canvas()
    for stroke, target in ((gpu_stroke, canvas), (BrushStroke(_options()), expected)):
        stroke.set_pressure(0.5)
        stroke.begin(target, 40.0, 40.0)
        stroke.end(target, 200.0, 40.0)
    assert _StampSession.opened == 0
    np.testing.assert_array_equal(canvas, expected)
    assert canvas[40, 120, 3] == pytest.approx(128, abs=1)


def test_a_stroke_the_pen_lets_up_on_goes_on_on_the_cpu(gpu_stroke):
    canvas = _canvas()
    gpu_stroke.begin(canvas, 40.0, 40.0)
    assert len(_StampSession.stamps) == 1 and not canvas.any()
    gpu_stroke.set_pressure(0.5)
    gpu_stroke.extend(canvas, 200.0, 40.0)
    gpu_stroke.end(canvas, 240.0, 40.0)
    assert len(_StampSession.stamps) == 1
    assert canvas[40, 60:230, 3].all()


def test_the_gpu_stroke_stamps_the_same_dabs(monkeypatch, gpu_stroke):
    expected = _cpu_stamps(monkeypatch, lambda: _straight(BrushStroke(_options())))
    _straight(gpu_stroke)
    assert len(_StampSession.stamps) == len(expected) > 10
    for (kernel, *rest), (cpu_kernel, *cpu_rest) in zip(_StampSession.stamps, expected, strict=True):
        assert rest == cpu_rest
        np.testing.assert_array_equal(kernel, cpu_kernel)


def test_a_stroke_without_pressure_is_painted_in_full(monkeypatch):
    def run():
        stroke, canvas = BrushStroke(_options(opacity=0.5)), _canvas()
        stroke.begin(canvas, 40.0, 40.0)
        stroke.end(canvas, 80.0, 40.0)

    assert set(_sizes(monkeypatch, run)) == {30}
    assert {opacity for _kernel, opacity, _x, _y in _cpu_stamps(monkeypatch, run)} == {0.5}


@pytest.mark.parametrize(("given", "used"), [(-1.0, 0.1), (0.0, 0.1), (1.0, 1.0), (7.0, 1.0)])
def test_pressure_is_held_inside_its_range(monkeypatch, given, used):
    def run():
        stroke = BrushStroke(_options())
        stroke.set_pressure(given)
        stroke.begin(_canvas(), 40.0, 40.0)

    ((_kernel, opacity, _x, _y),) = _cpu_stamps(monkeypatch, run)
    assert opacity == pytest.approx(used)


def test_a_wide_brush_reuses_a_bounded_set_of_kernels():
    stroke = BrushStroke(_options(size=500))
    sizes = {stroke._size_at(pressure) for pressure in np.linspace(0.0, 1.0, 2001)}
    assert max(sizes) == 500
    assert min(sizes) == pytest.approx(150, abs=7)
    assert len(sizes) <= 65


@pytest.mark.parametrize("kind", ["pen", "pencil", "marker", "airbrush", "watercolor", "sumi"])
def test_every_kind_gets_thinner_kernels(monkeypatch, kind):
    sizes = _sizes(monkeypatch, lambda: _ramped(BrushStroke(_options(kind=kind, seed=5))))
    assert (sizes[0], sizes[-1]) == (13, 26)


def test_sumi_keeps_its_hairs_at_every_width():
    stroke = BrushStroke(_options(kind="sumi", size=60, seed=5))
    full, half = stroke._kernel_for(60), stroke._kernel_for(30)
    shrunk = full.reshape(30, 2, 30, 2).mean(axis=(1, 3))
    assert np.abs(half - shrunk).mean() < 0.05


def test_pixel_art_stays_a_hard_square():
    stroke, canvas = BrushStroke(_options(size=10, pixel_art=True)), _canvas()
    stroke.set_pressure(0.5)
    stroke.begin(canvas, 40.0, 40.0)
    ys, xs = np.nonzero(canvas[..., 3])
    assert (np.ptp(ys) + 1, np.ptp(xs) + 1) == (6, 6)
    assert len(ys) == 36


def test_a_custom_tip_is_resized(monkeypatch, tmp_path):
    tip = np.zeros((40, 40, 4), np.uint8)
    tip[10:30, 10:30, 3] = 255
    path = tmp_path / "tip.png"
    Image.fromarray(tip, "RGBA").save(path)
    stroke = BrushStroke(_options(tip_path=str(path)))
    sizes = _sizes(monkeypatch, lambda: _ramped(stroke))
    assert (sizes[0], sizes[-1]) == (13, 26)
    assert stroke._kernel_for(13).shape == (13, 13)


# --- the eraser ------------------------------------------------------------

def _erased(pressures, **kwargs) -> np.ndarray:
    canvas = np.full((80, 480, 4), 255, np.uint8)
    return _draw(EraserTool(_state(size=6, opacity=0.2)), canvas, pressures, **kwargs)


def test_the_eraser_presses_harder_and_softer_along_a_stroke():
    alpha = _erased(_RAMP)[40, :, 3].astype(int)
    assert alpha[240] < alpha[140] < alpha[50]
    assert alpha[240] < alpha[340] < alpha[430]


def test_lifting_the_pen_keeps_the_eraser_s_last_pressure():
    alpha = _erased([1.0, 1.0], end_x=470.0, end_pressure=0.0)[40, :, 3].astype(int)
    assert abs(int(alpha[455]) - int(alpha[240])) < 40
