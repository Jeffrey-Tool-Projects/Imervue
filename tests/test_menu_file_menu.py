"""Characterisation tests for ``Imervue.menu.file_menu.build_file_menu``.

Pins the File and Tile Size menus' entry order, separators, check state and
the callbacks each entry triggers, so restructuring the builder cannot drop,
reorder or rewire an entry.
"""
from __future__ import annotations

import sys
from operator import setitem
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QMainWindow, QMenu

from Imervue.gpu_image_view.actions.delete import pending_deletion_list
from Imervue.gui import dialog_rows
from Imervue.menu import file_menu as fm
from Imervue.multi_language.language_wrapper import language_wrapper


class _StubMainWindow(QMainWindow):
    """Main-window stand-in exposing only what the builder touches."""

    def __init__(self, thumbnail_size=256, tile_padding=8):
        super().__init__()
        self.viewer = SimpleNamespace(thumbnail_size=thumbnail_size, tile_padding=tile_padding)
        self.clipboard_monitor = None
        self.calls: list[tuple] = []

    def change_tile_size(self, size):
        self.calls.append(("tile_size", size))

    def set_browse_mode(self, mode):
        self.calls.append(("browse_mode", mode))

    def change_tile_padding(self, pad):
        self.calls.append(("tile_padding", pad))

    def panel_docks(self):
        return []      # the Panels entries are covered in test_main_window_docks.py

    def reset_panel_layout(self):
        self.calls.append(("reset_panels",))


@pytest.fixture
def window(qapp):
    win = _StubMainWindow()
    yield win
    win.deleteLater()


def _texts(menu):
    return [a.text() for a in menu.actions()]


def _lang(key, fallback=None):
    return language_wrapper.language_word_dict.get(key, fallback)


def test_returns_file_menu_and_adds_two_top_level_menus(window):
    menu = fm.build_file_menu(window)
    titles = [a.text() for a in window.menuBar().actions()]
    assert titles == [_lang("main_window_current_file"), _lang("menu_edit_title"),
                      _lang("menu_view_title")]
    assert menu.title() == titles[0]


def test_file_menu_entries_in_order(window):
    texts = _texts(fm.build_file_menu(window))
    expected = [
        _lang("menu_new_window", "New Window"), "",
        _lang("main_window_open_image"), _lang("main_window_open_folder"),
        _lang("file_open_in_paint", "Open Current Image in Paint"),
        _lang("recent_menu_title", "Recent"), "",
        _lang("recycle_bin_title", "Recycle Bin"),
        _lang("file_menu_commit_pending", "Empty Pending Deletions to Recycle Bin ({count})…").format(
            count=0), "",
        _lang("file_menu_paste_clipboard", "Paste from Clipboard"),
        _lang("file_menu_clipboard_monitor", "Auto-annotate Clipboard Images"), "",
    ]
    if sys.platform == "win32":
        expected.append(_lang("file_assoc_menu", "File Association"))
    expected += [
        "",
        _lang("session_menu", "Session"), _lang("workspace_menu", "Window Layouts…"),
        _lang("journal_menu", "Restore Overwritten Files…"),
        _lang("ext_editor_menu", "External Editors…"),
        _lang("ext_editor_open_in", "Open in External Editor"), "",
        _lang("shortcut_title", "Keyboard Shortcuts"), _lang("preferences_title", "Preferences"),
        _lang("profiles_title", "Profiles…"), "",
        _lang("main_window_exit"),
    ]
    assert texts == expected


def test_clipboard_monitor_entry_reflects_monitor_state(qapp):
    win = _StubMainWindow()
    win.clipboard_monitor = SimpleNamespace(is_enabled=lambda: True)
    try:
        menu = fm.build_file_menu(win)
        monitor = next(a for a in menu.actions() if a.text() == _lang(
            "file_menu_clipboard_monitor", "Auto-annotate Clipboard Images"))
        assert monitor.isCheckable()
        assert monitor.isChecked()
    finally:
        win.deleteLater()


