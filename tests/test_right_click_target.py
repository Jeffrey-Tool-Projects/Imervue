"""Right-click commands keep the photo identified when the popup opened."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QContextMenuEvent, QMouseEvent
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from Imervue.gpu_image_view.actions import delete
from Imervue.gpu_image_view.input_controller import InputController
from Imervue.gpu_image_view.view_mouse import ViewMouseMixin
from Imervue.gui import export_dialog
from Imervue.menu import right_click_current as current, right_click_edit as edit
from Imervue.menu import right_click_menu as menus
from Imervue.multi_language.language_wrapper import language_wrapper

_DELETE_CURRENT = "right_click_menu_delete_current"
_DELETE_SELECTED = "right_click_menu_delete_selected"
_PIXEL_TOOLS = ("right_click_copy_image", "ocr_extract", "modify_menu_title")
_SINGLE = ("right_click_show_in_explorer", "right_click_copy_path", "right_click_export",
           "right_click_set_wallpaper", "right_click_lossless_rotate")


class _View(ViewMouseMixin, QWidget):
    def _cancel_hover_preview(self):
        self._hover_last_path = None


def _mouse(view, x=45):
    point = QPointF(x, 12)
    event = QMouseEvent(QEvent.Type.MouseButtonPress, point, view.mapToGlobal(point),
                        Qt.MouseButton.RightButton, Qt.MouseButton.RightButton,
                        Qt.KeyboardModifier.NoModifier)
    view.mousePressEvent(event)


def _keyboard(view):
    event = QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, QPoint(), QPoint())
    event.setAccepted(False)
    view.contextMenuEvent(event)
    assert event.isAccepted()


def _actions(menu):
    return {action.text(): action for action in menu.actions() if not action.isSeparator()}


def _label(key):
    return language_wrapper.language_word_dict[key]


def _trigger(menu, key):
    _actions(menu)[_label(key)].trigger()


@pytest.fixture
def run(qapp, tmp_path, monkeypatch):
    files = []
    for name in ("a.jpg", "b.jpg", "c.mp4", "d.jpg"):
        item = tmp_path / name
        item.write_bytes(b"photo")
        files.append(str(item))
    view = _View()
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    view.resize(260, 24)
    state = SimpleNamespace(view=view, files=files, opened=[], copied=[], exported=[],
                            deleted=[], revealed=[], edited=[], wallpaper=[], rotations=[],
                            pixels=[], recent=Mock(), plugin=Mock(), during=None)
    view.main_window = SimpleNamespace(
        edit_video=state.edited.append, _viewer_current_path=lambda: files[2],
        plugin_manager=SimpleNamespace(dispatch_build_context_menu=state.plugin))
    view.model = SimpleNamespace(images=files.copy())
    view._input = InputController(view)
    view._input.tile_at = Mock(wraps=view._input.tile_at)
    view._zoom_ease = view._pan_momentum = SimpleNamespace(stop=lambda: None)
    view.tile_grid_mode = True
    view.tile_selection_mode = True
    view.selected_tiles = set()
    view.tile_rects = [(i * 40, 0, i * 40 + 30, 24, path) for i, path in enumerate(files)]
    view.current_index = 0
    view.focused_tile_index = 2
    view.focus_ring_visible = True
    view._hover_last_path = view._hover_tile_path = files[3]
    view.deep_zoom = object()
    view._deep_zoom_path = files[0]
    view._deep_zoom_error = (files[0], "previous failure")
    view.open_develop_panel = lambda: state.pixels.append("develop")

    class Popup(QMenu):
        def exec(self, point):
            state.opened.append((self, point))
            if state.during:
                state.during(self)

    def record_delete(gui, indices, *, from_tiles):
        state.deleted.append([gui.model.images[i] for i in indices])

    monkeypatch.setattr(menus, "QMenu", Popup)
    monkeypatch.setattr(delete, "_delete_in_viewer", record_delete)
    monkeypatch.setattr(current, "reveal_or_warn", state.revealed.append)
    monkeypatch.setattr(current, "QApplication", SimpleNamespace(
        clipboard=lambda: SimpleNamespace(setText=state.copied.append)))
    monkeypatch.setattr(current, "copy_image_to_clipboard", lambda _: state.pixels.append("copy"))
    monkeypatch.setattr(current, "_open_ocr", lambda _: state.pixels.append("ocr"))
    monkeypatch.setattr(current, "QThreadPool", SimpleNamespace(
        globalInstance=lambda: SimpleNamespace(start=lambda task: task())))
    monkeypatch.setattr(current, "set_desktop_wallpaper", state.wallpaper.append)
    monkeypatch.setattr(edit, "_do_lossless_rotate",
                        lambda _, path, clockwise: state.rotations.append((path, clockwise)))
    monkeypatch.setattr(export_dialog, "ExportDialog", lambda path, parent:
                        SimpleNamespace(exec=lambda: state.exported.append(path)))
    monkeypatch.setattr(menus, "build_recent_menu", state.recent)
    for builder in ("go_to_parent_folder_action", "switch_actions", "_relocate_missing_action",
                    "_retry_load_action", "_split_pages_action", "_batch_actions",
                    "_staging_tray_actions", "_compare_action", "_slideshow_action",
                    "_extra_tools_submenu", "_bookmark_action", "_tag_album_actions",
                    "_query_search_action", "_events_action", "_maintenance_action",
                    "image_info_action"):
        monkeypatch.setattr(menus, builder, Mock())
    try:
        yield state
    finally:
        view.deleteLater()


def test_real_press_uses_local_hit_after_hover_clears_and_keeps_plugin_contract(run):
    view = run.view
    b = run.files[1]
    _mouse(view)
    [(menu, point)] = run.opened
    assert isinstance(point, QPoint)
    assert view._hover_last_path is None and view.focus_ring_visible
    assert not view.selected_tiles and view.current_index == 0
    assert not any(_label(key) in _actions(menu) for key in (*_PIXEL_TOOLS, _DELETE_SELECTED))
    for key in _SINGLE[:-1]:
        _trigger(menu, key)
    _trigger(menu, _DELETE_CURRENT)
    assert run.revealed == run.copied == run.exported == run.wallpaper == [b]
    assert run.deleted == [[b]]
    view._input.tile_at.assert_called_once_with(45, 12)
    run.recent.assert_called_once_with(view.main_window, menu, store_refs=False)
    run.plugin.assert_called_once_with(menu, view)


@pytest.mark.parametrize("source", ["empty", "stale", "keyboard"])
def test_no_wall_target_means_no_current_actions_even_above_retained_zoom(run, source):
    view = run.view
    if source == "keyboard":
        view.focus_ring_visible = False
        _keyboard(view)
    elif source == "stale":
        view.model.images.remove(run.files[1])
        _mouse(view)
    else:
        _mouse(view, 35)
    [(menu, _)] = run.opened
    forbidden = (*_SINGLE, *_PIXEL_TOOLS, _DELETE_CURRENT, _DELETE_SELECTED, "right_click_edit_video")
    assert not {_label(key) for key in forbidden}.intersection(_actions(menu))


def test_keyboard_uses_focus_qpoint_and_opens_only_once(run):
    _keyboard(run.view)
    mouse = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(), QPoint())
    run.view.contextMenuEvent(mouse)
    assert not mouse.isAccepted()
    [(menu, point)] = run.opened
    assert isinstance(point, QPoint)
    assert point == run.view.mapToGlobal(QPoint(95, 12))
    _trigger(menu, "right_click_edit_video")
    _trigger(menu, "right_click_copy_path")
    _trigger(menu, _DELETE_CURRENT)
    assert run.edited == run.copied == [run.files[2]]
    assert run.deleted == [[run.files[2]]]
    run.view._input.tile_at.assert_not_called()


@pytest.mark.parametrize("keyboard", [False, True])
@pytest.mark.parametrize("count", [1, 2])
def test_only_live_selection_controls_wall_actions(run, keyboard, count):
    view = run.view
    targets = run.files[2:2 + count]
    view.selected_tiles = {*targets, "removed.png"}
    (_keyboard if keyboard else _mouse)(view)
    [(menu, _)] = run.opened
    actions = _actions(menu)
    assert _label(_DELETE_CURRENT) not in actions
    assert not any(_label(k) in actions for k in _PIXEL_TOOLS)
    if count == 1:
        _trigger(menu, "right_click_edit_video")
        _trigger(menu, "right_click_export")
        assert run.edited == run.exported == targets
    else:
        assert not any(_label(k) in actions for k in (*_SINGLE, "right_click_edit_video"))
    _trigger(menu, _DELETE_SELECTED)
    assert run.deleted == [targets]
    view._input.tile_at.assert_not_called()


@pytest.mark.parametrize("change", ["reorder", "remove", "selection", "leave_wall"])
def test_menu_held_across_view_changes_never_modifies_another_photo(run, change):
    view = run.view
    b = run.files[1]

    def while_open(menu):
        if change == "reorder":
            view.model.images.reverse()
        elif change == "remove":
            view.model.images.remove(b)
        elif change == "selection":
            view.selected_tiles = {run.files[2]}
        else:
            view.tile_grid_mode = False
        _trigger(menu, _DELETE_CURRENT)
        rotate = _actions(menu)[_label("right_click_lossless_rotate")].menu()
        _trigger(rotate, "lossless_rotate_cw")
        _trigger(menu, "right_click_show_in_explorer")

    run.during = while_open
    _mouse(view)
    assert run.revealed == [b]
    assert run.deleted == ([[b]] if change == "reorder" else [])
    assert run.rotations == ([(b, True)] if change == "reorder" else [])


@pytest.mark.parametrize("change", ["reorder", "remove", "replace", "clear"])
def test_selected_delete_revalidates_the_whole_group(run, change):
    view = run.view
    _, b, c, d = run.files
    view.selected_tiles = {b, d}
    _mouse(view)
    if change == "reorder":
        view.model.images.reverse()
    elif change == "remove":
        view.model.images.remove(d)
    elif change == "replace":
        view.selected_tiles = {b, c}
    else:
        view.selected_tiles.clear()
    _trigger(run.opened[0][0], _DELETE_SELECTED)
    assert run.deleted == ([[d, b]] if change == "reorder" else [])


@pytest.mark.parametrize("change", ["none", "switch", "wall"])
def test_zoom_only_tools_require_the_same_active_zoom(run, change):
    view = run.view
    view.tile_grid_mode = False
    view._deep_zoom_error = None
    _mouse(view)
    [(menu, _)] = run.opened
    modify = _actions(menu)[_label("modify_menu_title")].menu()
    develop = modify.findChildren(QToolButton)[0]
    if change == "wall":
        view.tile_grid_mode = True
    elif change == "switch":
        view._deep_zoom_path = run.files[1]
        view.current_index = 1
    _trigger(menu, "right_click_copy_image")
    _trigger(menu, "ocr_extract")
    develop.click()
    _trigger(menu, _DELETE_CURRENT)
    assert run.pixels == (["copy", "ocr", "develop"] if change == "none" else [])
    assert run.deleted == ([[run.files[0]]] if change == "none" else [])


def test_stale_selection_allows_hit_but_its_reappearance_blocks_delete(run):
    view = run.view
    view.selected_tiles = {run.files[3]}
    view.model.images.pop()
    _mouse(view)
    [(menu, _)] = run.opened
    _trigger(menu, "right_click_copy_path")
    assert run.copied == [run.files[1]]
    view.model.images.append(run.files[3])
    _trigger(menu, _DELETE_CURRENT)
    assert not run.deleted


def test_vanished_zoom_never_falls_through_to_a_video_on_its_old_row(run):
    view = run.view
    view.tile_grid_mode = False
    view.model.images = run.files[2:]
    _mouse(view)
    [(menu, _)] = run.opened
    assert not _actions(menu)


def test_playing_video_before_poster_decode_has_one_captured_source(run):
    view = run.view
    view.tile_grid_mode = False
    view.deep_zoom = view._deep_zoom_path = view._deep_zoom_error = None
    view.current_index = 2
    _mouse(view)
    [(menu, _)] = run.opened
    assert not any(_label(key) in _actions(menu) for key in _PIXEL_TOOLS)
    _trigger(menu, "right_click_edit_video")
    _trigger(menu, "right_click_copy_path")
    _trigger(menu, _DELETE_CURRENT)
    assert run.copied == run.edited == [run.files[2]]
    assert run.deleted == [[run.files[2]]]


def test_zoom_source_survives_row_churn_but_pixel_tools_wait_for_matching_row(run):
    view = run.view
    view.tile_grid_mode = False
    view._deep_zoom_error = None
    view._deep_zoom_path = run.files[1]
    _mouse(view)
    [(menu, _)] = run.opened
    assert not any(_label(key) in _actions(menu) for key in _PIXEL_TOOLS)
    view.model.images.reverse()
    _trigger(menu, "right_click_export")
    _trigger(menu, _DELETE_CURRENT)
    assert run.exported == [run.files[1]]
    assert run.deleted == [[run.files[1]]]


@pytest.mark.parametrize("multiple", [True, False])
def test_wall_uses_existing_row_index_for_sparse_targets(run, multiple):
    from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
    from Imervue.menu.right_click_target import menu_target

    class Images(list):
        scans = 0

        def __iter__(self):
            self.scans += 1
            return super().__iter__()

    view = run.view
    images = view.model.images = Images(run.files + [str(i) for i in range(10000)])
    view._tile_queue = ThumbnailQueue(images, 1)
    images.scans = 0
    if multiple:
        view.selected_tiles = {run.files[3], run.files[1]}
    _mouse(view)
    [(menu, _)] = run.opened
    target = menu_target(view, menu)
    assert target.paths == ((run.files[1], run.files[3]) if multiple else (run.files[1],))
    assert menu_target(view, menu) is target
    assert not images.scans


def test_explicit_export_checks_the_requested_file_and_default_rejects_negative_row(run):
    view = run.view
    view.current_index = -1
    export_dialog.open_export_dialog(view)
    export_dialog.open_export_dialog(view, source_path=run.files[0] + ".missing")
    assert not run.exported
    export_dialog.open_export_dialog(view, source_path=run.files[3])
    assert run.exported == [run.files[3]]


def test_menus_are_released_on_normal_and_interrupted_dispatch(run):
    view = run.view
    for _ in range(10):
        _mouse(view)
    run.plugin.side_effect = RuntimeError("plugin stopped")
    with pytest.raises(RuntimeError, match="plugin stopped"):
        _mouse(view)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not view.findChildren(QMenu)
