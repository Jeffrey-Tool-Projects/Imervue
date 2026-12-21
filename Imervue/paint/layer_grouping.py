"""Layer > Group Layer / Ungroup Layer / Show or Hide Group, on the paint document.

The document already composites layer groups (a PSD's folders open as
groups) but nothing let you make one. Grouping puts the active layer in a new
group; ungrouping takes it out and drops a group left empty; the visibility
toggle hides or shows every layer of the active layer's group at once.
Qt-free: it works on :class:`~Imervue.paint.document.PaintDocument`.
"""
from __future__ import annotations

from collections.abc import Iterable

DEFAULT_GROUP_BASE = "Group"


def next_group_name(existing: Iterable[str], base: str = DEFAULT_GROUP_BASE) -> str:
    """The first of "Group 1", "Group 2" … that is not taken."""
    taken = set(existing)
    number = 1
    while f"{base} {number}" in taken:
        number += 1
    return f"{base} {number}"


def group_active_layer(document, base: str = DEFAULT_GROUP_BASE) -> str | None:
    """Put the active layer in a new group; its name, or ``None`` when nothing changed.

    A layer already in a group is left where it is.
    """
    layer = document.active_layer()
    if layer is None or layer.group:
        return None
    name = next_group_name((group.name for group in document.groups()), base)
    document.create_group(name)
    document.set_layer_group(document.active_layer_index(), group=name)
    return name


def ungroup_active_layer(document) -> bool:
    """Take the active layer out of its group; a group left empty goes too."""
    layer = document.active_layer()
    if layer is None or not layer.group:
        return False
    group = layer.group
    document.set_layer_group(document.active_layer_index(), group=None)
    if not any(other.group == group for other in document.layers()):
        document.delete_group(group)
    return True


def toggle_active_group(document) -> bool | None:
    """Show or hide the active layer's group; its new visibility, ``None`` without one."""
    layer = document.active_layer()
    group = document.group(layer.group) if layer is not None and layer.group else None
    if group is None:
        return None
    document.set_group_attribute(group.name, visible=not group.visible)
    return document.group(group.name).visible
