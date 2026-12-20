"""Deep zoom: a left-drag pans, Ctrl+drag frames a zoom region, a touchpad scroll pans."""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, Qt

from Imervue.gpu_image_view.view_mouse import ViewMouseMixin, left_drag_zooms, wheel_pans

NONE = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def test_left_drag_zooms_only_with_ctrl():
    assert not left_drag_zooms(NONE)
    assert left_drag_zooms(CTRL)


def test_a_touchpad_scroll_pans_and_a_mouse_wheel_zooms():
    assert wheel_pans(0, 12, NONE)
    assert not wheel_pans(0, 0, NONE)       # mouse wheel: no pixel delta
    assert not wheel_pans(0, 12, CTRL)      # Ctrl+scroll zooms


class _Event:
    def __init__(self, button, modifiers=NONE):
        self._button, self._modifiers = button, modifiers

    def button(self):
        return self._button

    def modifiers(self):
        return self._modifiers

    def position(self):
        return QPointF(50, 60)

    def globalPosition(self):  # noqa: N802 - Qt name
        return QPointF(0, 0)


def _deep_zoom_view():
    calls: list = []
    view = SimpleNamespace(
        last_pos=None, deep_zoom=object(), tile_grid_mode=False, _middle_dragging=False,
        _zoom_ease=SimpleNamespace(stop=lambda: None),
        _pan_momentum=SimpleNamespace(stop=lambda: None),
        _cancel_hover_preview=lambda: None,
        _browse=SimpleNamespace(handle_deep_zoom_press=lambda _pos: False),
        _input=SimpleNamespace(begin_zoom_band=lambda pos: calls.append("band"),
                               start_pan_momentum=lambda: calls.append("momentum")),
        setCursor=lambda cursor: calls.append(("cursor", cursor)),
        unsetCursor=lambda: calls.append("unset"))
    view._begin_pan_drag = lambda button: ViewMouseMixin._begin_pan_drag(view, button)
    return view, calls


def test_a_plain_left_drag_pans_and_its_release_ends_the_pan():
    """Panning needed a middle button; the left drag drew a zoom band."""
    view, calls = _deep_zoom_view()
    ViewMouseMixin.mousePressEvent(view, _Event(Qt.MouseButton.LeftButton))
    assert view._middle_dragging and "band" not in calls
    assert ("cursor", Qt.CursorShape.ClosedHandCursor) in calls
    assert view._pan_drag_button == Qt.MouseButton.LeftButton
    ViewMouseMixin.mouseReleaseEvent(view, _Event(Qt.MouseButton.LeftButton))
    assert not view._middle_dragging and "momentum" in calls and "unset" in calls


def test_ctrl_left_drag_still_frames_a_zoom_region():
    view, calls = _deep_zoom_view()
    ViewMouseMixin.mousePressEvent(view, _Event(Qt.MouseButton.LeftButton, CTRL))
    assert calls == ["band"] and not view._middle_dragging


def test_a_touchpad_scroll_in_deep_zoom_pans():
    panned: list = []
    view = SimpleNamespace(tile_grid_mode=False, deep_zoom=object(), _loupe_enabled=False,
                           _reading_mode=False,
                           _input=SimpleNamespace(handle_middle_drag=panned.append,
                                                  handle_deep_zoom_wheel=lambda *_a: panned.append("zoom")))
    event = SimpleNamespace(angleDelta=lambda: QPoint(0, 30), pixelDelta=lambda: QPoint(4, 9),
                            modifiers=lambda: NONE)
    ViewMouseMixin.wheelEvent(view, event)
    assert panned == [QPoint(4, 9)]


def test_the_keyboard_menu_opens_over_the_focused_tile():
    from Imervue.gpu_image_view.view_mouse import keyboard_menu_point
    view = SimpleNamespace(model=SimpleNamespace(images=["a", "b"]), tile_grid_mode=True,
                           focused_tile_index=1, focus_ring_visible=True,
                           tile_rects=[(0, 0, 10, 10, "a"), (20, 0, 40, 30, "b")],
                           width=lambda: 400, height=lambda: 300)
    point = keyboard_menu_point(view)
    assert (point.x(), point.y()) == (30, 15)
    view.focus_ring_visible = False
    point = keyboard_menu_point(view)
    assert (point.x(), point.y()) == (200, 150)


def test_a_mouse_context_event_is_left_to_the_press_handler():
    """A right press already opened the menu; the context event must not open a second one."""
    from PySide6.QtGui import QContextMenuEvent
    opened: list = []
    event = SimpleNamespace(reason=lambda: QContextMenuEvent.Reason.Mouse,
                            ignore=lambda: opened.append("ignored"))
    ViewMouseMixin.contextMenuEvent(SimpleNamespace(), event)
    assert opened == ["ignored"]
