"""A brush event reports, and flattens, only what it painted itself."""
from __future__ import annotations

import tracemalloc

import numpy as np
import pytest

from Imervue.paint.brush_engine import BrushStroke, BrushStrokeOptions
from Imervue.paint.compositing import composite_region, composite_stack
from Imervue.paint.document import PaintDocument
from Imervue.paint.pointer_event import PointerEvent
from Imervue.paint.tool_dispatcher import ToolDispatcher
from Imervue.paint.tool_state import ToolState

_HEIGHT, _WIDTH = 120, 400
_INK = BrushStrokeOptions(size=6, opacity=1.0, hardness=1.0, color=(0, 0, 0))


def _document(layers: int = 1) -> PaintDocument:
    doc = PaintDocument()
    doc.load_image(np.full((_HEIGHT, _WIDTH, 4), 255, dtype=np.uint8))
    for index in range(layers):
        doc.add_layer(name=f"ink {index}")
    return doc


def _painter(doc: PaintDocument, **brush) -> ToolDispatcher:
    state = ToolState()
    state.set_tool("brush")
    state.set_foreground((200, 0, 0))
    state.set_brush(size=8, **brush)
    return ToolDispatcher(state, lambda: doc.active_layer().image)


def _send(doc: PaintDocument, tool: ToolDispatcher, phase: str, x: float, y: float):
    """One pointer event, marked on the document the way the canvas does it."""
    assert tool(PointerEvent(phase, x, y, 1, 0, 1.0))
    damage = tool.last_damage
    assert not damage.is_empty, "an empty box makes the canvas flatten everything"
    doc.mark_composite_dirty((damage.x, damage.y, damage.w, damage.h))
    return damage


def test_a_long_stroke_does_not_make_its_events_bigger():
    doc = _document()
    tool = _painter(doc)
    _send(doc, tool, "press", 20, 60)
    widths = [_send(doc, tool, "move", x, 60).w for x in range(40, 380, 20)]
    assert max(widths) <= 20 + 2 * 8


def test_letting_go_where_the_pen_already_is_reports_a_small_box():
    doc = _document()
    tool = _painter(doc)
    _send(doc, tool, "press", 20, 60)
    last = _send(doc, tool, "move", 300, 60)
    assert _send(doc, tool, "release", 300, 60).w <= last.w


@pytest.mark.parametrize("brush", [
    {}, {"stabilizer": 0.6}, {"kind": "pencil"}, {"scatter": 0.5, "color_jitter": 0.3},
])
def test_patching_event_by_event_ends_in_the_same_picture(brush):
    doc = _document(2)
    tool = _painter(doc, **brush)
    doc.composite()
    _send(doc, tool, "press", 30, 30)
    for step in range(1, 12):
        _send(doc, tool, "move", 30 + step * 28, 30 + (step % 4) * 20)
        doc.composite()
    _send(doc, tool, "release", 340, 90)
    patched = doc.composite().copy()
    doc.invalidate_composite()
    np.testing.assert_array_equal(patched, doc.composite())


def test_taking_the_damage_twice_repeats_the_last_box():
    canvas = np.zeros((_HEIGHT, _WIDTH, 4), dtype=np.uint8)
    stroke = BrushStroke(_INK)
    stroke.begin(canvas, 20, 20)
    first = stroke.take_damage()
    assert stroke.take_damage() == first
    stroke.extend(canvas, 200, 20)
    assert stroke.take_damage().x > first.x
    assert stroke.stroke_damage.x == first.x          # the whole stroke is still known


def test_a_stroke_off_the_canvas_reports_nothing():
    canvas = np.zeros((_HEIGHT, _WIDTH, 4), dtype=np.uint8)
    stroke = BrushStroke(_INK)
    stroke.begin(canvas, -500, -500)
    assert stroke.take_damage().is_empty


def test_flattening_a_small_box_copies_no_whole_layer():
    doc = _document(6)
    doc.active_layer().clip = True                    # reads the layer below's alpha
    doc.active_layer().image[50:60, 50:60] = (0, 90, 0, 255)
    layers = [doc.layer_at(index) for index in range(doc.layer_count)]
    composite_region(layers, doc.shape, (50, 50, 10, 10))      # imports and caches first
    tracemalloc.start()
    try:
        patch = composite_region(layers, doc.shape, (50, 50, 10, 10))
        _now, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < _HEIGHT * _WIDTH                     # one layer's alpha alone
    np.testing.assert_array_equal(
        patch, composite_stack(layers, doc.shape)[50:60, 50:60])
