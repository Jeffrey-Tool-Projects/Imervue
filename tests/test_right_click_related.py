"""Related viewer commands follow the source bound to their own popup."""
from __future__ import annotations

from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QFileDialog, QMenu

from Imervue.gpu_image_view import tile_loader
from Imervue.gpu_image_view.view_browse_actions import ViewBrowseActionsMixin
from Imervue.library import staging_tray
from Imervue.menu import right_click_batch as batch, right_click_extra as extra
from Imervue.menu import right_click_library as library, right_click_maintenance as maintenance
from Imervue.menu import right_click_navigation as navigation, right_click_pages as pages
from Imervue.menu import right_click_recovery as recovery
from Imervue.menu.right_click_target import bind_menu_target
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.user_settings import bookmark


def _action(menu, key):
    return next(a for a in menu.actions() if a.text() == language_wrapper.language_word_dict[key])


@pytest.fixture
def wall(qapp, tmp_path, monkeypatch):
    a, b, c = (str(tmp_path / name) for name in ("a.png", "b.png", "c.png"))
    viewer = SimpleNamespace(
        tile_grid_mode=True, tile_selection_mode=True, selected_tiles=set(),
        model=SimpleNamespace(images=[a, b, c]), current_index=0,
        _input=SimpleNamespace(tile_at=lambda x, y: b), tile_rects=[],
        main_window=SimpleNamespace(language_wrapper=language_wrapper), update=Mock(),
        deep_zoom=True, _deep_zoom_path=a, _deep_zoom_error=(a, "old"),
        _load_generation=17, tile_errors={b: "missing"}, offline_paths={b},
        load_deep_zoom_image=Mock())
    viewer._toggle_bookmark = partial(ViewBrowseActionsMixin._toggle_bookmark, viewer)
    monkeypatch.setattr(bookmark, "is_bookmarked", lambda _: False)
    monkeypatch.setattr(bookmark, "add_bookmark", Mock())
    monkeypatch.setattr(library, "build_tag_submenu", Mock())
    monkeypatch.setattr(library, "build_album_submenu", Mock())
    monkeypatch.setattr(staging_tray, "add_many", Mock())
    monkeypatch.setattr(batch, "build_batch_tag_album_submenu", Mock())
    monkeypatch.setattr(batch, "batch_rotate", Mock())
    monkeypatch.setattr(batch, "open_batch_move", Mock())
    monkeypatch.setattr(extra, "_do_upscale_batch", Mock())
    monkeypatch.setattr(extra, "_do_batch_convert", Mock())
    monkeypatch.setattr(tile_loader, "_retry_thumbnail", Mock())
    menu = QMenu()
    try:
        yield viewer, menu, a, b, c
    finally:
        menu.deleteLater()


def test_bookmark_tag_and_info_follow_one_path_through_a_sort(wall, monkeypatch):
    from Imervue.image import info

    view, menu, _, b, _ = wall
    read = Mock(return_value={"filename": "b.png"})
    monkeypatch.setattr(info, "build_image_info", read)
    monkeypatch.setattr(library, "build_image_info", read, raising=False)
    bind_menu_target(view, menu, QPoint())
    library._bookmark_action(view, menu)
    library._tag_album_actions(view, menu)
    library.image_info_action(view, QPoint(), menu)
    view.model.images.reverse()
    _action(menu, "bookmark_add_current").trigger()
    bookmark.add_bookmark.assert_called_once_with(b)
    library.build_tag_submenu.assert_called_once_with(view, b, menu)
    library.build_album_submenu.assert_called_once_with(view, b, menu)
    read.assert_called_once_with(view, Path(b))


@pytest.mark.parametrize("kind", ["pointer", "empty", "selection"])
def test_staging_targets_original_order_without_a_wall_fallback(wall, kind):
    view, menu, a, b, c = wall
    if kind == "empty":
        view._input.tile_at = lambda *_: None
    elif kind == "selection":
        view.selected_tiles = {a, c}
    bind_menu_target(view, menu, QPoint())
    maintenance._staging_tray_actions(view, menu)
    tray = _action(menu, "staging_tray_title").menu()
    view.model.images.reverse()
    if kind == "empty":
        assert len(tray.actions()) == 1
        _action(tray, "staging_tray_open")
    else:
        _action(tray, "staging_tray_add_selected").trigger()
        staging_tray.add_many.assert_called_once_with([b] if kind == "pointer" else [a, c])


def test_relocate_loses_its_row_during_file_chooser(wall, monkeypatch):
    view, menu, a, b, c = wall
    view._hover_last_path = b
    bind_menu_target(view, menu, QPoint())
    recovery._relocate_missing_action(view, menu)

    def choose(*args):
        view.model.images.remove(b)
        return "replacement.png", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    _action(menu, "missing_relocate").trigger()
    assert view.model.images == [a, c] and view.current_index == 0
    assert view.tile_errors == {b: "missing"} and view.offline_paths == {b}
    view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("same", [True, False])
def test_retry_thumbnail_ignores_hidden_zoom_error(wall, same):
    view, menu, a, b, c = wall
    view._hover_tile_path = c
    view.tile_errors[c] = "older"
    error = view._deep_zoom_error = (b if same else a, "old")
    bind_menu_target(view, menu, QPoint())
    recovery._retry_load_action(view, menu)
    _action(menu, "image_retry_load").trigger()
    tile_loader._retry_thumbnail.assert_called_once_with(view, b, 17)
    assert view._deep_zoom_error == error and view.tile_errors == {c: "older"}
    view.load_deep_zoom_image.assert_not_called()


def test_wall_has_no_zoom_navigation_splitting_or_single_upscaler(wall):
    view, menu, *_ = wall
    bind_menu_target(view, menu, QPoint())
    navigation.switch_actions(view, menu)
    pages._split_pages_action(view, menu)
    extra._extra_tools_submenu(view, menu)
    tools = _action(menu, "extra_tools_menu").menu()
    assert len(menu.actions()) == 1
    assert language_wrapper.language_word_dict["upscale_quick"] not in {
        action.text() for action in tools.actions()}


@pytest.mark.parametrize("change", ["selection", "remove", "reorder"])
def test_batch_commands_check_the_original_selection(wall, change):
    view, menu, a, b, c = wall
    view.selected_tiles = {a, c}
    bind_menu_target(view, menu, QPoint())
    batch._batch_actions(view, menu)
    extra._extra_tools_submenu(view, menu)
    group = _action(menu, "right_click_batch").menu()
    if change == "selection":
        view.selected_tiles = {b, c}
    elif change == "remove":
        view.model.images.remove(a)
    else:
        view.model.images.reverse()
    _action(group, "batch_rotate_cw").trigger()
    _action(group, "batch_move_title").trigger()
    tools = _action(menu, "extra_tools_menu").menu()
    _action(tools, "upscale_batch").trigger()
    _action(tools, "batch_convert_title").trigger()
    if change == "reorder":
        batch.batch_rotate.assert_called_once_with(view, [a, c], 90)
        batch.open_batch_move.assert_called_once_with(view)
        extra._do_upscale_batch.assert_called_once_with(view)
        extra._do_batch_convert.assert_called_once_with(view)
    else:
        batch.batch_rotate.assert_not_called()
        batch.open_batch_move.assert_not_called()
        extra._do_upscale_batch.assert_not_called()
        extra._do_batch_convert.assert_not_called()
