"""Keyboard review through the real dispatchers, without a GL context or a library."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QItemSelectionModel, Qt

from Imervue.gpu_image_view import key_action_dispatcher
from Imervue.gpu_image_view.cull_actions import apply_cull_state
from Imervue.gpu_image_view.key_input_handler import KeyInputHandler
from Imervue.gpu_image_view.review_advance import advance_enabled, mark_applied
from Imervue.gui import shortcut_settings_dialog as shortcuts
from Imervue.gui.image_list_view import ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.library import image_index
from Imervue.user_settings.user_setting_dict import user_setting_dict
from tests.test_image_list_view import _click, _press
from tests.test_key_input_handler import _key_event, _view

_ADVANCE = "advance_after_mark"
_RATINGS = "image_ratings"
_SHIFT = Qt.KeyboardModifier.ShiftModifier


@pytest.mark.parametrize("stars", range(7))
def test_only_an_assigned_one_to_five_star_rating_qualifies(stars):
    user_setting_dict[_ADVANCE] = True
    user_setting_dict[_RATINGS] = {"photo": stars}
    action = f"rate_{stars}"
    assert advance_enabled(action) is (1 <= stars <= 5)
    assert mark_applied(action, "photo") is (1 <= stars <= 5)
    assert not mark_applied(action, "unrated")


@pytest.fixture
def review(qapp, monkeypatch):
    user_setting_dict.update(advance_after_mark=True, navigation_auto_loop=True,
                             image_ratings={}, image_favorites=[])
    flags = {}
    monkeypatch.setattr(image_index, "set_cull_state", flags.__setitem__)
    monkeypatch.setattr(shortcuts, "shortcut_manager", shortcuts.ShortcutManager())
    return flags


class _IndexedOnly(list):
    def _reject_scan(self, *_args):
        raise AssertionError("A review key must not walk the whole folder")

    __contains__ = index = __iter__ = _reject_scan


def _viewer(wall):
    paths = _IndexedOnly(["z.jpg", "a.jpg", "f.jpg", "d.jpg"])
    view = _view(images=paths, tile_grid_mode=wall, focused_tile_index=0,
                 focus_ring_visible=wall, _hover_last_path=paths[-1],
                 deep_zoom=None if wall else object(), _deep_zoom_path=None if wall else paths[0],
                 undo_manager=SimpleNamespace(redo=lambda: None),
                 _paste_image_from_clipboard=lambda: None, jump_to_random_image=lambda: None,
                 _fit_window_with_toast=lambda: None, _update_status_info=lambda: None)
    view.width = lambda: 375
    view.height = lambda: 155
    view._key_dispatch = key_action_dispatcher.KeyActionDispatcher(view)
    view._apply_cull_state = lambda state: apply_cull_state(view, state)
    view.opens = []

    def load(path):
        view.opens.append(path)
        view._deep_zoom_path = path

    view.load_deep_zoom_image = load
    return view


@pytest.mark.parametrize("wall", [True, False])
def test_keyboard_review_advances_once_in_view_order_and_stops_at_the_end(review, wall):
    view = _viewer(wall)
    paths = view.model.images
    handler = KeyInputHandler(view)
    shortcuts.shortcut_manager.set_key("cull_pick", Qt.Key.Key_F1.value, 0)
    handler.handle(_key_event(Qt.Key.Key_1))
    handler.handle(_key_event(Qt.Key.Key_F1))
    handler.handle(_key_event(Qt.Key.Key_F1, repeat=True))
    handler.handle(_key_event(Qt.Key.Key_X, _SHIFT))
    handler.handle(_key_event(Qt.Key.Key_5))
    assert user_setting_dict[_RATINGS] == {paths[0]: 1, paths[3]: 5}
    assert review == {paths[1]: "pick", paths[2]: "reject"}
    if wall:
        assert view.focused_tile_index == 3 and view.focus_ring_visible
        assert view.grid_offset_y < 0 and not view.opens
    else:
        assert view.current_index == 3
        assert view.opens == paths[1:]


@pytest.mark.parametrize("wall", [True, False])
@pytest.mark.parametrize("setting", [None, False])
def test_review_is_off_by_default_and_can_be_disabled(review, wall, setting):
    if setting is None:
        user_setting_dict.pop(_ADVANCE)
    else:
        user_setting_dict[_ADVANCE] = setting
    view = _viewer(wall)
    handler = KeyInputHandler(view)
    handler.handle(_key_event(Qt.Key.Key_4))
    handler.handle(_key_event(Qt.Key.Key_P))
    assert user_setting_dict[_RATINGS] == {view.model.images[0]: 4}
    assert review == {view.model.images[0]: "pick"}
    assert view.focused_tile_index == view.current_index == 0 and not view.opens


@pytest.mark.parametrize("wall", [True, False])
def test_clearing_rating_other_marks_and_non_keyboard_actions_stay_put(review, wall):
    view = _viewer(wall)
    path = view.model.images[0]
    view._key_dispatch.dispatch("rate_3")
    handler = KeyInputHandler(view)
    for key in (Qt.Key.Key_3, Qt.Key.Key_U, Qt.Key.Key_F2, Qt.Key.Key_0):
        handler.handle(_key_event(key))
    assert user_setting_dict[_RATINGS] == {}
    assert review == {path: "unflagged"}
    assert user_setting_dict["image_favorites"] == [path]
    assert view.applied_labels == ["yellow"]
    assert view.focused_tile_index == view.current_index == 0 and not view.opens


@pytest.mark.parametrize("selected", [None, set(), {"z.jpg"}, {"z.jpg", "a.jpg"}])
def test_hover_or_tile_selection_marks_without_moving(review, selected):
    view = _viewer(True)
    view.tile_selection_mode = selected is not None
    view.selected_tiles = selected or set()
    view.focus_ring_visible = selected is not None
    KeyInputHandler(view).handle(_key_event(Qt.Key.Key_P))
    expected = selected or {view.model.images[0] if view.focus_ring_visible else view._hover_last_path}
    assert review == dict.fromkeys(expected, "pick")
    assert view.focused_tile_index == 0


def test_claimed_shortcut_does_not_mark_or_advance(review):
    view = _viewer(False)
    view.main_window.plugin_manager = SimpleNamespace(dispatch_key_press=lambda *args: True)
    KeyInputHandler(view).handle(_key_event(Qt.Key.Key_P))
    assert not review and not view.opens


@pytest.mark.parametrize("shown", [None, "old.jpg"])
def test_a_missing_frame_or_a_stale_path_does_not_mark_the_wrong_photo(review, shown):
    view = _viewer(False)
    if shown is None:
        view.deep_zoom = None
        view._deep_zoom_loading = view._deep_zoom_path
    else:
        view._deep_zoom_path = shown
    handler = KeyInputHandler(view)
    handler.handle(_key_event(Qt.Key.Key_4))
    handler.handle(_key_event(Qt.Key.Key_P))
    assert not review and not user_setting_dict[_RATINGS] and not view.opens


@pytest.mark.parametrize("enabled", [False, True])
def test_wall_pick_then_delete_ignores_retained_deep_zoom(review, enabled, monkeypatch):
    user_setting_dict[_ADVANCE] = enabled
    view = _viewer(True)
    view.current_index = 2
    view.deep_zoom = object()
    view._deep_zoom_path = view.model.images[2]
    deleted = []
    monkeypatch.setattr(key_action_dispatcher, "delete_current_image",
                        lambda v: deleted.append(v.model.images[v.current_index]))
    monkeypatch.setattr(key_action_dispatcher, "delete_selected_tiles",
                        lambda v: deleted.extend(v.selected_tiles))
    handler = KeyInputHandler(view)
    handler.handle(_key_event(Qt.Key.Key_P))
    assert review == {view.model.images[0]: "pick"}
    assert view.focused_tile_index == (1 if enabled else 0)
    handler.handle(_key_event(Qt.Key.Key_Delete))
    assert deleted == ["a.jpg" if enabled else "z.jpg"]

    deleted.clear()
    view.selected_tiles.clear()
    view.focus_ring_visible = False
    view._hover_last_path = None
    handler.handle(_key_event(Qt.Key.Key_Delete))
    assert not deleted


def test_a_visible_progressive_preview_can_be_marked(review):
    view = _viewer(False)
    view._deep_zoom_loading = view._deep_zoom_path
    KeyInputHandler(view).handle(_key_event(Qt.Key.Key_2))
    assert user_setting_dict[_RATINGS] == {view.model.images[0]: 2}
    assert view.opens == [view.model.images[1]]


def test_a_second_press_during_a_load_does_not_mark_the_incoming_image(review):
    view = _viewer(False)

    def load(path):
        view._deep_zoom_path = view._deep_zoom_loading = path
        view.deep_zoom = None

    view.load_deep_zoom_image = load
    handler = KeyInputHandler(view)
    handler.handle(_key_event(Qt.Key.Key_P))
    handler.handle(_key_event(Qt.Key.Key_5))
    assert view.current_index == 1 and not user_setting_dict[_RATINGS]
    view.deep_zoom = object()
    handler.handle(_key_event(Qt.Key.Key_5))
    assert view.current_index == 2 and user_setting_dict[_RATINGS] == {view.model.images[1]: 5}


@pytest.mark.parametrize("wall", [True, False])
@pytest.mark.parametrize("count", [0, 1])
def test_empty_and_single_photo_views_have_no_next_item(review, wall, count):
    view = _viewer(wall)
    view.model.images = view.model.images[:count]
    view._hover_last_path = None
    KeyInputHandler(view).handle(_key_event(Qt.Key.Key_P))
    assert review == ({"z.jpg": "pick"} if count else {})
    assert view.focused_tile_index == view.current_index == 0 and not view.opens


@pytest.mark.parametrize("wall", [True, False])
def test_a_reordered_folder_during_dispatch_cannot_jump_to_a_different_neighbor(review, wall):
    view = _viewer(wall)
    view.update = lambda: view.model.images.reverse()
    KeyInputHandler(view).handle(_key_event(Qt.Key.Key_P))
    assert review == {"z.jpg": "pick"}
    assert not view.opens and view.focused_tile_index == 0


@pytest.fixture
def table(review, tmp_path):
    window = MainWindowBrowseMixin()
    window.viewer = _viewer(True)
    view = ImageListView(window)
    window.image_list_view = view
    paths = [str(tmp_path / f"image{i}.jpg") for i in (4, 1, 10, 2)]
    window.viewer.model.images = _IndexedOnly(paths)
    view.set_paths(paths)
    try:
        yield view
    finally:
        view.deleteLater()


def _select(view, row):
    index = view.model().index(row, view.model().COL_NAME)
    flags = QItemSelectionModel.SelectionFlag
    view.selectionModel().setCurrentIndex(index, flags.ClearAndSelect | flags.Rows)


@pytest.mark.parametrize("order", [Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder])
def test_list_review_follows_the_sorted_rows_and_keeps_the_current_column(table, review, order):
    model = table.model()
    table.sortByColumn(model.COL_NAME, order)
    _select(table, 0)
    paths = [model.path_at(row) for row in range(model.rowCount())]
    shortcuts.shortcut_manager.set_key("rate_4", Qt.Key.Key_F2.value, 0)
    _press(table, Qt.Key.Key_F2)
    _press(table, Qt.Key.Key_F2, repeat=True)
    assert table.selected_paths() == paths[1:2]
    _press(table, Qt.Key.Key_P)
    _press(table, Qt.Key.Key_X, _SHIFT)
    _press(table, Qt.Key.Key_5)
    assert table.currentIndex() == model.index(3, model.COL_NAME)
    assert table.selected_paths() == paths[-1:]
    assert user_setting_dict[_RATINGS] == {paths[0]: 4, paths[-1]: 5}
    assert review == {paths[1]: "pick", paths[2]: "reject"}


def test_list_rating_clear_other_marks_clicks_and_multi_selection_do_not_advance(table, review):
    _select(table, 0)
    model = table.model()
    first = model.path_at(0)
    user_setting_dict[_RATINGS] = {first: 2}
    for key in (Qt.Key.Key_2, Qt.Key.Key_0, Qt.Key.Key_U, Qt.Key.Key_F3):
        _press(table, key)
    assert not user_setting_dict[_RATINGS]
    assert table.selected_paths() == [first]
    _click(table, model.index(0, model.COL_RATING))
    assert user_setting_dict[_RATINGS] == {first: 3}
    assert table.selected_paths() == [first]
    flags = QItemSelectionModel.SelectionFlag
    table.selectionModel().select(model.index(2, 0), flags.Select | flags.Rows)
    _press(table, Qt.Key.Key_P)
    assert set(table.selected_paths()) == {first, model.path_at(2)}
    assert review == {first: "pick", model.path_at(2): "pick"}


def test_list_rebuild_during_a_mark_does_not_override_the_new_selection(table, review):
    _select(table, 0)
    paths = [table.model().path_at(row) for row in range(3)]

    def rebuild(action, selected):
        table.set_paths(paths)
        _select(table, 0)

    table._main_window.mark_list_selection = rebuild
    _press(table, Qt.Key.Key_P)
    assert table.selected_paths() == paths[:1]


def test_list_advance_reveals_the_next_visible_row_in_a_filtered_subset(table, review):
    model = table.model()
    paths = [model.path_at(i) for i in (2, 0, 3)]
    table.setUpdatesEnabled(False)
    table.set_paths(paths)
    table.setRowHidden(1, True)
    table.resize(750, 86)
    table.show()
    _select(table, 0)
    _press(table, Qt.Key.Key_P)
    assert review == {paths[0]: "pick"}
    assert table.selected_paths() == paths[2:]
    assert table.visualRect(table.currentIndex()).intersects(table.viewport().rect())


def test_unchecked_list_review_keeps_the_selection(table, review):
    user_setting_dict.pop(_ADVANCE)
    _select(table, 1)
    selected = table.selected_paths()
    _press(table, Qt.Key.Key_P)
    assert review == {selected[0]: "pick"} and table.selected_paths() == selected
