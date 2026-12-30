"""Tell the painter where a drawing went, or why the active layer cannot take it.

:mod:`Imervue.paint.pixel_target` decides; these messages keep a decision from
passing without a word. Neither one stops the pen: a drawing lands on its new
layer at once, and a tool that was turned down offers to turn a vector layer
into an ordinary one.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint.pixel_target import VECTOR, pixelless_kind, rasterise_vector_layer

if TYPE_CHECKING:
    from Imervue.paint.layer_model import Layer
    from Imervue.paint.paint_workspace import PaintWorkspace
    from Imervue.paint.pixel_target import DrawTarget

# The workspace attribute holding the message shown last.
_LAST_CARD = "_pixel_target_card"
# Long enough to read while drawing on.
_PLACED_MS = 5000
_PLACED = {
    "vector": "A vector layer keeps only Pen lines, so this is on a new layer: {name}",
    "adjustment": "An adjustment layer keeps no picture, so this is on a new layer: {name}",
}
_RASTERISE = "Make It an Ordinary Layer"
_REFUSED = {
    "vector": "{action} works on pixels, and this vector layer has only Pen lines.",
    "adjustment": "{action} works on pixels, and an adjustment layer has none. "
                  "Choose another layer.",
}


def tell_placed(workspace: PaintWorkspace, layer: Layer, kind: str) -> None:
    """Say that a drawing was put on the new *layer*, as the active one could not keep it."""
    toast = getattr(workspace, "toast", None)
    if toast is not None:
        text = _word(f"paint_pixels_placed_{kind}", _PLACED[kind]).format(name=layer.name)
        _show_alone(workspace, toast.info(text, duration_ms=_PLACED_MS))


def tell_refused(workspace: PaintWorkspace, action: str, kind: str) -> None:
    """Say why *action* changed nothing; a vector layer can be made ordinary from the message."""
    toast = getattr(workspace, "toast", None)
    if toast is None:
        return
    offer = None
    if kind == VECTOR:
        layer = workspace.canvas().document().active_layer()
        offer = (_word("paint_pixels_rasterise", _RASTERISE),
                 lambda: rasterise(workspace, layer))
    text = _word(f"paint_pixels_refused_{kind}", _REFUSED[kind]).format(action=action)
    _show_alone(workspace, toast.warning(text, action=offer))


def place_drawing(workspace: PaintWorkspace, target: DrawTarget) -> None:
    """Keep what a menu action drew into *target*, and say so when it needed a new layer."""
    layer = target.place()
    if layer is not None:
        tell_placed(workspace, layer, target.kind)


def layer_to_change(workspace: PaintWorkspace, action: str) -> Layer | None:
    """The active layer when *action* can change its pixels; ``None``, and a message, if not."""
    layer = workspace.canvas().document().active_layer()
    kind = pixelless_kind(layer)
    if kind is None:
        return layer
    tell_refused(workspace, action.rstrip("….").strip(), kind)
    return None


def rasterise(workspace: PaintWorkspace, layer: Layer) -> bool:
    """Make the vector *layer* an ordinary one, as one undo step; False if it is gone by now."""
    from Imervue.paint.workspace_history import commit_document_edit
    layers = workspace.canvas().document().layers()
    if not any(layer is other for other in layers) or not rasterise_vector_layer(layer):
        return False
    commit_document_edit(workspace, _word("paint_pixels_rasterise", _RASTERISE))
    return True


def _show_alone(workspace: PaintWorkspace, card) -> None:
    """Take the last of these messages down, so that several presses do not pile them up."""
    last = getattr(workspace, _LAST_CARD, None)
    if last is not None and last in workspace.toast.visible_cards():
        last.dismiss()
    setattr(workspace, _LAST_CARD, card)


def _word(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)
