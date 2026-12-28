"""Bind a viewer context menu to the paths identified when it opened."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from Imervue.gpu_image_view.tile_focus import NO_FOCUS, focus_ring_active
from Imervue.gpu_image_view.tile_loader_results import image_is_current

if TYPE_CHECKING:
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtWidgets import QMenu

    from Imervue.gpu_image_view.gpu_image_view import GPUImageView


@dataclass(frozen=True, slots=True)
class MenuTarget:
    """The visible selection in model order, a single photo, or no target."""

    source: Literal["selection", "pointer", "focus", "zoom", "none"] = "none"
    paths: tuple[str, ...] = ()

    @property
    def path(self) -> str | None:
        """The source for commands which operate on exactly one photo."""
        return self.paths[0] if len(self.paths) == 1 else None

    def is_current(self, view: GPUImageView) -> bool:
        """Require the same live targets before modifying photos, even after sorting."""
        if not self.paths:
            return False
        if not getattr(view, "tile_grid_mode", False):
            return self.source == "zoom" and self.path == _zoom_path(view)
        if self.source == "zoom":
            return False
        selected = _live_selection(view)
        if self.source == "selection":
            return set(selected) == set(self.paths)
        path = self.path
        return not selected and path is not None and image_is_current(view, path)

    def has_pixels(self, view: GPUImageView) -> bool:
        """Whether commands reading the current decoder would still use this photo."""
        if (self.source != "zoom" or not getattr(view, "deep_zoom", None)
                or getattr(view, "_deep_zoom_error", None) or not self.is_current(view)):
            return False
        index = getattr(view, "current_index", -1)
        images = view.model.images
        return 0 <= index < len(images) and images[index] == self.path

    def matches_selection(self, view: GPUImageView) -> bool:
        """Check commands that re-read selected_tiles, including any stale entries."""
        if self.source != "selection":
            return not getattr(view, "selected_tiles", None)
        return self.is_current(view) and len(view.selected_tiles) == len(self.paths)


def _live_selection(view: GPUImageView) -> tuple[str, ...]:
    selected = getattr(view, "selected_tiles", None)
    if not selected or not getattr(view, "tile_selection_mode", False):
        return ()
    if len(selected) == 1:
        path = next(iter(selected))
        return (path,) if image_is_current(view, path) else ()
    paths = set(selected)
    images = view.model.images
    positions = getattr(getattr(view, "_tile_queue", None), "positions", None)
    # An in-place reorder can precede the thumbnail queue's next sync.
    if positions and len(paths) < len(images) and all(
            (i := positions.get(p)) is not None and 0 <= i < len(images) and images[i] == p
            for p in paths):
        return tuple(sorted(paths, key=positions.__getitem__))
    return tuple(dict.fromkeys(p for p in images if p in paths))


def _zoom_path(view: GPUImageView) -> str | None:
    images = getattr(getattr(view, "model", None), "images", None)
    index = getattr(view, "current_index", -1)
    row = images[index] if images and 0 <= index < len(images) else None
    error = getattr(view, "_deep_zoom_error", None)
    path = (getattr(view, "_deep_zoom_loading", None)
            or getattr(view, "_deep_zoom_path", None) or (error[0] if error else None))
    if path:
        return path if path == row or image_is_current(view, path) else None
    if getattr(view, "deep_zoom", None):
        return row
    # Video playback can start before the poster frame reaches the decoder.
    current = getattr(getattr(view, "main_window", None), "_viewer_current_path", None)
    playing = current() if callable(current) else None
    return playing if images is None or playing == row else None


def _resolve(view: GPUImageView, local_pos: QPoint | QPointF | None, keyboard: bool) -> MenuTarget:
    if not getattr(view, "tile_grid_mode", False):
        path = _zoom_path(view)
        return MenuTarget("zoom", (path,)) if path else MenuTarget()
    selected = _live_selection(view)
    if selected:
        return MenuTarget("selection", selected)
    if keyboard or local_pos is None:
        index = getattr(view, "focused_tile_index", NO_FOCUS)
        images = view.model.images
        if focus_ring_active(getattr(view, "focus_ring_visible", False), index, len(images)):
            return MenuTarget("focus", (images[index],))
        if keyboard:
            return MenuTarget()
        path = getattr(view, "_hover_last_path", None) or getattr(view, "_hover_tile_path", None)
    else:
        hit = getattr(getattr(view, "_input", None), "tile_at", None)
        if hit is None:
            from Imervue.gpu_image_view.hover_preview_binding import _tile_under_cursor

            path = _tile_under_cursor(view, local_pos.x(), local_pos.y())
        else:
            path = hit(local_pos.x(), local_pos.y())
    if path and image_is_current(view, path):
        return MenuTarget("pointer", (path,))
    return MenuTarget()


def bind_menu_target(view: GPUImageView, menu: QMenu, local_pos: QPoint | QPointF, *,
                     keyboard: bool = False) -> MenuTarget:
    """Resolve this opening once without changing the viewer's focus or selection."""
    target = _resolve(view, local_pos, keyboard)
    menu._imervue_target = target
    return target


def bound_menu_target(menu: QMenu | None) -> MenuTarget | None:
    """Return the popup snapshot, or None for an independent menu builder."""
    return getattr(menu, "_imervue_target", None)


def menu_target(view: GPUImageView, menu: QMenu | None = None) -> MenuTarget:
    """Read the popup target, or infer one from the view for standalone commands."""
    target = bound_menu_target(menu)
    return target if target is not None else _resolve(view, None, False)
