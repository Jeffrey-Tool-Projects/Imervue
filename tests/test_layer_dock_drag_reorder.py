"""Tests for restacking Paint layers by dragging rows in the Layers dock."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QModelIndex

from Imervue.paint.document import PaintDocument
from Imervue.paint.document_layer_order import stack_order_from_rows


def _document(names=("b", "c", "d")):
    doc = PaintDocument()
    doc.load_image(np.zeros((4, 4, 4), dtype=np.uint8))
    for name in names:
        doc.add_layer(name=name)
    return doc


def _names(doc):
    return [layer.name for layer in doc.layers()]


# ---------------------------------------------------------------------------
# stack_order_from_rows — the pure mapping
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(("rows", "expected"), [
    ([3, 2, 1, 0], [0, 1, 2, 3]),          # untouched
    ([0, 3, 2, 1], [1, 2, 3, 0]),          # bottom layer dragged to the top
    ([1], None),                            # a filtered list: not every layer
    ([2, 2, 0], None),                      # a repeat
    ([], []),
])
def test_stack_order_from_rows(rows, expected):
    assert stack_order_from_rows(rows) == expected


# ---------------------------------------------------------------------------
# PaintDocument.reorder_layers
# ---------------------------------------------------------------------------

def test_reorder_moves_layers_and_keeps_the_active_one():
    doc = _document()
    base = _names(doc)[0]
    doc.set_active_layer(1)                      # "b"
    assert doc.reorder_layers([3, 0, 1, 2]) is True
    assert _names(doc) == ["d", base, "b", "c"]
    assert doc.active_layer().name == "b"


def test_reorder_keeps_the_reference_layer():
    doc = _document()
    doc._reference_layer_index = 3               # "d"  # noqa: SLF001
    doc.reorder_layers([3, 0, 1, 2])
    assert doc._reference_layer_index == 0       # noqa: SLF001


@pytest.mark.parametrize("order", [[0, 1, 2, 3], [0, 1, 2], [0, 0, 1, 2], [1, 2, 3, 4]])
def test_reorder_refuses_a_no_op_or_a_broken_order(order):
    doc = _document()
    before = _names(doc)
    assert doc.reorder_layers(order) is False
    assert _names(doc) == before


# ---------------------------------------------------------------------------
# Through the dock: a moved row restacks the document, one undo step
# ---------------------------------------------------------------------------

def test_dragging_a_row_restacks_the_document(qapp, pump_until):
    from Imervue.paint.dock_panels import LayerDock
    doc = _document()
    dock = LayerDock(doc, None)
    commits = []
    dock.edit_committed.connect(lambda: commits.append(1))
    try:
        top_name = _names(doc)[-1]
        # Row 0 is the top layer; drop it below the last row (the bottom).
        assert dock._list.model().moveRow(QModelIndex(), 0, QModelIndex(), dock._list.count())
        pump_until(lambda: commits)
        assert _names(doc)[0] == top_name
        assert dock._list.item(dock._list.count() - 1).text().endswith(top_name)
    finally:
        dock.deleteLater()


def test_a_filtered_list_is_put_back(qapp, pump_until):
    from Imervue.paint.dock_panels import LayerDock
    doc = _document(("keep-a", "drop", "keep-b"))
    dock = LayerDock(doc, None)
    try:
        dock._search_query = "keep"
        dock.refresh()
        before = _names(doc)
        shown = dock._list.count()
        dock._list.model().moveRow(QModelIndex(), 0, QModelIndex(), shown)
        pump_until(lambda: dock._list.count() == shown and
                   dock._list.item(0).text().endswith("keep-b"))
        assert _names(doc) == before
    finally:
        dock.deleteLater()
