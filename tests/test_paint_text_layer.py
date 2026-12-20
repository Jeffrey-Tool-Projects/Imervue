"""Tests for editable text layers: add, edit, save / load, and painting makes them pixels."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.paint.document import PaintDocument
from Imervue.paint.text_layer import (
    TextLayerData,
    add_text_layer,
    edit_text_layer,
    render_text_layer,
    text_layer_name,
)
from Imervue.paint.text_render import TextRenderOptions


@pytest.fixture
def doc():
    document = PaintDocument()
    document.load_image(np.zeros((60, 120, 4), dtype=np.uint8))
    return document


def _data(text="Hi", x=5, y=5, **kw):
    return TextLayerData(options=TextRenderOptions(text=text, size=20, color=(255, 0, 0), **kw),
                         x=x, y=y)


def test_names_come_from_the_first_words():
    assert text_layer_name("Hello\n  world") == "Hello world"
    long = text_layer_name("a" * 40)
    assert len(long) == 24 and long.endswith("…")


def test_the_data_survives_a_round_trip():
    data = _data(bold=True, vertical=True, line_spacing=1.5)
    assert TextLayerData.from_dict(data.to_dict()) == data


@pytest.mark.parametrize("raw", [None, "x", {}, {"options": "x"},
                                 {"options": {"size": "big"}}, {"options": {}, "x": "far"}])
def test_damaged_saved_text_is_a_plain_layer(raw):
    assert TextLayerData.from_dict(raw) is None


def test_adding_puts_the_text_on_its_own_layer(qapp, doc):
    base = doc.active_layer().image.copy()
    layer = add_text_layer(doc, _data())
    assert layer is doc.active_layer() and layer.name == "Hi"
    assert layer.text_data == _data()
    assert layer.image[..., 3].any()
    assert np.array_equal(doc.layer_at(0).image, base)        # the layer below is untouched


def test_nothing_is_added_without_text_or_a_canvas(qapp, doc):
    assert add_text_layer(doc, _data(text="")) is None
    assert add_text_layer(PaintDocument(), _data()) is None


def test_editing_renders_the_layer_again(qapp, doc):
    layer = add_text_layer(doc, _data())
    before = layer.image.copy()
    assert edit_text_layer(doc, doc.active_layer_index(), _data(text="Changed", x=40)) is True
    assert layer.name == "Changed" and layer.text_data.options.text == "Changed"
    assert not np.array_equal(layer.image, before)
    assert not layer.image[:, :30, 3].any()                     # moved right of where it was


def test_editing_a_plain_layer_or_with_no_text_is_refused(qapp, doc):
    assert edit_text_layer(doc, 0, _data()) is False
    add_text_layer(doc, _data())
    assert edit_text_layer(doc, doc.active_layer_index(), _data(text="")) is False


def test_render_clips_to_a_selection(qapp):
    selection = np.zeros((60, 120), dtype=bool)
    image = render_text_layer((60, 120), _data(), selection)
    assert not image[..., 3].any()


def test_a_text_layer_survives_save_and_load(qapp, doc, tmp_path):
    from Imervue.paint.document_io import load_document, save_document
    add_text_layer(doc, _data(text="Kept"))
    path = tmp_path / "doc.imervue"
    save_document(doc, path)
    again = load_document(path)
    assert again.layer_at(1).text_data == _data(text="Kept")
    assert again.layer_at(0).text_data is None


def test_duplicating_keeps_the_text(qapp, doc):
    add_text_layer(doc, _data())
    doc.duplicate_active_layer()
    assert doc.active_layer().text_data == _data()
