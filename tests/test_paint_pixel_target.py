"""Every Paint tool on every kind of layer: nothing painted may vanish.

A vector layer is redrawn from its strokes and an adjustment layer never shows
its pixels, so what a tool wrote there was gone at the next redraw. These
gestures go through the real dispatcher, document and undo stack; no widget is
built, so they run on every CI machine.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.adjustments import Adjustment
from Imervue.paint.damage import DamageRect
from Imervue.paint.document import PaintDocument
from Imervue.paint.pixel_target import (
    ADJUSTMENT,
    DRAWING_TOOLS,
    RETOUCHING_TOOLS,
    VECTOR,
    DrawTarget,
    PixelTargetGuard,
    pixelless_kind,
    pixels_changed,
    rasterise_vector_layer,
)
from Imervue.paint.pointer_event import PointerEvent
from Imervue.paint.text_layer import TextLayerData, add_text_layer
from Imervue.paint.text_render import TextRenderOptions
from Imervue.paint.tool_dispatcher import DispatcherHooks, ToolDispatcher
from Imervue.paint.undo_stack import UndoStack
from Imervue.paint.vector_layer import VectorStroke
from Imervue.user_settings.user_setting_dict import user_setting_dict

SIZE = 64
ALT = 0x08000000
#: Tools that write no pixels into the active layer: they pick a colour, change the selection or
#: the canvas size, add a layer of their own (text) or go through ``commit_pen_path`` (the pen).
OTHER_TOOLS = {
    "eyedropper", "select_rect", "select_lasso", "select_wand", "select_quick",
    "crop", "text", "bezier_pen",
}
#: Layers that keep the pixels painted on them.
KEEPING = ("raster", "text")


@pytest.fixture(autouse=True)
def _clean_state(qapp):
    """A fresh tool state; Qt has to be up to draw the letters of a text layer."""
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    yield
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


def _stroke(**changes) -> VectorStroke:
    return VectorStroke(**{"points": ((8.0, 32.0), (56.0, 32.0)), "width": 10.0,
                           "color": (0, 0, 200, 255), **changes})


def _document(kind: str) -> PaintDocument:
    """A white sheet with an active layer of *kind* on it, holding a blue bar where it can."""
    document = PaintDocument()
    document.load_image(np.full((SIZE, SIZE, 4), 255, dtype=np.uint8))
    if kind == "adjustment":
        document.add_adjustment_layer(Adjustment(kind="brightness_contrast", params={}))
    elif kind == "vector":
        document.add_vector_layer().vector_data.add(_stroke())
    elif kind == "text":
        add_text_layer(document, TextLayerData(
            TextRenderOptions(text="Hi", size=30, color=(0, 0, 200)), x=10, y=10))
    else:
        document.add_layer().image[27:38, 8:57] = (0, 0, 200, 255)
    document.composite()
    return document


class _Bench:
    """A document, its history and the dispatcher, wired as the workspace wires them."""

    def __init__(self, kind: str):
        self.document = _document(kind)
        self.start = self.document.active_layer()
        self.history = UndoStack(self.document)
        self.placed: list = []
        self.refused: list = []
        self.state = ts.load_tool_state()
        self.state.set_foreground((220, 20, 20))
        self.state.set_brush(size=9)
        self.dispatcher = ToolDispatcher(
            self.state, image_provider=lambda: self.document.active_layer().image,
            hooks=DispatcherHooks(
                selection_provider=self.document.selection,
                set_selection=self.document.set_selection,
                composite_provider=self.document.composite,
                commit_undo=self._commit,
                pixel_guard=PixelTargetGuard(
                    lambda: self.document,
                    placed=lambda layer, kind: self.placed.append((layer, kind)),
                    refused=lambda tool, kind: self.refused.append((tool, kind)),
                ),
            ),
        )

    def _commit(self) -> None:
        self.history.commit(regions=self.dispatcher.history_regions)

    def send(self, phase: str, x: float, y: float, *, modifiers: int = 0) -> bool:
        return self.dispatcher(PointerEvent(
            phase=phase, x=x, y=y, button=1, modifiers=modifiers, pressure=1.0))

    def drag(self, start: tuple[float, float], *way: tuple[float, float]) -> None:
        self.send("press", *start)
        for point in way:
            self.send("move", *point)
        self.send("release", *(way or (start,))[-1])

    def use(self, tool: str) -> None:
        """One whole, typical gesture with *tool*, across the bar in the middle."""
        self.state.set_tool(tool)
        if tool == "fill":
            self.drag((32, 32))
        elif tool == "shape_polygon":
            for corner in ((14, 14), (50, 16), (30, 52), (14, 14)):
                self.drag(corner)
        elif tool == "clone_stamp":
            self.send("press", 32, 32, modifiers=ALT)
            self.send("release", 32, 32, modifiers=ALT)
            self.drag((30, 50), (40, 52))
        elif tool == "transform":
            self.send("move", 32, 32)
            self.drag((32, 32), (32, 44))
            self.dispatcher.commit_transform()
        else:
            self.drag((20, 14), (32, 30), (44, 50))

    def redraw(self) -> np.ndarray:
        """What the canvas shows after drawing everything again from the layers."""
        self.document.invalidate_composite()
        return self.document.composite().copy()


def _hidden_pixels(document: PaintDocument) -> list[str]:
    """Layers whose pixels are not what the canvas shows of them."""
    hidden = []
    for layer in document.layers():
        if layer.adjustment is not None and layer.image.any() or layer.vector_data is not None and not np.array_equal(
                layer.image, layer.vector_data.render(layer.image.shape[:2])):
            hidden.append(layer.name)
    return hidden


def test_every_tool_is_sorted_into_one_group():
    """A new tool has to say what it does with a layer that keeps no pixels."""
    handlers = set(_Bench("raster").dispatcher._handlers)  # noqa: SLF001
    assert handlers == DRAWING_TOOLS | RETOUCHING_TOOLS | OTHER_TOOLS
    assert not DRAWING_TOOLS & RETOUCHING_TOOLS
    assert not (DRAWING_TOOLS | RETOUCHING_TOOLS) & OTHER_TOOLS


@pytest.mark.parametrize("tool", sorted(DRAWING_TOOLS | RETOUCHING_TOOLS))
@pytest.mark.parametrize("kind", KEEPING)
def test_layers_that_keep_pixels_are_painted_as_before(tool, kind):
    bench = _Bench(kind)
    before, layers = bench.start.image.copy(), bench.document.layer_count
    bench.use(tool)
    assert not np.array_equal(bench.start.image, before)
    assert bench.document.layer_count == layers
    assert bench.placed == bench.refused == []


@pytest.mark.parametrize("tool", sorted(DRAWING_TOOLS | RETOUCHING_TOOLS))
def test_every_gesture_is_one_undo_step(tool):
    """Gradient, speech bubble and move left none, so closing the tab dropped them unasked."""
    bench = _Bench("raster")
    before = bench.redraw()
    bench.use(tool)
    assert bench.history.undo()
    assert np.array_equal(bench.redraw(), before)
    # Alt-click, which sets where the clone stamp copies from, is a step of its own.
    assert bench.history.can_undo() == (tool == "clone_stamp")


@pytest.mark.parametrize("tool", sorted(DRAWING_TOOLS))
@pytest.mark.parametrize("kind", [VECTOR, ADJUSTMENT])
def test_a_drawing_lands_on_a_new_layer_and_stays(tool, kind):
    bench = _Bench(kind)
    before, names = bench.redraw(), [layer.name for layer in bench.document.layers()]
    strokes = list(bench.start.vector_data.strokes) if kind == VECTOR else None
    bench.use(tool)

    shown = bench.redraw()
    assert not np.array_equal(shown, before)
    assert np.array_equal(bench.redraw(), shown)
    layer = bench.document.active_layer()
    assert layer is not bench.start
    assert pixelless_kind(layer) is None
    assert bench.document.layers()[-2:] == [bench.start, layer]
    assert bench.placed == [(layer, kind)]
    assert bench.refused == []
    assert _hidden_pixels(bench.document) == []
    if kind == VECTOR:
        assert bench.start.vector_data.strokes == strokes

    assert bench.history.undo()       # the layer and the drawing on it are one step
    assert [layer.name for layer in bench.document.layers()] == names
    assert bench.document.active_layer() is bench.start
    assert np.array_equal(bench.redraw(), before)
    assert not bench.history.can_undo()
    assert bench.history.redo()
    assert np.array_equal(bench.redraw(), shown)


@pytest.mark.parametrize("tool", sorted(RETOUCHING_TOOLS))
@pytest.mark.parametrize("kind", [VECTOR, ADJUSTMENT])
def test_a_tool_that_reworks_pixels_is_turned_down_aloud(tool, kind):
    bench = _Bench(kind)
    before = bench.redraw()
    bench.use(tool)
    assert np.array_equal(bench.redraw(), before)
    assert bench.document.layer_count == 2
    assert bench.placed == []
    assert set(bench.refused) == {(tool, kind)}
    assert _hidden_pixels(bench.document) == []
    assert not bench.history.can_undo()       # nothing changed, so no step to undo


@pytest.mark.parametrize("kind", [VECTOR, ADJUSTMENT])
def test_the_next_stroke_joins_the_same_new_layer(kind):
    bench = _Bench(kind)
    bench.use("brush")
    bench.drag((10, 56), (50, 58))
    assert bench.document.layer_count == 3
    assert len(bench.placed) == 1
    assert bench.start.image[56, 30, 3] == 0
    assert bench.document.active_layer().image[57, 30, 3] == 255


@pytest.mark.parametrize("tool", ["brush", "shape_rect", "gradient"])
def test_no_layer_is_added_when_nothing_is_painted(tool):
    bench = _Bench(VECTOR)
    bench.document.set_selection(np.zeros((SIZE, SIZE), dtype=bool))
    bench.state.set_foreground(None)
    bench.state.set_background(None)
    bench.state.set_tool(tool)
    bench.send("move", 30, 30)
    bench.drag((20, 20), (21, 20))
    assert bench.document.layer_count == 2
    assert bench.placed == []


def test_a_fill_on_a_vector_layer_stops_at_its_lines():
    bench = _Bench(VECTOR)
    bench.start.vector_data.strokes[:] = [
        _stroke(points=((16.0, 16.0), (48.0, 16.0), (48.0, 48.0), (16.0, 48.0), (16.0, 16.0)),
                width=4.0)]
    bench.start.vector_data.invalidate_cache()
    bench.redraw()
    bench.state.set_tool("fill")
    bench.drag((32, 32))
    filled = bench.document.active_layer().image[..., 3] > 0
    assert filled[32, 32]
    assert not filled[4, 4]


def test_a_fill_on_an_adjustment_layer_takes_the_area_seen_there():
    bench = _Bench("raster")
    bench.document.add_adjustment_layer(Adjustment(kind="brightness_contrast", params={}))
    bench.redraw()
    bench.state.set_tool("fill")
    bench.drag((32, 32))
    filled = bench.document.active_layer().image[..., 3] > 0
    assert filled[32, 32]             # the blue bar
    assert not filled[4, 4]           # not the paper around it


def test_changing_to_a_vector_layer_mid_stroke_moves_the_stroke_not_the_pen_lines():
    bench = _Bench("raster")
    bench.document.add_vector_layer()
    bench.document.set_active_layer(1)
    bench.state.set_tool("brush")
    bench.send("press", 10, 10)
    bench.document.set_active_layer(2)
    bench.send("move", 50, 10)
    bench.send("release", 50, 10)
    assert bench.document.active_layer().image[10, 40, 3] > 0
    assert _hidden_pixels(bench.document) == []
    assert bench.history.can_undo()


def test_an_eraser_left_on_a_vector_layer_does_not_go_on_by_hovering():
    bench = _Bench("raster")
    raster = bench.start
    bench.document.add_vector_layer()
    bench.document.set_active_layer(1)
    bench.state.set_tool("eraser")
    bench.send("press", 10, 32)
    bench.document.set_active_layer(2)
    bench.send("move", 14, 32)
    bench.send("release", 14, 32)
    bench.document.set_active_layer(1)
    before = raster.image.copy()
    assert bench.send("move", 50, 32) is False
    assert np.array_equal(raster.image, before)
    assert bench.history.can_undo()           # what was erased before the switch is one step


def test_a_transform_box_does_not_follow_to_a_vector_layer():
    bench = _Bench("raster")
    bench.state.set_tool("transform")
    bench.send("move", 32, 32)
    bench.drag((32, 32), (32, 44))
    vector = bench.document.add_vector_layer()
    vector.vector_data.add(_stroke())
    before = bench.redraw()
    assert bench.dispatcher.commit_transform() is False
    assert bench.refused == [("transform", VECTOR)]
    assert np.array_equal(bench.redraw(), before)
    assert bench.dispatcher.discard_transform() is False      # the box is gone


def test_picking_a_colour_and_selecting_still_work_on_a_vector_layer():
    bench = _Bench(VECTOR)
    bench.state.set_tool("eyedropper")
    bench.drag((32, 32))
    assert bench.state.foreground == (0, 0, 200)
    bench.state.set_tool("select_wand")
    bench.drag((32, 32))
    assert bench.document.selection()[32, 32]
    assert not bench.document.selection()[4, 4]
    assert bench.placed == bench.refused == []


def test_painting_goes_on_after_the_image_size_changed():
    """The resized pixels were read-only, so every later stroke failed without a word."""
    bench = _Bench("raster")
    assert bench.document.resize(48, 80)
    bench.document.set_selection(None)
    before = bench.redraw()
    bench.use("brush")
    assert not np.array_equal(bench.redraw(), before)


def test_kinds():
    layers = {kind: _document(kind).active_layer() for kind in (*KEEPING, VECTOR, ADJUSTMENT)}
    assert {kind: pixelless_kind(layer) for kind, layer in layers.items()} == {
        "raster": None, "text": None, VECTOR: VECTOR, ADJUSTMENT: ADJUSTMENT}
    assert pixelless_kind(None) is None


def test_draw_target_without_a_layer():
    target = DrawTarget(PaintDocument())
    assert target.image is None
    assert target.source is None
    assert target.place() is None


def test_draw_target_looks_only_where_it_was_told():
    document = _document(VECTOR)
    target = DrawTarget(document)
    target.image[50, 50] = 255
    assert target.place(DamageRect(-3, -3, 10, 10)) is None
    layer = target.place(DamageRect(49, 49, 4, 4))
    assert layer.image is target.image
    assert document.active_layer() is layer


def test_edited_pixels_end_an_editable_text():
    layer = _document("text").active_layer()
    assert layer.text_data is not None
    pixels_changed(layer)
    assert layer.text_data is None
    pixels_changed(layer)             # and an ordinary layer stays as it is


def test_rasterising_keeps_the_picture_and_lets_the_brush_in():
    bench = _Bench(VECTOR)
    before = bench.redraw()
    assert rasterise_vector_layer(bench.start)
    assert np.array_equal(bench.redraw(), before)
    bench.use("eraser")
    assert bench.start.image[30, 32, 3] == 0
    assert not rasterise_vector_layer(bench.start)
    assert not rasterise_vector_layer(SimpleNamespace(vector_data=None))
