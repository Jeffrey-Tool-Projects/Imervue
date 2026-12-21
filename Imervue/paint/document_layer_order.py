"""Remove, duplicate and reorder owned layers."""
from __future__ import annotations

import copy

from Imervue.paint.layer_model import Layer


def stack_order_from_rows(row_layers: list[int]) -> list[int] | None:
    """The new bottom-to-top layer order from the layer indices of the dock's rows.

    The Layers dock lists the stack top-down, so its rows read in reverse.
    Returns ``None`` unless the rows hold every layer exactly once (a filtered
    list cannot say where the hidden layers go).
    """
    order = [int(index) for index in reversed(row_layers)]
    return order if sorted(order) == list(range(len(order))) else None


class DocumentLayerOrderMixin:
    """Remove, duplicate and reorder owned layers."""

    def remove_active_layer(self) -> None:
        if self._active_index < 0 or len(self._layers) <= 1:
            return  # never remove the last layer
        removed = self._active_index
        del self._layers[removed]
        self._active_index = max(0, self._active_index - 1)
        self._shift_reference_for_remove(removed)
        self._notify()

    def duplicate_active_layer(self) -> None:
        layer = self.active_layer()
        if layer is None:
            return
        duplicate = Layer(
            name=f"{layer.name} copy",
            image=layer.image.copy(),
            opacity=layer.opacity,
            blend_mode=layer.blend_mode,
            visible=layer.visible,
            locked=layer.locked,
            mask=None if layer.mask is None else layer.mask.copy(),
            mask_enabled=layer.mask_enabled,
            clip=layer.clip,
            lock_alpha=layer.lock_alpha,
            group=layer.group,
            adjustment=layer.adjustment,
            effects=layer.effects,
            tone=layer.tone,
            binary=layer.binary,
            # blend_if / vector_data carry mutable state (channel ranges,
            # the stroke list); deep-copy them so edits on the duplicate
            # don't bleed back into the original. Dropping vector_data
            # entirely would silently rasterise a duplicated vector layer.
            blend_if=copy.deepcopy(layer.blend_if),
            vector_data=copy.deepcopy(layer.vector_data),
            color_label=layer.color_label,
            text_data=layer.text_data,       # frozen, so the copy can share it
        )
        insert_at = self._active_index + 1
        self._layers.insert(insert_at, duplicate)
        self._active_index = insert_at
        self._shift_reference_for_insert(insert_at)
        self._notify()

    def reorder_layers(self, order: list[int]) -> bool:
        """Restack the layers: ``order[i]`` is the old index of the new i-th layer.

        The active and reference layers stay on the same layers. Returns
        False (and changes nothing) for an order that is not a permutation
        of the stack or that leaves it as it is.
        """
        count = len(self._layers)
        if sorted(order) != list(range(count)) or list(order) == list(range(count)):
            return False
        new_index = {old: new for new, old in enumerate(order)}
        self._layers = [self._layers[old] for old in order]
        if 0 <= self._active_index < count:
            self._active_index = new_index[self._active_index]
        ref = self._reference_layer_index
        if ref is not None:
            self._reference_layer_index = new_index.get(ref)
        self._notify()
        return True

    def move_active_layer(self, *, up: bool) -> None:
        idx = self._active_index
        target = idx + 1 if up else idx - 1
        if not (0 <= target < len(self._layers)):
            return
        self._layers[idx], self._layers[target] = self._layers[target], self._layers[idx]
        self._active_index = target
        self._swap_reference(idx, target)
        self._notify()
