"""Tile-wall (thumbnail grid) GL rendering for :class:`GPUImageView`.

Extracted from the view so the QWidget keeps only the GL lifecycle and
event plumbing. The renderer reads and mutates view state (``tile_rects``,
``tile_textures``, ``placeholder_rects`` …) directly; it is a pure drawing
collaborator with no state of its own beyond a back-reference to the view.

All methods touch the live GL context, so they carry ``# pragma: no cover``
— they only run inside ``paintGL`` under a real context, which the headless
CI cannot exercise.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from OpenGL.GL import (
    GL_BLEND,
    GL_LINE_LOOP,
    GL_LINES,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_QUADS,
    GL_SRC_ALPHA,
    GL_TEXTURE_2D,
    GL_TRIANGLE_FAN,
    GL_UNPACK_ALIGNMENT,
    glBegin,
    glBlendFunc,
    glColor4f,
    glDisable,
    glEnable,
    glEnd,
    glLineWidth,
    glLoadIdentity,
    glPixelStorei,
    glVertex2f,
)

import time

from Imervue.gpu_image_view.texture_upload import prepare_rgba, upload_rgba_texture
from Imervue.gpu_image_view.tile_focus import focus_ring_active
from Imervue.gpu_image_view.tile_textures import UploadBudget
from Imervue.gpu_image_view.tile_viewport import base_tile_size, viewport_for
from Imervue.gpu_image_view.view_animator import THUMB_FADE_MS, fade_opacity
from Imervue.system.themes import active_colours, rgb_floats

if TYPE_CHECKING:  # pragma: no cover - typing only
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView
    from Imervue.gpu_image_view.tile_viewport import TileViewport

# Default layout base when no thumbnail size and no cache sample exist.
# Selection-marker geometry (blue check circle in the tile corner).
_MARKER_CIRCLE_RADIUS = 9
_MARKER_CIRCLE_SEGMENTS = 32
_TWO_PI = 2.0 * 3.1415926
_FOCUS_BORDER_WIDTH = 3


def _paint_colour(role: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """A theme colour as OpenGL floats.

    ``accent`` marks the selection and ``focus`` (the warm one) the keyboard
    cursor, so the two stay apart on a tile that is both.
    """
    return (*rgb_floats(getattr(active_colours(), role)), alpha)


class TileGridRenderer:  # pragma: no cover - GL drawing path
    """Draw the thumbnail wall and its selection overlays."""

    def __init__(self, view: GPUImageView) -> None:
        self._view = view

    # -- layout -------------------------------------------------------

    def base_size(self) -> float:
        return base_tile_size(self._view)

    # -- per-tile draw ------------------------------------------------

    def _draw_placeholder(self, x0: float, y0: float,
                          scaled_tile: float, vw: int, vh: int) -> bool:
        x1, y1 = x0 + scaled_tile, y0 + scaled_tile
        if x1 <= 0 or x0 >= vw or y1 <= 0 or y0 >= vh:
            return False
        renderer = self._view.renderer
        renderer.draw_colored_rect((x0, y0, x1, y1), _paint_colour("surface"), filled=True)
        self._view.placeholder_rects.append((x0, y0, x1, y1))
        return True

    def _draw_single(self, i: int, path: str, viewport: TileViewport, vw: int, vh: int) -> None:
        view = self._view
        scaled_tile = viewport.box
        x0, y0 = viewport.origin(i)
        # 存在檢查不在這裡做 I/O — offline_paths 由背景掃描與 worker 錯誤
        # 回報維護（tile_loader），paint 路徑只查記憶體中的 set。
        if path in view.offline_paths:
            if self._draw_placeholder(x0, y0, scaled_tile, vw, vh):
                view.missing_tile_rects.append((x0, y0, x0 + scaled_tile, y0 + scaled_tile, path))
            return
        if path in getattr(view, "tile_errors", {}):
            if self._draw_placeholder(x0, y0, scaled_tile, vw, vh):
                view.error_tile_rects.append((x0, y0, x0 + scaled_tile, y0 + scaled_tile, path))
            return
        if path not in view.tile_cache:
            self._draw_placeholder(x0, y0, scaled_tile, vw, vh)
            return
        img_data = view.tile_cache[path]
        box_x, box_y = x0, y0
        x0, y0, x1, y1 = viewport.image_rect(i, img_data.shape)
        if x1 <= 0 or x0 >= vw or y1 <= 0 or y0 >= vh:
            return
        view.tile_rects.append((x0, y0, x1, y1, path))
        budget = getattr(self, "_upload_budget", None)
        if (budget is not None and path not in view.tile_textures
                and not budget.allow(getattr(img_data, "nbytes", 0))):
            self._draw_placeholder(box_x, box_y, scaled_tile, vw, vh)
            return
        if not view._ensure_tile_texture(path, img_data):
            return
        view.renderer.draw_textured_quad(
            x0, y0, x1, y1, view.tile_textures[path], self._tile_alpha(path))

    def _tile_alpha(self, path: str) -> float:
        """Fade-in opacity for a tile based on how long ago it arrived.

        Tiles without a recorded arrival time (already present) draw fully
        opaque; freshly loaded tiles ramp up over ``THUMB_FADE_MS``.
        """
        start = self._view._tile_load_times.get(path)
        if start is None:
            return 1.0
        return fade_opacity((time.monotonic() - start) * 1000, THUMB_FADE_MS)

    # -- overlays -----------------------------------------------------

    def _draw_grid_borders(self) -> None:
        view = self._view
        if not view.tile_rects:
            return
        glDisable(GL_TEXTURE_2D)
        glLineWidth(1)
        edge = _paint_colour("border")
        for x0, y0, x1, y1, _path in view.tile_rects:
            view.renderer.draw_colored_rect((x0, y0, x1, y1), edge, filled=False)
        glEnable(GL_TEXTURE_2D)

    def _draw_selection_marker(self, x0, y0, x1, y1) -> None:
        # 主色粗邊框
        glColor4f(*_paint_colour("accent"))
        glBegin(GL_LINE_LOOP)
        for (vx, vy) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            glVertex2f(vx, vy)
        glEnd()
        # 右上主色圓 + 勾
        cx, cy = x1 - 12, y0 + 12
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(_MARKER_CIRCLE_SEGMENTS + 1):
            angle = i * _TWO_PI / _MARKER_CIRCLE_SEGMENTS
            glVertex2f(cx + _MARKER_CIRCLE_RADIUS * np.cos(angle),
                       cy + _MARKER_CIRCLE_RADIUS * np.sin(angle))
        glEnd()
        glColor4f(*_paint_colour("accent_text"))
        glLineWidth(2.5)
        glBegin(GL_LINES)
        glVertex2f(cx - 4, cy)
        glVertex2f(cx - 1, cy + 3)
        glVertex2f(cx - 1, cy + 3)
        glVertex2f(cx + 5, cy - 4)
        glEnd()
        glLineWidth(4)

    def _draw_selection_overlay(self) -> None:
        view = self._view
        if not view.tile_selection_mode:
            return
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glLineWidth(4)
        for x0, y0, x1, y1, path in view.tile_rects:
            if path in view.selected_tiles:
                self._draw_selection_marker(x0, y0, x1, y1)
        glDisable(GL_BLEND)
        glEnable(GL_TEXTURE_2D)
        glColor4f(1, 1, 1, 1)
        glLineWidth(1)

    def _draw_focus_marker(self, viewport: TileViewport, vw: int, vh: int) -> None:
        view = self._view
        idx = view.focused_tile_index
        if not focus_ring_active(getattr(view, "focus_ring_visible", False),
                                 idx, len(view.model.images)):
            return
        x0, y0 = viewport.origin(idx)
        x1, y1 = x0 + viewport.box, y0 + viewport.box
        if x1 < 0 or x0 > vw or y1 < 0 or y0 > vh:
            return
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glLineWidth(_FOCUS_BORDER_WIDTH)
        glColor4f(*_paint_colour("focus"))
        glBegin(GL_LINE_LOOP)
        for (vx, vy) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            glVertex2f(vx, vy)
        glEnd()
        glDisable(GL_BLEND)
        glEnable(GL_TEXTURE_2D)
        glColor4f(1, 1, 1, 1)
        glLineWidth(1)

    def _draw_drag_rect(self) -> None:
        view = self._view
        if not (view._drag_selecting and view._drag_start_pos is not None
                and view._drag_end_pos is not None):
            return
        x0, y0 = view._drag_start_pos.x(), view._drag_start_pos.y()
        x1, y1 = view._drag_end_pos.x(), view._drag_end_pos.y()
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)
        corners = ((left, top), (right, top), (right, bottom), (left, bottom))
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        # 淡主色填充
        glColor4f(*_paint_colour("accent", 0.12))
        glBegin(GL_QUADS)
        for (vx, vy) in corners:
            glVertex2f(vx, vy)
        glEnd()
        # 主色粗框
        glColor4f(*_paint_colour("accent"))
        glLineWidth(3)
        glBegin(GL_LINE_LOOP)
        for (vx, vy) in corners:
            glVertex2f(vx, vy)
        glEnd()
        glDisable(GL_BLEND)
        glEnable(GL_TEXTURE_2D)
        glColor4f(1, 1, 1, 1)

    # -- entry point --------------------------------------------------

    def paint(self) -> None:
        """Draw only viewport candidates with shared frame geometry."""
        view = self._view
        viewport = viewport_for(view)
        view._frame_tile_viewport = viewport
        try:
            self._paint_viewport(viewport)
        finally:
            view._frame_tile_viewport = None

    def _paint_viewport(self, viewport) -> None:
        view = self._view
        glLoadIdentity()
        # 預先淘汰超出 VRAM 上限的紋理（不在逐 tile 迴圈中做）
        view._evict_tile_textures_if_needed()

        images = view.model.images
        view._tile_draw_scale = viewport.draw_scale
        view.tile_rects = []
        # Placeholders for tiles whose thumbnail hasn't arrived yet — rendered
        # as dark squares so the grid layout is visible immediately. Stored in
        # screen coords; consumed by the overlay painter.
        view.placeholder_rects = []
        view.error_tile_rects = []
        view.missing_tile_rects = []

        # 在迴圈外設定一次 GL 狀態，避免每張 tile 都重複呼叫
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        vw, vh = view.width(), view.height()
        self._upload_budget = UploadBudget()
        for i in viewport.indices():
            self._draw_single(i, images[i], viewport, vw, vh)
        if self._upload_budget.deferred:
            view.update()       # the tiles over this frame's budget upload next frame

        self._draw_grid_borders()
        self._draw_selection_overlay()
        self._draw_focus_marker(viewport, vw, vh)
        self._draw_drag_rect()
        if getattr(view, "_tile_queue", None) is not None:
            from Imervue.gpu_image_view.tile_loader import pump_thumbnail_workers
            pump_thumbnail_workers(
                view, allow_lookahead=not self._upload_budget.deferred, painting=True)


def upload_minimap_texture(thumb) -> int:  # pragma: no cover - GL upload path
    """Upload a deep-zoom thumbnail as the minimap texture (no edge clamp)."""
    return upload_rgba_texture(prepare_rgba(thumb), clamp_to_edge=False)
