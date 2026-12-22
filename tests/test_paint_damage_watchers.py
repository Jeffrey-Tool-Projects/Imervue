"""What a time-lapse listens to: each changed box of a document, and the way the pen went."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint import tool_state as ts
from Imervue.paint.canvas import PointerEvent
from Imervue.paint.document import PaintDocument
from Imervue.paint.tool_dispatcher import ToolDispatcher


@pytest.fixture
def document():
    made = PaintDocument()
    made.load_image(np.full((60, 80, 4), 255, dtype=np.uint8))
    made.composite()
    return made


def test_every_change_is_announced_on_its_own(document):
    seen: list = []
    document.watch_damage(seen.append)
    document.mark_composite_dirty((1, 2, 3, 4))
    document.mark_composite_dirty((50, 40, 5, 5))
    assert [tuple(box) for box in seen] == [(1, 2, 3, 4), (50, 40, 5, 5)]


def test_a_box_is_clipped_to_the_canvas(document):
    seen: list = []
    document.watch_damage(seen.append)
    document.mark_composite_dirty((70, 50, 40, 40))
    assert [tuple(box) for box in seen] == [(70, 50, 10, 10)]


def test_a_change_of_anything_is_announced_as_none(document):
    seen: list = []
    document.watch_damage(seen.append)
    document.invalidate_composite()
    assert seen == [None]


def test_a_watcher_can_leave_while_it_is_called(document):
    seen: list = []
    leave = document.watch_damage(lambda box: (seen.append(box), leave()))
    other: list = []
    document.watch_damage(other.append)
    document.mark_composite_dirty((0, 0, 2, 2))
    document.mark_composite_dirty((0, 0, 2, 2))
    leave()                                               # a second time does nothing
    assert len(seen) == 1 and len(other) == 2


def test_the_travel_counts_the_way_painted_only():
    state = ts.ToolState()
    state.set_tool("brush")
    canvas = np.full((100, 100, 4), 255, dtype=np.uint8)
    dispatcher = ToolDispatcher(state, lambda: canvas)
    assert dispatcher.pointer_at is None and dispatcher.pointer_travel == 0
    for phase, x, y in (("press", 10, 10), ("move", 40, 50), ("release", 40, 60),
                        ("press", 90, 90), ("release", 90, 90)):
        dispatcher(PointerEvent(phase, float(x), float(y), 1, 0, 1.0))
    assert dispatcher.pointer_travel == pytest.approx(60)  # not the way to the second dot
    assert dispatcher.pointer_at == (90.0, 90.0)
