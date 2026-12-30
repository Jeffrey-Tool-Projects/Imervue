"""Where painted pixels go when the active layer cannot keep them.

A vector layer's ``image`` is redrawn from its strokes on every composite, and
an adjustment layer's is never shown, so pixels written there were lost without
a word. Tools and menu actions ask here first:

* what **draws** something new gets a clear buffer, which becomes an ordinary
  layer above the active one as soon as it holds a pixel;
* what **changes** pixels that are already there is turned down, since such a
  layer has none of its own.

Qt-free; :mod:`Imervue.paint.pixel_target_notice` tells the user.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from Imervue.paint.damage import DamageRect
    from Imervue.paint.document import PaintDocument
    from Imervue.paint.layer_model import Layer
    from Imervue.paint.pointer_event import PointerEvent

VECTOR = "vector"
ADJUSTMENT = "adjustment"

#: Tools that add something new, which can live on a layer of its own.
DRAWING_TOOLS = frozenset({
    "brush", "fill", "gradient", "speech_bubble",
    "shape_rect", "shape_ellipse", "shape_line", "shape_polygon",
})
#: Tools that rework the pixels of the layer they are used on.
RETOUCHING_TOOLS = frozenset({
    "eraser", "smudge", "blur", "dodge", "burn", "sponge", "clone_stamp", "move", "transform",
})


def pixelless_kind(layer: Layer | None) -> str | None:
    """:data:`VECTOR` or :data:`ADJUSTMENT` for a layer that cannot keep pixels, else ``None``."""
    if layer is None:
        return None
    if getattr(layer, "adjustment", None) is not None:
        return ADJUSTMENT
    if getattr(layer, "vector_data", None) is not None:
        return VECTOR
    return None


def pixels_changed(layer: Layer) -> None:
    """Note that *layer*'s pixels were edited: a text layer stops being editable text.

    Edit Text… draws the words again from scratch, which would drop the edit.
    """
    if getattr(layer, "text_data", None) is not None:
        layer.text_data = None


def rasterise_vector_layer(layer: Layer) -> bool:
    """Turn a vector layer into an ordinary one with the same picture; False for other layers."""
    from Imervue.paint.vector_layer import realise_vector_layer
    if not realise_vector_layer(layer):
        return False
    layer.vector_data = None
    return True


class DrawTarget:
    """The buffer one drawing paints into: the active layer's, or one for a new layer."""

    def __init__(self, document: PaintDocument):
        self._document = document
        self.layer = document.active_layer()
        self.kind = pixelless_kind(self.layer)
        self.image: np.ndarray | None = None if self.layer is None else self.layer.image
        if self.kind is not None:
            # Zeroed by the system on first use, so an event that paints nothing costs nothing.
            self.image = np.zeros(self.layer.image.shape, dtype=np.uint8)

    @property
    def source(self) -> np.ndarray | None:
        """The picture a fill matches its colours against, or ``None`` for the buffer itself."""
        if self.kind == VECTOR:
            return self.layer.image
        if self.kind == ADJUSTMENT:
            return self._document.composite()
        return None

    def place(self, damage: DamageRect | None = None) -> Layer | None:
        """Keep what was drawn; the layer it needed, or ``None`` when no new one was added.

        *damage* bounds the pixels painted since the last call, which spares
        looking through the whole buffer for them.
        """
        if self.layer is None:
            return None
        if self.kind is None:
            pixels_changed(self.layer)
            return None
        painted = self.image
        if damage is not None and not damage.is_empty:
            painted = painted[max(0, damage.y):damage.y2, max(0, damage.x):damage.x2]
        if not painted.any():
            return None
        layer = self._document.add_layer()
        layer.image = self.image
        self._document.invalidate_composite()
        return layer


class PixelTargetGuard:
    """Gives the tool dispatcher the buffer each pointer event may paint into.

    ``document`` returns the live document. ``placed(layer, kind)`` hears of a
    new layer, ``refused(tool, kind)`` of a press that was turned down.
    """

    def __init__(
        self, document: Callable[[], PaintDocument],
        placed: Callable[[Layer, str], None],
        refused: Callable[[str, str], None],
    ):
        self._document = document
        self._placed = placed
        self._refused = refused
        self._target: DrawTarget | None = None

    @property
    def source(self) -> np.ndarray | None:
        """See :attr:`DrawTarget.source`; ``None`` while the active layer keeps pixels."""
        return None if self._target is None else self._target.source

    def buffer(self, tool: str | None, evt: PointerEvent, canvas: np.ndarray) -> np.ndarray | None:
        """The array *tool* may work on for *evt*; ``None`` when it may not work here."""
        document = self._document()
        layer = document.active_layer()
        kind = pixelless_kind(layer)
        if kind is None or tool not in DRAWING_TOOLS:
            self._target = None
            if kind is None or tool not in RETOUCHING_TOOLS:
                return canvas
            if evt.phase == "press":
                self._refused(tool, kind)
            return None
        if self._target is None or self._target.layer is not layer or evt.phase == "press":
            self._target = DrawTarget(document)
        return self._target.image

    def allows(self, tool: str) -> bool:
        """Whether *tool* may change the active layer's pixels; says so when it may not."""
        kind = pixelless_kind(self._document().active_layer())
        if kind is not None:
            self._refused(tool, kind)
        return kind is None

    def painted(self, evt: PointerEvent, handled: bool, damage: DamageRect) -> None:
        """After the tool ran: put its first pixels on a new layer of their own."""
        target = self._target
        if target is None:
            return
        layer = target.place(damage) if handled else None
        if layer is not None:
            self._placed(layer, target.kind)
        if layer is not None or not handled or evt.phase in ("release", "leave"):
            self._target = None