def test_file_entries_trigger_their_handlers(window, monkeypatch):
    seen = []
    for name in ("open_image", "open_folder", "_open_bookmarks", "_open_preferences"):
        monkeypatch.setattr(fm, name, lambda ui, n=name: seen.append((n, ui)))
    menu = fm.build_file_menu(window)
    by_text = {a.text(): a for a in menu.actions()}
    for key in ("main_window_open_image", "main_window_open_folder"):
        by_text[_lang(key)].trigger()
    assert _lang("collections_menu", "Collections") not in by_text   # it is in Library now
    by_text[_lang("preferences_title", "Preferences")].trigger()
    assert seen == [("open_image", window), ("open_folder", window),
                    ("_open_preferences", window)]


def test_session_submenu_entries(window):
    menu = fm.build_file_menu(window)
    session = next(a.menu() for a in menu.actions()
                   if a.text() == _lang("session_menu", "Session"))
    assert _texts(session) == [_lang("session_save", "Save Session…"),
                               _lang("session_load", "Load Session…")]


def _view_menu(window):
    fm.build_file_menu(window)
    return window.menuBar().actions()[2].menu()


def test_view_menu_tile_sizes_then_submenus(window):
    texts = _texts(_view_menu(window))
    assert texts == ["128 x 128", "256 x 256", "512 x 512", "1024 x 1024",
                     _lang("thumbnail_size_original", "Original size"), "",
                     _lang("view_browse_mode", "Browse Mode"), "",
                     _lang("view_tile_density", "Thumbnail Density"), "",
                     _lang("view_panels_menu", "Panels")]


def test_panels_submenu_resets_the_layout(window):
    panels = _view_menu(window).actions()[-1].menu()
    assert panels.objectName() == "view.panels"
    reset = panels.actions()[-1]
    assert reset.text() == _lang("view_panels_reset", "Reset Panel Layout")
    reset.trigger()
    assert window.calls == [("reset_panels",)]


def test_view_menu_checks_active_tile_size_and_triggers_change(window):
    actions = _view_menu(window).actions()
    assert [a.isChecked() for a in actions[:5]] == [False, True, False, False, False]
    actions[2].trigger()
    actions[4].trigger()
    assert window.calls == [("tile_size", 512), ("tile_size", "None")]


def test_browse_mode_submenu_wires_grid_and_list(window):
    menu = _view_menu(window)
    mode = menu.actions()[6].menu()
    grid, list_ = mode.actions()
    assert window._mode_action_grid is grid  # noqa: SLF001
    assert window._mode_action_list is list_  # noqa: SLF001
    assert grid.isChecked() and not list_.isChecked()
    list_.trigger()
    grid.trigger()
    assert window.calls == [("browse_mode", "list"), ("browse_mode", "grid")]


@pytest.mark.parametrize(("padding", "checked"), [
    (0, [True, False, False]), (8, [False, True, False]),
    (16, [False, False, True]), (5, [False, False, False]),
])
def test_density_submenu_checks_current_padding(qapp, padding, checked):
    win = _StubMainWindow(tile_padding=padding)
    try:
        density = _view_menu(win).actions()[8].menu()
        assert [a.isChecked() for a in density.actions()] == checked
        density.actions()[2].trigger()
        assert win.calls == [("tile_padding", 16)]
    finally:
        win.deleteLater()



# ---------------------------------------------------------------------------
# Empty Pending Deletions: count in the label, disabled when empty, confirmation
# ---------------------------------------------------------------------------

def _pending(paths):
    return [{"mode": "delete", "deleted_paths": list(paths), "restored": False}]


def _commit_action(menu):
    prefix = _lang("file_menu_commit_pending",
                   "Empty Pending Deletions to Recycle Bin ({count})…").split("(")[0]
    return next(a for a in menu.actions() if a.text().startswith(prefix))


