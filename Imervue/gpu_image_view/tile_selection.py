"""Standard multi-select on the thumbnail wall: Ctrl+click, Shift+click, select all.

A click on the wall opened the image unless selection mode was already on, and
Ctrl / Shift were ignored, so there was no way to pick a few images, or a
run of them, the way every file browser allows. These pure helpers compute
the new selection; the input controller applies it.
"""
from __future__ import annotations

from collections.abc import Sequence


def select_range(images: Sequence[str], anchor: str | None, target: str) -> list[str]:
    """The images from *anchor* to *target* in wall order, both included.

    Without a usable anchor (none yet, or gone from the wall) the range is
    the target alone.
    """
    try:
        end = images.index(target)
    except ValueError:
        return []
    try:
        start = images.index(anchor) if anchor is not None else end
    except ValueError:
        start = end
    low, high = sorted((start, end))
    return list(images[low:high + 1])


def click_selection(selected: set[str], images: Sequence[str], path: str, *,
                    ctrl: bool, shift: bool, anchor: str | None) -> tuple[set[str], str | None]:
    """The selection and anchor after clicking *path* with the given modifiers.

    Ctrl toggles *path* and makes it the anchor; Shift selects the run from the
    anchor to *path* (added to the selection when Ctrl is held too, replacing
    it otherwise) and keeps the anchor; a plain click toggles *path*.
    """
    if shift:
        run = set(select_range(images, anchor, path))
        new = (set(selected) | run) if ctrl else run
        return new, anchor if anchor is not None else path
    new = set(selected)
    if path in new:
        new.remove(path)
    else:
        new.add(path)
    return new, path

