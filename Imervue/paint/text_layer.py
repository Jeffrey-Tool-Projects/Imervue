"""Editable text layers: what the Text tool typed, kept on its own layer.

The Text tool used to stamp its glyphs onto the active layer, after which
the words were pixels for good. It now adds a layer holding the text and its
settings (:class:`TextLayerData`) beside the rendered pixels, so Layer >
Edit Text… can reopen the words, change them and render the layer again.
Painting on the layer makes it plain pixels (``text_data`` cleared).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from Imervue.paint.text_render import (
    DEFAULT_FAMILY,
    TextRenderOptions,
    composite_onto,
    render_text,
)

_NAME_CHARS = 24


@dataclass(frozen=True)
class TextLayerData:
    """The words of a text layer, how they are set, and where they sit."""

    options: TextRenderOptions
    x: int
    y: int

    def to_dict(self) -> dict:
        """A JSON-friendly copy for the document file."""
        raw = asdict(self.options)
        raw["color"] = list(raw["color"])
        return {"options": raw, "x": int(self.x), "y": int(self.y)}

    @classmethod
    def from_dict(cls, raw) -> TextLayerData | None:
        """The saved text, or ``None`` for a missing or damaged entry (a plain layer)."""
        if not isinstance(raw, dict) or not isinstance(raw.get("options"), dict):
            return None
        opts = dict(raw["options"])
        try:
            colour = tuple(int(c) for c in opts.get("color", (0, 0, 0)))[:3]
            options = TextRenderOptions(
                text=str(opts.get("text", "")),
                family=str(opts.get("family", "")) or DEFAULT_FAMILY,
                size=int(opts.get("size", 36)), color=colour if len(colour) == 3 else (0, 0, 0),
                bold=bool(opts.get("bold", False)), italic=bool(opts.get("italic", False)),
                vertical=bool(opts.get("vertical", False)),
                line_spacing=float(opts.get("line_spacing", 1.0)))
            return cls(options=options, x=int(raw.get("x", 0)), y=int(raw.get("y", 0)))
        except (TypeError, ValueError):
            return None


def text_layer_name(text: str) -> str:
    """A layer name from the first words of *text*."""
    line = " ".join(text.split())
    return line if len(line) <= _NAME_CHARS else line[:_NAME_CHARS - 1].rstrip() + "…"


def render_text_layer(shape: tuple[int, int], data: TextLayerData,
                      selection: np.ndarray | None = None) -> np.ndarray:
    """The layer's pixels: the text drawn at its place on a clear canvas of *shape*."""
    image = np.zeros((int(shape[0]), int(shape[1]), 4), dtype=np.uint8)
    rendered = render_text(data.options)
    if rendered.size:
        composite_onto(image, rendered, int(data.x), int(data.y), selection=selection)
    return image


def add_text_layer(document, data: TextLayerData,
                   selection: np.ndarray | None = None):
    """Put *data* on a new layer above the active one; the layer, or ``None`` without a canvas."""
    shape = document.shape
    if shape is None or not data.options.text:
        return None
    layer = document.add_layer(name=text_layer_name(data.options.text))
    layer.image[...] = render_text_layer(shape, data, selection)
    layer.text_data = data
    document.invalidate_composite()
    return layer


def edit_text_layer(document, index: int, data: TextLayerData) -> bool:
    """Render layer *index* again from *data*; False when it is not a text layer."""
    layer = document.layer_at(index)
    if layer is None or getattr(layer, "text_data", None) is None or not data.options.text:
        return False
    layer.image[...] = render_text_layer(document.shape, data)
    layer.text_data = data
    layer.name = text_layer_name(data.options.text)
    document.invalidate_composite()
    return True
