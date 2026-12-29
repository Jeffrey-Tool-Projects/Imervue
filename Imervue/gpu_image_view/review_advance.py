"""Decide when a keyboard mark can move the review cursor to the next photo."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from Imervue.gpu_image_view.tile_focus import focus_ring_active
from Imervue.user_settings.user_setting_dict import user_setting_dict

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

ADVANCE_AFTER_MARK = "advance_after_mark"
_RATINGS = {f"rate_{stars}": stars for stars in range(1, 6)}
_FLAGS = ("cull_pick", "cull_reject")


def advance_enabled(action: str) -> bool:
    """Whether this shortcut and the active profile allow automatic advancement."""
    return ((action in _RATINGS or action in _FLAGS)
            and user_setting_dict.get(ADVANCE_AFTER_MARK, False) is True)


def mark_applied(action: str, path: str) -> bool:
    """Pick and reject always set a flag. A second press of the same rating clears it."""
    if action in _FLAGS:
        return True
    ratings = user_setting_dict.get("image_ratings", {})
    return action in _RATINGS and ratings.get(path) == _RATINGS[action]


@dataclass(frozen=True)
class ReviewPosition:
    """The active keyboard target and its immediate neighbour before a mark."""

    wall: bool
    index: int
    path: str
    following: str | None


def review_position(view: GPUImageView) -> ReviewPosition | None:
    """Identify the focused tile or displayed image using only indexed reads."""
    images = view.model.images
    if view.tile_grid_mode:
        index = view.focused_tile_index
        if not focus_ring_active(view.focus_ring_visible, index, len(images)):
            return None
    else:
        index = view.current_index
        if not view.deep_zoom or not 0 <= index < len(images):
            return None
        if images[index] != view._deep_zoom_path:
            return None
    following = None
    if not view.tile_selection_mode and not view.selected_tiles and index + 1 < len(images):
        following = images[index + 1]
    return ReviewPosition(view.tile_grid_mode, index, images[index], following)
