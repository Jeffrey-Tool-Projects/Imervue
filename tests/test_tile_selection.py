"""Ctrl+click, Shift+click and select-all on the thumbnail wall."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gpu_image_view.tile_selection import click_selection, select_range

IMAGES = ["a", "b", "c", "d", "e"]


@pytest.mark.parametrize(("anchor", "target", "expected"), [
    ("b", "d", ["b", "c", "d"]),
    ("d", "b", ["b", "c", "d"]),
    (None, "c", ["c"]),
    ("gone", "c", ["c"]),
    ("a", "missing", []),
])
def test_select_range(anchor, target, expected):
    assert select_range(IMAGES, anchor, target) == expected


def test_ctrl_click_toggles_and_moves_the_anchor():
    selected, anchor = click_selection(set(), IMAGES, "b", ctrl=True, shift=False, anchor=None)
    assert (selected, anchor) == ({"b"}, "b")
    selected, anchor = click_selection(selected, IMAGES, "b", ctrl=True, shift=False, anchor=anchor)
    assert selected == set()


def test_shift_click_selects_the_run_and_keeps_the_anchor():
    selected, anchor = click_selection({"e"}, IMAGES, "d", ctrl=False, shift=True, anchor="b")
    assert (selected, anchor) == ({"b", "c", "d"}, "b")


def test_ctrl_shift_click_adds_the_run():
    selected, _ = click_selection({"e"}, IMAGES, "c", ctrl=True, shift=True, anchor="a")
    assert selected == {"a", "b", "c", "e"}


def _wall(selected=(), hover=None):
    view = SimpleNamespace(
        tile_grid_mode=True, deep_zoom=None, tile_selection_mode=bool(selected),
        selected_tiles=set(selected), model=SimpleNamespace(images=list(IMAGES)),
        _hover_last_path=hover, focus_ring_visible=False, current_index=0,
        updated=0)
    view.update = lambda: setattr(view, "updated", view.updated + 1)
    return view


def test_ctrl_a_selects_every_image():
    from Imervue.gpu_image_view.key_action_dispatcher import KeyActionDispatcher
    view = _wall()
    KeyActionDispatcher(view)._select_all_tiles()  # noqa: SLF001
    assert view.selected_tiles == set(IMAGES) and view.tile_selection_mode


def test_ctrl_space_toggles_the_hovered_tile():
    from Imervue.gpu_image_view.input_controller import InputController
    from Imervue.gpu_image_view.key_action_dispatcher import KeyActionDispatcher
    view = _wall(selected={"a"}, hover="c")
    view._input = InputController.__new__(InputController)
    view._input._view = view
    KeyActionDispatcher(view)._toggle_focused_selection()  # noqa: SLF001
    assert view.selected_tiles == {"a", "c"}


def test_delete_on_the_wall_takes_the_hovered_tile(monkeypatch):
    """Delete on the wall did nothing outside selection mode."""
    from Imervue.gpu_image_view import key_action_dispatcher as mod
    deleted: list = []
    monkeypatch.setattr(mod, "delete_selected_tiles", lambda v: deleted.append(set(v.selected_tiles)))
    view = _wall(hover="d")
    mod.KeyActionDispatcher(view)._delete_current()  # noqa: SLF001
    assert deleted == [{"d"}]


def test_right_click_on_a_tile_targets_it():
    """Show in Explorer, Copy Path and Export were missing from a tile's menu."""
    from Imervue.menu.right_click_current import _current_image_path
    view = _wall(hover="b")
    view._deep_zoom_error = None
    assert _current_image_path(view) == "b"
    view.selected_tiles = {"a", "c"}
    assert _current_image_path(view) is None


def test_status_bar_counts_the_selection():
    from Imervue.gpu_image_view.status_info import _update_no_image
    shown = {}
    window = SimpleNamespace(update_status_info=lambda **kw: shown.update(kw),
                             clear_status_info=lambda: None)
    _update_no_image(_wall(selected={"a", "b"}), window, IMAGES, 0)
    assert shown["index"] == "2 selected / 5"
    _update_no_image(_wall(), window, IMAGES, 0)
    assert shown["index"] == "— / 5"


def test_esc_leaves_theater_mode_first():
    """The menu bar is hidden in theater mode; Esc did nothing there."""
    from Imervue.gpu_image_view.key_input_handler import KeyInputHandler
    toggled: list = []
    window = SimpleNamespace(isFullScreen=lambda: False, is_theater_mode=lambda: True,
                             toggle_theater_mode=lambda: toggled.append(True))
    view = _wall(selected={"a"})
    view.main_window = window
    view._slideshow = None
    handler = KeyInputHandler.__new__(KeyInputHandler)
    handler._view = view
    assert handler._handle_escape() is True
    assert toggled == [True] and view.selected_tiles == {"a"}


def test_alt_up_opens_the_parent_folder(tmp_path):
    from Imervue.gui.main_window_navigation import MainWindowNavigationMixin
    child = tmp_path / "child"
    child.mkdir()
    opened: list = []
    window = SimpleNamespace(breadcrumb=SimpleNamespace(current_path=lambda: str(child)),
                             navigate_to_path=opened.append)
    assert MainWindowNavigationMixin.open_parent_folder(window) is True
    assert opened == [str(tmp_path)]
    window.breadcrumb = SimpleNamespace(current_path=lambda: "")
    assert MainWindowNavigationMixin.open_parent_folder(window) is False


@pytest.mark.parametrize(("current", "larger", "expected"), [
    (256, True, 512), (256, False, 128), (128, False, 128), (1024, True, None),
    (None, True, None), (None, False, 1024), (300, True, 1024),
])
def test_ctrl_wheel_steps_the_thumbnail_size(current, larger, expected):
    from Imervue.gpu_image_view.tile_layout import step_thumbnail_size
    assert step_thumbnail_size(current, larger=larger) == expected


def test_ctrl_wheel_on_the_wall_resizes_instead_of_scrolling():
    from PySide6.QtCore import QPoint, Qt

    from Imervue.gpu_image_view.view_mouse import ViewMouseMixin
    sizes: list = []
    view = SimpleNamespace(tile_grid_mode=True, thumbnail_size=256, grid_offset_y=0,
                           main_window=SimpleNamespace(change_tile_size=sizes.append))
    event = SimpleNamespace(angleDelta=lambda: QPoint(0, 120),
                            modifiers=lambda: Qt.KeyboardModifier.ControlModifier)
    ViewMouseMixin.wheelEvent(view, event)
    assert sizes == [512] and view.grid_offset_y == 0


@pytest.mark.parametrize(("shown", "title"), [
    ("C:/photos/beach.jpg", "beach.jpg — Imervue"), ("C:/photos", "photos — Imervue"),
    ("", "Imervue"),
])
def test_the_window_title_names_what_is_open(shown, title):
    from Imervue.gpu_image_view.status_info import window_title
    assert window_title(shown) == title
