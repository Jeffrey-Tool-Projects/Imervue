"""Mouse and wheel input of the viewer.

Wheel zoom (and Shift+wheel loupe magnification, grid scrolling, reading-mode
scrolling), press / drag / release for panning, selection and the minimap,
and double-click to toggle between the tile grid and deep zoom.
``GPUImageView`` mixes these methods in.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from Imervue.gpu_image_view.minimap import point_in_rect
from Imervue.menu.right_click_menu import right_click_context_menu


def left_drag_zooms(modifiers) -> bool:
    """Whether a left-drag in deep zoom frames a zoom region (Ctrl held) instead of panning."""
    return bool(modifiers & Qt.KeyboardModifier.ControlModifier)


def wheel_pans(pixel_dx: int, pixel_dy: int, modifiers) -> bool:
    """Whether a wheel event in deep zoom pans: a touchpad's pixel scroll without Ctrl.

    A mouse wheel reports no pixel delta and keeps zooming.
    """
    if modifiers & Qt.KeyboardModifier.ControlModifier:
        return False
    return bool(pixel_dx or pixel_dy)


def keyboard_menu_point(view):
    """Where a keyboard-opened context menu appears: the focused tile, else the view centre."""
    from PySide6.QtCore import QPoint, QPointF
    from Imervue.gpu_image_view.tile_focus import NO_FOCUS, focus_ring_active
    images = view.model.images
    focus = getattr(view, "focused_tile_index", NO_FOCUS)
    if (view.tile_grid_mode and focus_ring_active(getattr(view, "focus_ring_visible", False),
                                                  focus, len(images))):
        path = images[focus]
        for x0, y0, x1, y1, tile_path in view.tile_rects:
            if tile_path == path:
                return QPointF((x0 + x1) / 2, (y0 + y1) / 2)
    return QPointF(QPoint(view.width() // 2, view.height() // 2))


class ViewMouseMixin:
    """Mouse and wheel input of the viewer."""

    def wheelEvent(self, event):  # NOSONAR - Qt event override
        delta = event.angleDelta().y()
        if self.tile_grid_mode and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            # Ctrl+wheel resizes the thumbnails, as in file browsers.
            if delta:
                from Imervue.gpu_image_view.tile_layout import step_thumbnail_size
                new_size = step_thumbnail_size(self.thumbnail_size, larger=delta > 0)
                if new_size != self.thumbnail_size:
                    self.main_window.change_tile_size(new_size if new_size is not None else "None")
            return
        if self.tile_grid_mode:
            # 滾輪 → 上下捲動縮圖列表
            scroll_amount = delta / 2  # angleDelta 通常 ±120，/2 → ±60 px
            self.grid_offset_y += scroll_amount
            self._clamp_grid_scroll()
            self.update()
            return
        if (self.deep_zoom and self._loupe_enabled
                and event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            from Imervue.gpu_image_view.hud_geometry import (
                clamp_loupe_magnification,
            )
            self._loupe_magnification = clamp_loupe_magnification(
                self._loupe_magnification, delta)
            self.update()
            return
        if self.deep_zoom and self._reading_mode:
            self._browse.reading_wheel(delta)
            return
        if self.deep_zoom:
            pixels = event.pixelDelta()
            if wheel_pans(pixels.x(), pixels.y(), event.modifiers()):
                # A touchpad's two-finger scroll pans; Ctrl (or a pinch) zooms.
                self._input.handle_middle_drag(pixels)
                return
            self._input.handle_deep_zoom_wheel(event, delta)

    def _zoom_step(self, zoom_in: bool) -> None:
        """Keyboard zoom in/out — called by the key-action dispatcher.
        External contract, keep the name/signature stable."""
        self._input.zoom_step(zoom_in)

    def _fit_window_with_toast(self) -> None:
        """Fit-to-window + toast — called by the key-action dispatcher.
        External contract, keep the name/signature stable."""
        if self.deep_zoom:
            self._fit_to_window()
            self.update()
            self._toast("fit_window", "Fit to Window")

    def mousePressEvent(self, event):  # NOSONAR - Qt event override
        self.last_pos = event.position()
        self._cancel_hover_preview()
        # 任何按下都中止進行中的平滑動畫，使用者重新取得控制權。
        self._zoom_ease.stop()
        self._pan_momentum.stop()

        # ===== 中鍵拖動 =====
        if event.button() == Qt.MouseButton.MiddleButton:
            self._begin_pan_drag(Qt.MouseButton.MiddleButton)
            return

        # ===== 右鍵 → 顯示選單 =====
        if event.button() == Qt.MouseButton.RightButton:
            right_click_context_menu(
                main_gui=self,
                global_pos=event.globalPosition().toPoint(),
                local_pos=event.position()
            )
            return

        # ===== 左鍵 =====
        if event.button() == Qt.MouseButton.LeftButton:
            if self.tile_grid_mode:
                # 改用滑鼠操作 → 收起鍵盤焦點框
                self.focus_ring_visible = False
                self._drag_start_pos = event.position()
                self._drag_end_pos = event.position()
                self._drag_selecting = False  # 先不啟動，等拖動才算框選
            elif self.deep_zoom:
                if self._browse.handle_deep_zoom_press(event.position()):
                    return
                if left_drag_zooms(event.modifiers()):
                    # Ctrl+drag frames a region to zoom into.
                    self._input.begin_zoom_band(event.position())
                else:
                    # A plain drag pans: the rubber band used to take the left
                    # button, so panning needed a middle button (no touchpad has one).
                    self._begin_pan_drag(Qt.MouseButton.LeftButton)
            return

        super().mousePressEvent(event)

    def contextMenuEvent(self, event):  # NOSONAR - Qt event override
        """The Menu key and Shift+F10 open the same menu a right-click does.

        A right-click already opens it on press, so only the keyboard's request
        is handled here; the menu appears over the focused tile on the wall,
        else at the middle of the view.
        """
        from PySide6.QtGui import QContextMenuEvent
        if event.reason() != QContextMenuEvent.Reason.Keyboard:
            event.ignore()
            return
        local = keyboard_menu_point(self)
        right_click_context_menu(main_gui=self, global_pos=self.mapToGlobal(local.toPoint()),
                                 local_pos=local, keyboard=True)
        event.accept()

    def mouseDoubleClickEvent(self, event):  # NOSONAR - Qt event override
        # Deep zoom: double-click toggles fit ↔ 100% centred on the cursor,
        # except inside the minimap (which owns clicks for navigation).
        if (event.button() == Qt.MouseButton.LeftButton
                and self.deep_zoom and not self.tile_grid_mode):
            pos = event.position()
            rect = self._current_minimap_rect()
            if rect is None or not point_in_rect(pos.x(), pos.y(), rect):
                self._input.toggle_zoom_at(pos)
                return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):  # NOSONAR - Qt event override
        self._input.update_hover_state(event)

        if self.last_pos is None:
            self.last_pos = event.position()
            return

        delta = event.position() - self.last_pos
        self.last_pos = event.position()

        if self._middle_dragging:
            self._input.handle_middle_drag(delta)
            return

        if self._minimap_dragging:
            self._input.minimap_nav_to(event.position())
            return

        if self._zoom_band_active:
            self._input.update_zoom_band(event)
            return

        self._input.handle_left_drag_select(event)

    def _begin_pan_drag(self, button) -> None:
        """Start a drag that pans (grid or deep zoom) until *button* is released."""
        self._middle_dragging = True
        self._pan_drag_button = button
        self._last_pan_velocity = (0.0, 0.0)
        if self.deep_zoom:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, event):  # NOSONAR - Qt event override
        if self._middle_dragging and event.button() == getattr(
                self, "_pan_drag_button", Qt.MouseButton.MiddleButton):
            self._middle_dragging = False
            self.unsetCursor()
            self._input.start_pan_momentum()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._minimap_dragging:
            self._minimap_dragging = False
            return
        if (event.button() == Qt.MouseButton.LeftButton
                and self._zoom_band_active):
            self._input.finish_zoom_band(event.position())
            return
        if (
            self.tile_grid_mode
            and event.button() == Qt.MouseButton.LeftButton
            and self._input.handle_tile_release(event)
        ):
            return
        super().mouseReleaseEvent(event)
