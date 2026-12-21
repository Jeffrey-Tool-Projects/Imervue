"""Tests for Layer > Group Layer / Ungroup Layer / Show or Hide Group."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint.document import PaintDocument
from Imervue.paint.docks._helpers import (
    GROUP_MARK_HIDDEN,
    GROUP_MARK_SHOWN,
    layer_row_label,
    strip_row_label,
)
from Imervue.paint.layer_grouping import (
    group_active_layer,
    next_group_name,
    toggle_active_group,
    ungroup_active_layer,
)


@pytest.fixture
def doc():
    document = PaintDocument()
    document.load_image(np.zeros((4, 4, 4), dtype=np.uint8))
    document.add_layer(name="ink")
    return document


def test_next_group_name_skips_taken_names():
    assert next_group_name([]) == "Group 1"
    assert next_group_name(["Group 1", "Group 3"]) == "Group 2"
    assert next_group_name(["群組 1"], base="群組") == "群組 2"


def test_grouping_puts_the_active_layer_in_a_new_group(doc):
    assert group_active_layer(doc) == "Group 1"
    assert doc.active_layer().group == "Group 1" and doc.group("Group 1") is not None
    assert group_active_layer(doc) is None                 # already grouped
    doc.set_active_layer(0)
    assert group_active_layer(doc) == "Group 2"


def test_ungrouping_drops_a_group_left_empty(doc):
    group_active_layer(doc)
    doc.set_active_layer(0)
    doc.set_layer_group(0, group="Group 1")
    assert ungroup_active_layer(doc) is True
    assert doc.group("Group 1") is not None                # "ink" is still in it
    doc.set_active_layer(1)
    assert ungroup_active_layer(doc) is True
    assert doc.group("Group 1") is None
    assert ungroup_active_layer(doc) is False               # nothing to take out


def test_toggling_the_group_hides_and_shows_it(doc):
    assert toggle_active_group(doc) is None                 # not in a group
    group_active_layer(doc)
    assert toggle_active_group(doc) is False
    assert doc.group("Group 1").visible is False
    assert toggle_active_group(doc) is True


def test_an_empty_document_has_nothing_to_group():
    document = PaintDocument()
    assert group_active_layer(document) is None
    assert ungroup_active_layer(document) is False
    assert toggle_active_group(document) is None


class _Layer:
    def __init__(self, name, group=None, color_label=None):
        self.name, self.group, self.color_label = name, group, color_label


@pytest.mark.parametrize(("layer", "visible", "expected"), [
    (_Layer("ink"), True, "ink"),
    (_Layer("ink", "Sky"), True, f"{GROUP_MARK_SHOWN}Sky / ink"),
    (_Layer("ink", "Sky"), False, f"{GROUP_MARK_HIDDEN}Sky / ink"),
])
def test_row_labels_name_the_group(layer, visible, expected):
    assert layer_row_label(layer, visible) == expected
    assert strip_row_label(expected) == "ink"


def test_strip_keeps_a_name_that_only_looks_grouped():
    assert strip_row_label("a / b") == "a / b"
    assert strip_row_label(f"{GROUP_MARK_SHOWN}no separator") == f"{GROUP_MARK_SHOWN}no separator"