def test_commit_pending_entry_shows_the_count_and_is_disabled_when_empty(window):
    window.viewer.undo_stack = []
    menu = fm.build_file_menu(window)
    action = _commit_action(menu)
    assert not action.isEnabled()
    window.viewer.undo_stack = _pending(["a.png", "b.png"])
    menu.aboutToShow.emit()
    assert action.isEnabled()
    assert "(2)" in action.text()


_FILES = ["one/same.jpg", "two/same.jpg", "three.png"]


@pytest.fixture
def pending(window, monkeypatch):
    window.viewer.undo_stack = [
        *_pending(_FILES[:1]), {"mode": "rotate"},
        {"mode": "delete", "deleted_paths": ["restored.png"], "restored": True},
        {"mode": "delete_external", "deleted_paths": list(_FILES)},
    ]

    def send(parent):
        assert parent is window
        window.calls.append(pending_deletion_list(parent.viewer.undo_stack))
        return object()

    monkeypatch.setattr(fm, "commit_pending_in_background", send)
    monkeypatch.setattr(dialog_rows, "confirm", lambda *_: pytest.fail("count alone"))
    return window


def test_commit_pending_asks_before_sending(pending, monkeypatch):
    lang = language_wrapper.language_word_dict
    monkeypatch.setitem(lang, "file_menu_commit_pending_title", "Send to Bin")
    monkeypatch.setitem(lang, "file_menu_commit_pending_text", "Move {count} files?")
    shown = []

    def respond(dialog):
        assert dialog.parent() is pending and dialog.windowTitle() == "Send to Bin"
        assert dialog.findChild(QLabel).text() == "Move 3 files?"
        assert dialog.confirm_button.text() == "Send to Bin"
        cancel = dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert cancel.isDefault() and not dialog.confirm_button.isDefault()
        items = dialog.file_list
        shown.append([items.item(i).toolTip() for i in range(items.count())])
        (cancel if len(shown) == 1 else dialog.confirm_button).click()
        return dialog.result()

    monkeypatch.setattr(dialog_rows.PathListConfirmation, "exec", respond)
    assert not fm.confirm_commit_pending(pending) and not pending.calls
    assert fm.confirm_commit_pending(pending)
    assert shown == [_FILES, _FILES] and pending.calls == [_FILES]


@pytest.mark.parametrize("reason", [
    "empty", "restored", "worker", "committing", "no_paths", "purging", "fully_detached",
])
def test_no_question_or_commit_when_empty_or_busy(pending, monkeypatch, reason):
    stack = pending.viewer.undo_stack
    if reason == "empty":
        stack.clear()
    elif reason == "restored":
        stack[:] = [stack[1], stack[2]]
    elif reason == "worker":
        pending._pending_commit_worker = object()
    elif reason == "no_paths":
        del stack[0]["deleted_paths"]
    elif reason in ("purging", "fully_detached"):
        action = stack[0] if reason == "purging" else stack[2]
        action["purging_paths"] = ("in-flight.jpg",)
    else:
        stack[-1]["committing"] = True
    monkeypatch.setattr(dialog_rows, "confirm_paths", lambda *_: pytest.fail("asked"))
    assert not fm.confirm_commit_pending(pending) and not pending.calls
    assert not _commit_action(fm.build_file_menu(pending)).isEnabled()


