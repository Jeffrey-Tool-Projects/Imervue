"""List actions use one target, an ordered selection and a short-lived menu."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import QCoreApplication, QEvent, QItemSelectionModel, QPoint, Qt
from PySide6.QtGui import QContextMenuEvent, QKeyEvent

from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gui import image_list_view
from Imervue.multi_language.language_wrapper import language_wrapper

_FLAGS = QItemSelectionModel.SelectionFlag
_REASON = QContextMenuEvent.Reason
_OPEN = "image_list_action_open"
_REVEAL = "image_list_action_reveal"
_COPY = "image_list_action_copy_path"
_RELOCATE = "missing_relocate"


@pytest.fixture
def gallery(qapp, tmp_path, monkeypatch, fake_clipboard):
    paths = [str(tmp_path / name) for name in ("c.png", "a.png", "d.png", "b.png")]
    state = SimpleNamespace(
        opened=[], revealed=[], replacements=[], menus=[], action=None, paths=paths,
        clipboard=fake_clipboard, at_menu=None, chooser=None,
    )

    class Menu(QtWidgets.QMenu):
        def exec(self, *_args):
            options = {a.text(): a for a in self.actions()}
            state.menus.append(list(options))
            if state.at_menu:
                state.at_menu()
            if state.action:
                return options.get(language_wrapper.language_word_dict[state.action])
            return None

    def choose(*_args):
        if not state.chooser:
            pytest.fail("Unexpected file chooser")
        return state.chooser(), ""

    monkeypatch.setattr(QtWidgets, "QMenu", Menu)
    monkeypatch.setattr(QtWidgets, "QFileDialog", SimpleNamespace(getOpenFileName=choose))
    monkeypatch.setattr(image_list_view, "reveal_or_warn", state.revealed.append)
    viewer = SimpleNamespace(model=ImageModel(), _unfiltered_images=paths.copy())
    viewer.model.set_images(paths)
    state.window = window = SimpleNamespace(
        viewer=viewer, _apply_missing_replacements=state.replacements.append,
    )
    state.view = view = image_list_view.ImageListView(window)
    view.image_activated.connect(state.opened.append)
    view.set_paths(paths)
    try:
        yield state
    finally:
        view.deleteLater()


def _select(view, *rows):
    for row in rows:
        index = view.model().index(row, view.model().COL_NAME)
        view.selectionModel().setCurrentIndex(index, _FLAGS.Select | _FLAGS.Rows)


def _popup(view, row=None):
    reason = _REASON.Keyboard if row is None else _REASON.Mouse
    pos = QPoint() if row is None else view.visualRect(view.model().index(row, view.model().COL_NAME)).center()
    event = QContextMenuEvent(reason, pos, view.viewport().mapToGlobal(pos))
    QtWidgets.QApplication.sendEvent(view.viewport(), event)


@pytest.mark.parametrize("row", [0, None], ids=["mouse", "keyboard"])
@pytest.mark.parametrize("action", [_OPEN, _REVEAL])
def test_single_file_actions_follow_the_pointer_or_current_row(gallery, action, row):
    g = gallery
    _select(g.view, 3, 0, 2)
    g.action = action
    _popup(g.view, row)
    target = g.paths[2 if row is None else row]
    assert g.opened == ([target] if action == _OPEN else [])
    assert g.revealed == ([target] if action == _REVEAL else [])
    assert set(g.view.selected_paths()) == {g.paths[i] for i in (0, 2, 3)}


@pytest.mark.parametrize("keyboard", [True, False])
def test_copy_uses_table_order_after_a_header_sort(gallery, keyboard):
    g = gallery
    g.view.sortByColumn(g.view.model().COL_NAME, Qt.SortOrder.AscendingOrder)
    _select(g.view, 3, 0, 2)
    if keyboard:
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        g.view.keyPressEvent(event)
    else:
        g.action = _COPY
        _popup(g.view, 0)
    assert g.clipboard.text() == "\n".join(g.paths[i] for i in (1, 0, 2))


def test_only_whole_rows_count_even_when_selected_in_pieces(gallery):
    g = gallery
    _select(g.view, 3, 1, 2)
    selection = g.view.selectionModel()
    selection.select(g.view.model().index(1, 4), _FLAGS.Deselect)
    cell = g.view.model().index(2, 4)
    selection.select(cell, _FLAGS.Deselect)
    selection.select(cell, _FLAGS.Select)
    assert g.view.selected_paths() == g.paths[2:]


def test_delete_keeps_the_cursor_at_the_first_fully_selected_row(gallery):
    g = gallery
    deleted = []

    def delete(paths):
        deleted.extend(paths)
        g.view.remove_paths(paths)

    g.window.delete_list_selection = delete
    _select(g.view, 3, 1)
    g.view.selectionModel().select(g.view.model().index(0, 2), _FLAGS.Select)
    event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
    g.view.keyPressEvent(event)
    assert deleted == [g.paths[1], g.paths[3]]
    assert g.view.selected_paths() == [g.paths[2]]


def test_mouse_outside_selection_copies_only_the_pointed_photo(gallery):
    g = gallery
    _select(g.view, 2, 3)
    g.action = _COPY
    _popup(g.view, 1)
    assert g.clipboard.text() == g.paths[1]


def test_blank_space_and_an_unselected_keyboard_cursor_do_not_act_on_another_photo(gallery):
    g = gallery
    _select(g.view, 1)
    g.action = _OPEN
    g.view.contextMenuEvent(QContextMenuEvent(_REASON.Mouse, QPoint(1, 999), QPoint()))
    g.view.selectionModel().setCurrentIndex(g.view.model().index(0, 0), _FLAGS.NoUpdate)
    _popup(g.view)
    assert not g.menus and not g.opened


@pytest.mark.parametrize("action", [None, _OPEN, "exception"])
def test_menus_are_released_after_cancel_accept_or_failure(gallery, action):
    g = gallery
    _select(g.view, 1)
    if action == "exception":
        def fail():
            raise RuntimeError("menu failed")

        g.at_menu = fail
        with pytest.raises(RuntimeError, match="menu failed"):
            g.view.contextMenuEvent(QContextMenuEvent(_REASON.Keyboard, QPoint(), QPoint()))
    else:
        g.action = action
        _popup(g.view)
    assert len(g.menus) == 1
    for menu in g.view.findChildren(QtWidgets.QMenu):
        QCoreApplication.sendPostedEvents(menu, QEvent.Type.DeferredDelete)
    assert not g.view.findChildren(QtWidgets.QMenu)


def test_bulk_menu_checks_only_the_target_and_does_not_offer_unrelated_relocation(gallery, monkeypatch):
    g = gallery
    paths = [f"photo-{i}.png" for i in range(15000)]
    g.view.set_paths(paths)
    _select(g.view, 22)
    g.view.selectAll()
    probes = []

    def exists(path):
        probes.append(str(path))
        return str(path) == paths[22]

    def stat(path):
        if not exists(path):
            raise FileNotFoundError

    with monkeypatch.context() as patch:
        patch.setattr(Path, "exists", exists)
        patch.setattr(Path, "stat", stat)
        _popup(g.view)
    assert probes == [paths[22]]
    assert language_wrapper.language_word_dict[_RELOCATE] not in g.menus[0]
    assert g.view.selected_paths() == paths


@pytest.mark.parametrize("change", ["folder", "restored"])
def test_stale_menu_does_not_launch_a_file_chooser(gallery, change):
    g = gallery
    _select(g.view, 1)
    g.action = _RELOCATE
    if change == "folder":
        g.at_menu = lambda: g.view.set_paths([g.paths[3]])
    else:
        g.at_menu = lambda: Path(g.paths[1]).touch()
    _popup(g.view)
    assert len(g.menus) == 1
    assert not g.replacements


@pytest.mark.parametrize("when", ["before", "during"])
@pytest.mark.parametrize("change", ["drop", "no_model"])
def test_relocation_stops_if_the_viewer_has_already_dropped_the_row(gallery, when, change):
    g = gallery
    viewer = g.window.viewer
    old, new = g.paths[:2]
    Path(new).touch()
    _select(g.view, 0)
    g.action = _RELOCATE
    dialogs = []

    def refresh_viewer():
        if change == "drop":
            viewer.model.delete_images([old])
        else:
            viewer.model = None

    def choose():
        dialogs.append(True)
        if when == "during":
            refresh_viewer()
        return new

    if when == "before":
        g.at_menu = refresh_viewer
    g.chooser = choose
    _popup(g.view)
    assert g.view.selected_paths() == [old]
    assert dialogs == ([True] if when == "during" else [])
    assert not g.replacements


def test_relocation_can_use_a_new_name_already_discovered_by_the_viewer(gallery):
    g = gallery
    old, new = g.paths[:2]
    Path(new).touch()
    _select(g.view, 0)
    g.action = _RELOCATE
    g.chooser = lambda: new
    _popup(g.view)
    assert g.replacements == [{old: new}]


@pytest.mark.parametrize("denied", ["before", "old", "new"])
def test_inaccessible_paths_do_not_allow_relocation(gallery, tmp_path, monkeypatch, denied):
    g = gallery
    _select(g.view, 1)
    old = Path(g.paths[1])
    new = tmp_path / "replacement.png"
    new.touch()
    g.action = _RELOCATE
    stat = Path.stat

    def checked_stat(path, **kwargs):
        if path == old:
            raise PermissionError
        return stat(path, **kwargs)

    def refuse(_path):
        raise PermissionError

    def choose():
        if denied == "old":
            monkeypatch.setattr(Path, "stat", checked_stat)
        else:
            monkeypatch.setattr(Path, "is_file", refuse)
        return str(new)

    if denied == "before":
        monkeypatch.setattr(Path, "stat", checked_stat)
    else:
        g.chooser = choose
    _popup(g.view)
    assert (language_wrapper.language_word_dict[_RELOCATE] in g.menus[0]) == (denied != "before")
    assert not g.replacements


@pytest.mark.parametrize("change", [
    "reset", "removed", "restored", "cancel", "gone", "directory", "sort",
])
def test_relocation_checks_both_files_and_tracks_the_row_through_the_chooser(gallery, tmp_path, change):
    g = gallery
    _select(g.view, 1, 0)
    old = g.paths[0]
    replacement = tmp_path / "new.png"
    if change != "gone":
        replacement.touch()

    def choose():
        if change == "reset":
            g.view.set_paths([old])
        if change == "removed":
            g.view.remove_paths([old])
        if change == "restored":
            Path(old).touch()
        if change == "cancel":
            return ""
        if change == "directory":
            return str(tmp_path)
        if change == "sort":
            g.view.sortByColumn(g.view.model().COL_NAME, Qt.SortOrder.AscendingOrder)
        return str(replacement)

    g.action = _RELOCATE
    g.chooser = choose
    _popup(g.view, 0)
    assert language_wrapper.language_word_dict[_RELOCATE] in g.menus[0]
    assert g.replacements == ([{old: str(replacement)}] if change == "sort" else [])
