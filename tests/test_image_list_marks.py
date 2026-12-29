"""Move marked photos in the active list order without changing review targets."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QItemSelectionModel, QPersistentModelIndex, Qt
from PySide6.QtTest import QTest

from Imervue.gui import shortcut_settings_dialog as shortcuts
from Imervue.gui.image_list_view import ImageListModel, ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.user_settings.user_setting_dict import user_setting_dict
from tests.test_image_list_view import _browse_window, _press

_ASC = Qt.SortOrder.AscendingOrder
_DESC = Qt.SortOrder.DescendingOrder
_RATING = ImageListModel.COL_RATING
_LABEL = ImageListModel.COL_LABEL
_NAME = ImageListModel.COL_NAME
_FLAGS = QItemSelectionModel.SelectionFlag
_PHOTOS = list("abcdef")
_RATINGS = "image_ratings"
_LABELS = "image_color_labels"
_ADVANCE = "advance_after_mark"
_CONTROL = Qt.KeyboardModifier.ControlModifier
_PLAIN = Qt.KeyboardModifier.NoModifier
_MARKS = [(_RATING, Qt.Key.Key_3), (_LABEL, Qt.Key.Key_F3)]


@pytest.fixture
def table(qapp, monkeypatch):
    monkeypatch.setattr(shortcuts, "shortcut_manager", shortcuts.ShortcutManager())
    colors = ["red", "yellow", "green", "green", "blue", "purple"]
    user_setting_dict.update(
        advance_after_mark=False,
        image_ratings=dict(zip(_PHOTOS, [1, 2, 3, 3, 4, 5], strict=True)),
        image_color_labels=dict(zip(_PHOTOS, colors, strict=True)),
    )
    window = MainWindowBrowseMixin()
    window.viewer = _browse_window()[0].viewer
    window.viewer.model.images = _PHOTOS.copy()
    view = window.image_list_view = ImageListView(window)
    view.set_paths(_PHOTOS)
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    view.setUpdatesEnabled(False)
    view.resize(750, 320)
    view.show()
    try:
        yield view
    finally:
        view.deleteLater()


def _select(table, row, *, add=False):
    flags = _FLAGS.Select if add else _FLAGS.ClearAndSelect
    table.selectionModel().setCurrentIndex(table.model().index(row, _NAME), flags | _FLAGS.Rows)
    return QPersistentModelIndex(table.currentIndex())


def _paths(table):
    model = table.model()
    return [model.path_at(row) for row in range(model.rowCount())]


def _click_star(table, row, modifier=_PLAIN):
    index = table.model().index(row, _RATING)
    rect = table.visualRect(index)
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, modifier, rect.center())


@pytest.mark.parametrize(("column", "key"), _MARKS)
@pytest.mark.parametrize(("order", "marked", "cleared"), [
    (_ASC, "bacdef", {_RATING: "abcdef", _LABEL: "bcdefa"}),
    (_DESC, "efcdba", {_RATING: "ecdbaf", _LABEL: "fecdba"}),
])
def test_keyboard_move_and_toggle_preserve_ties_and_focus(table, column, key, order, marked, cleared):
    table.sortByColumn(column, order)
    current = _select(table, 0)
    _press(table, key)
    _press(table, key, repeat=True)
    assert _paths(table) == list(marked)
    assert table.selected_paths() == [marked[1]]
    assert table.currentIndex() == current

    _press(table, key)
    assert _paths(table) == list(cleared[column])
    assert table.selected_paths() == [marked[1]]
    assert table.currentIndex() == current


@pytest.mark.parametrize(("column", "key"), _MARKS)
def test_batch_mark_preserves_selection_and_ties_on_both_sides(table, column, key):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(column, _ASC)
    _select(table, 0)
    current = _select(table, 5, add=True)
    _press(table, key)
    assert _paths(table) == list("bacdfe")
    assert table.selected_paths() == ["a", "f"]
    assert table.currentIndex() == current


@pytest.mark.parametrize("advance", [False, True])
def test_duplicate_paths_move_together_and_keep_the_exact_review_occurrence(table, advance):
    user_setting_dict[_ADVANCE] = advance
    table.set_paths(list("abacdef"))
    table.sortByColumn(_RATING, _ASC)
    _select(table, 0 if advance else 1)
    second_copy = QPersistentModelIndex(table.model().index(1, _NAME))
    _press(table, Qt.Key.Key_5)
    assert _paths(table) == list("bcdeaaf")
    assert table.selected_paths() == ["a"]
    assert table.currentIndex() == second_copy == table.model().index(5, _NAME)
    _press(table, Qt.Key.Key_5)
    assert _paths(table) == list("aabcdef")
    assert table.selected_paths() == ["a"]
    assert table.currentIndex() == second_copy == table.model().index(1, _NAME)


def test_advance_follows_the_original_next_visible_photo(table):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    table.resize(750, 86)
    table.setRowHidden(1, True)
    _select(table, 0)
    _press(table, Qt.Key.Key_5)
    assert _paths(table) == list("bcdeaf")
    assert table.isRowHidden(0)
    assert table.selected_paths() == ["c"]
    assert table.currentIndex() == table.model().index(1, _NAME)
    assert table.visualRect(table.currentIndex()).intersects(table.viewport().rect())


@pytest.mark.parametrize(("modifier", "selected"), [
    (_PLAIN, ["a"]),
    (_CONTROL, ["a", "d"]),
    (Qt.KeyboardModifier.ShiftModifier, list("bacd")),
])
def test_click_selects_in_the_old_order_and_follows_the_star(table, modifier, selected):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    _select(table, 3)
    _click_star(table, 0, modifier)
    assert user_setting_dict[_RATINGS]["a"] == 3
    assert _paths(table) == list("bacdef")
    assert table.selected_paths() == selected
    assert table.currentIndex() == table.model().index(1, _RATING)


@pytest.mark.parametrize(("modifier", "selected"), [(_PLAIN, ["a"]), (_CONTROL, ["d"])])
@pytest.mark.parametrize("column", [_RATING, _NAME])
def test_star_click_on_an_already_selected_row_keeps_the_requested_selection(table, column, modifier, selected):
    table.sortByColumn(column, _ASC)
    _select(table, 0)
    _select(table, 3, add=True)
    _click_star(table, 0, modifier)
    assert _paths(table) == (list("bacdef") if column == _RATING else _PHOTOS)
    assert table.selected_paths() == selected
    assert table.currentIndex() == table.model().index(_paths(table).index("a"), _RATING)


def test_key_after_ctrl_click_marks_the_selection_even_when_focus_is_elsewhere(table):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    _select(table, 0)
    _select(table, 3, add=True)
    _click_star(table, 0, _CONTROL)
    _press(table, Qt.Key.Key_5)
    assert _paths(table) == list("bacedf")
    assert table.selected_paths() == ["d"]
    assert table.currentIndex() == table.model().index(1, _RATING)


def test_last_visible_photo_moves_and_stays_in_view_without_advancing(table):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    table.resize(750, 86)
    table.setRowHidden(5, True)
    current = _select(table, 4)
    _press(table, Qt.Key.Key_1)
    assert _paths(table) == list("aebcdf")
    assert table.selected_paths() == ["e"]
    assert table.currentIndex() == current
    assert table.visualRect(table.currentIndex()).intersects(table.viewport().rect())


def test_clicking_the_same_star_clears_without_advancing(table):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _DESC)
    _click_star(table, 2)
    assert _paths(table) == list("fedbac")
    assert table.selected_paths() == ["c"]
    assert table.currentIndex() == table.model().index(5, _RATING)


@pytest.mark.parametrize(("column", "key"), [
    (-1, Qt.Key.Key_5), (_NAME, Qt.Key.Key_F5), (_LABEL, Qt.Key.Key_5), (_RATING, Qt.Key.Key_F5),
])
def test_unrelated_columns_keep_their_order(table, column, key):
    table.sortByColumn(column, _ASC)
    _select(table, 0)
    _press(table, key)
    assert _paths(table) == _PHOTOS


@pytest.mark.parametrize(("during_mark", "expected"), [
    (lambda view: _select(view, 5), "f"),
    (lambda view: view.setRowHidden(1, True), "a"),
    (lambda view: view.remove_paths(["b"]), "a"),
])
def test_advance_does_not_override_a_changed_selection_or_neighbor(table, during_mark, expected):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    _select(table, 0)
    table._main_window.viewer.update = lambda: during_mark(table)
    _press(table, Qt.Key.Key_5)
    assert table.selected_paths() == [expected]
    assert _paths(table)[-2:] == ["a", "f"]


def test_batch_still_reorders_survivors_when_the_first_target_disappears(table):
    table.sortByColumn(_RATING, _ASC)
    _select(table, 0)
    current = _select(table, 5, add=True)
    table._main_window.viewer.update = lambda: table.remove_paths(["a"])
    _press(table, Qt.Key.Key_3)
    assert _paths(table) == list("bcdfe")
    assert table.selected_paths() == ["f"]
    assert table.currentIndex() == current


def test_a_reset_during_mouse_press_does_not_rate_a_replacement(table):
    def replace_list(_index):
        table.set_paths(["new", "other"])
        _select(table, 1)

    table.sortByColumn(_RATING, _ASC)
    table.pressed.connect(replace_list)
    ratings = user_setting_dict[_RATINGS].copy()
    _click_star(table, 0)
    assert user_setting_dict[_RATINGS] == ratings
    assert _paths(table) == ["new", "other"]
    assert table.selected_paths() == ["other"]


def test_a_sort_change_during_the_mark_wins(table):
    user_setting_dict[_ADVANCE] = True
    table.sortByColumn(_RATING, _ASC)
    current = _select(table, 0)
    table._main_window.viewer.update = lambda: table.sortByColumn(_NAME, _DESC)
    _press(table, Qt.Key.Key_5)
    assert _paths(table) == list(reversed(_PHOTOS))
    assert table.currentIndex() == current


def test_a_nested_mark_does_not_search_a_partially_sorted_list(table):
    def next_mark():
        table._main_window.viewer.update = lambda: None
        _select(table, 0)
        _press(table, Qt.Key.Key_2)

    table.sortByColumn(_RATING, _ASC)
    _select(table, 3)
    table._main_window.viewer.update = next_mark
    _press(table, Qt.Key.Key_1)
    assert _paths(table) == list("dabcef")
    assert table.selected_paths() == ["a"]


class _Marks(dict):
    reads = 0

    def get(self, *args):
        self.reads += 1
        return super().get(*args)


@pytest.mark.parametrize(("column", "key", "setting", "first"), [
    (_RATING, Qt.Key.Key_5, _RATINGS, 1),
    (_LABEL, Qt.Key.Key_F5, _LABELS, "red"),
])
def test_single_mark_checks_only_a_small_number_of_sort_keys(table, column, key, setting, first):
    paths = [f"photo-{i}" for i in range(8192)]
    marks = user_setting_dict[setting] = _Marks.fromkeys(paths, first)
    table.set_paths(paths)
    table.sortByColumn(column, _ASC)
    _select(table, 0)
    marks.reads = 0
    _press(table, key)
    assert _paths(table) == paths[1:] + paths[:1]
    assert marks.reads < 32
    assert table.selected_paths() == paths[:1]
    assert table.visualRect(table.currentIndex()).intersects(table.viewport().rect())