@pytest.mark.parametrize("change", [
    pytest.param(lambda w, s: setitem(s[0]["deleted_paths"], 0, "other.png"), id="rename"),
    pytest.param(lambda w, s: s[-1]["deleted_paths"].pop(0), id="duplicate_removed"),
    pytest.param(lambda w, s: s[0]["deleted_paths"].append("more.png"), id="more_paths"),
    pytest.param(lambda w, s: s[0].update(deleted_paths=None), id="paths_cleared"),
    pytest.param(lambda w, s: s[0].update(mode="delete_external"), id="mode"),
    pytest.param(lambda w, s: s[0].update(restored=True), id="restored"),
    pytest.param(lambda w, s: s[0].update(committing=True), id="committing"),
    pytest.param(lambda w, s: s[2].update(purging_paths=("busy",)), id="purging"),
    pytest.param(lambda w, s: s.pop(0), id="remove_action"),
    pytest.param(lambda w, s: s.reverse(), id="reorder"),
    pytest.param(lambda w, s: s.extend(_pending(["more.png"])), id="new_action"),
    pytest.param(lambda w, s: setitem(s, 0, dict(s[0])), id="identical_replacement"),
    pytest.param(lambda w, s: setattr(w, "viewer", SimpleNamespace(undo_stack=s)), id="viewer"),
    pytest.param(lambda w, s: setattr(w, "_pending_commit_worker", object()), id="worker"),
])
def test_confirming_a_stale_list_never_sends_the_new_one(pending, monkeypatch, change):
    def accept(parent, _title, _text, paths=None, _label=None):
        if paths is not None:
            assert paths == _FILES
        change(parent, parent.viewer.undo_stack)
        return True

    monkeypatch.setattr(dialog_rows, "confirm", accept)
    monkeypatch.setattr(dialog_rows, "confirm_paths", accept)
    assert not fm.confirm_commit_pending(pending)
    assert not pending.calls


def test_reentry_is_blocked_but_unrelated_edits_do_not_invalidate_consent(pending, monkeypatch):
    shown = []

    def accept(*_args):
        shown.append(True)
        assert len(shown) == 1
        assert not fm.confirm_commit_pending(pending)
        pending.viewer.undo_stack.append({"mode": "rotate"})
        return True

    monkeypatch.setattr(dialog_rows, "confirm_paths", accept)
    _commit_action(fm.build_file_menu(pending)).trigger()
    assert shown == [True] and pending.calls == [_FILES]


def test_retry_after_an_interrupted_question_and_a_declined_dispatch(pending, monkeypatch):
    def interrupted(*_args):
        raise RuntimeError("dialog interrupted")

    monkeypatch.setattr(dialog_rows, "confirm_paths", interrupted)
    with pytest.raises(RuntimeError, match="dialog interrupted"):
        fm.confirm_commit_pending(pending)
    monkeypatch.setattr(dialog_rows, "confirm_paths", lambda *_args: True)
    with monkeypatch.context() as busy:
        busy.setattr(fm, "commit_pending_in_background", lambda _window: None)
        assert not fm.confirm_commit_pending(pending)
    assert fm.confirm_commit_pending(pending) and pending.calls == [_FILES]


def test_collections_gather_bookmarks_albums_tray_and_favourites(window, monkeypatch):
    seen = []
    for name in ("_open_bookmarks", "_open_tag_album", "_open_staging_tray", "_show_favourites"):
        monkeypatch.setattr(fm, name, lambda ui, n=name: seen.append(n))
    library = QMenu("Library")
    collections = fm.add_collections_menu(window, library)
    assert library.actions()[0].menu() is collections
    assert collections.title() == _lang("collections_menu", "Collections")
    actions = collections.actions()
    assert [a.text() for a in actions] == [
        _lang("collections_favourites", "Show Favourites"), _lang("bookmark_title", "Bookmarks"),
        _lang("tag_album_title", "Tags & Albums").replace("&", "&&"),
        _lang("staging_tray_title", "Staging Tray")]
    for action in actions:
        action.trigger()
    assert seen == ["_show_favourites", "_open_bookmarks", "_open_tag_album", "_open_staging_tray"]


def test_show_favourites_sets_the_favourite_rating_condition():
    calls = []
    ui = type("UI", (), {"set_filter_condition": lambda self, k, v: calls.append((k, v))})()
    fm._show_favourites(ui)
    assert calls == [("rating", "fav")]
