"""Relinking a missing photo keeps the viewer and per-path data in sync."""
from __future__ import annotations

import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QItemSelectionModel, QPersistentModelIndex, Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QFileDialog, QMenu, QPushButton, QWidget
from shiboken6 import isValid

from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.tile_selection import click_selection
from Imervue.gui import main_window_missing
from Imervue.gui.image_issue_panel import ImageIssuePanel
from Imervue.gui.image_list_view import ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.image.browser_state import ImageMetadataIndex, auto_match_same_name, relocate_root
from Imervue.library import image_index
from Imervue.user_settings.user_setting_dict import user_setting_dict

_RATINGS = "image_ratings"
_NONE = "missing_batch_none"
_RELINKED = "missing_batch_relinked_done"


class _Window(MainWindowMissingMixin, MainWindowBrowseMixin, MainWindowFilterMixin, MainWindowFoldersMixin):
    def __init__(self, folder):
        self.folder = folder
        self.old = str(Path(folder) / "gone.png")
        self.new = str(Path(folder) / "alpha.png")
        self.other = str(Path(folder) / "beta.jpg")
        self.current = str(Path(folder) / "gamma.png")
        self.viewer = SimpleNamespace(
            model=ImageModel(), current_index=0, focused_tile_index=-1, selected_tiles=set(),
            offline_paths=set(), tile_errors={}, _tile_error_toasted=set(), _deep_zoom_error=None,
            _filmstrip_pending=set(), tile_cache={}, tile_textures={}, _filmstrip_thumb_cache={},
        )
        self._image_metadata_index = ImageMetadataIndex()
        self._browse_mode = "list"
        self.image_list_view = ImageListView(self)
        self.toasts = []
        self.filtered = []
        self.cleared = []
        self.show_paths([self.old])

    def show_paths(self, visible, base=None):
        self.viewer._unfiltered_images = list(visible if base is None else base)
        self.viewer.model.set_images(visible)
        self.refresh_list_view()

    def _current_view_folder(self):
        return self.folder

    def _apply_image_filter(self):
        viewer = self.viewer
        self.filtered.append(viewer.model.images[viewer.current_index] if viewer.model.images else None)
        if hasattr(viewer, "_current_path"):
            super()._apply_image_filter()
        else:
            self.refresh_list_view()

    def _toast_missing_result(self, key, count):
        self.toasts.append((key, count))

    def clear_image_issue(self, path):
        self.cleared.append(path)
        super().clear_image_issue(path)


@pytest.fixture
def window(qapp, image_folder):
    ui = _Window(image_folder)
    try:
        yield ui
    finally:
        ui.image_list_view.deleteLater()


def test_library_write_error_keeps_the_missing_row_and_details_for_retry(window):
    old, new = window.old, window.new
    user_setting_dict[_RATINGS] = {old: 4}
    image_index.set_note(old, "sunset")
    image_index.upsert_image(old, width=640, height=480, mtime=123)
    errors = []
    window.toast = SimpleNamespace(error=errors.append)
    db = image_index.conn()
    db.execute("CREATE TEMP TRIGGER deny_note BEFORE UPDATE ON notes "
               "BEGIN SELECT RAISE(ABORT, 'read-only library'); END")
    try:
        assert not window._apply_missing_replacements({old: new})
    finally:
        db.execute("DROP TRIGGER deny_note")

    assert len(errors) == 1 and errors[0]
    assert not window.cleared and not window.toasts and not window.filtered
    assert window.viewer.model.images == window.viewer._unfiltered_images == [old]
    assert window.image_list_view.model().path_at(0) == old
    assert user_setting_dict[_RATINGS] == {old: 4}
    assert image_index.get_note(old) == "sunset" and image_index.get_image(new) is None

    assert window._apply_missing_replacements({old: new})
    assert window.viewer.model.images == [new] and window.cleared == [old]
    assert user_setting_dict[_RATINGS] == {new: 4}
    assert image_index.get_note(new) == "sunset"
    assert image_index.get_image(new)["width"] is None


@pytest.mark.parametrize("first", [True, False])
def test_keep_rediscovered_row_current_photo_and_duplicates(window, first):
    old, new, other, current = window.old, window.new, window.other, window.current
    rows = [old, other, current, other]
    rows.insert(0 if first else len(rows), new)
    window.show_paths(rows)
    view = window.viewer
    view.current_index = rows.index(current)
    view.focused_tile_index = rows.index(old)
    view.selected_tiles = {old, other}
    user_setting_dict[_RATINGS] = {old: 5, new: 2}
    image_index.set_note(old, "original")
    image_index.set_note(new, "destination")

    window._apply_missing_replacements({old: new})

    expected = [new, other, current, other] if first else [other, current, other, new]
    assert view._unfiltered_images == view.model.images == expected
    assert window.filtered == [current]
    assert view.current_index == expected.index(current)
    assert view.focused_tile_index == expected.index(new)
    assert view.selected_tiles == {new, other}
    assert user_setting_dict[_RATINGS][new] == 2
    assert image_index.get_note(new) == "destination"
    assert window.toasts == [(_RELINKED, 1)]


@pytest.mark.parametrize("destination_hidden", [True, False])
def test_relink_keeps_distinct_filtered_and_unfiltered_lists(window, destination_hidden):
    old, new, other = window.old, window.new, window.other
    visible = [old, other] if destination_hidden else [other, new]
    window.show_paths(visible, [old, other, new])
    window.viewer.current_index = visible.index(other)
    image_index.set_note(old, "moved")

    window._apply_missing_replacements({old: new})

    assert window.viewer._unfiltered_images == [other, new]
    assert window.viewer.model.images == ([new, other] if destination_hidden else [other, new])
    assert window.filtered == [other]
    assert image_index.get_note(new) == "moved"


@pytest.mark.parametrize("listed", [True, False])
def test_selected_missing_photo_follows_relink_in_sorted_list(window, listed):
    old, new, other, current = window.old, window.new, window.other, window.current
    window.show_paths([old, current, other] + ([new] if listed else []))
    table = window.image_list_view
    model = table.model()
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    flags = QItemSelectionModel.SelectionFlag
    for path in (other, old):
        row = next(i for i in range(model.rowCount()) if model.path_at(i) == path)
        table.selectionModel().setCurrentIndex(model.index(row, model.COL_NAME), flags.Select | flags.Rows)

    window._apply_missing_replacements({old: new})

    assert table.selected_paths() == [new, other]
    assert table.currentIndex().data(Qt.ItemDataRole.UserRole) == new
    assert window.filtered == [new]


def test_relink_discards_missing_state_but_keeps_real_errors(window):
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other, new])
    view = window.viewer
    view.offline_paths = {old, other}
    view.tile_errors = {old: "File not found", new: "decoder failed", other: "busy"}
    view._tile_error_toasted = {old, new}
    view._filmstrip_pending = {old, other}
    view.tile_cache = {old: "old", new: "working"}

    window._apply_missing_replacements({old: new})

    assert view.offline_paths == {other}
    assert view.tile_errors == {new: "decoder failed", other: "busy"}
    assert view._tile_error_toasted == {new}
    assert view._filmstrip_pending == {other}
    assert view.tile_cache == {new: "working"}
    assert window.cleared == [old]


@pytest.mark.parametrize("cached_target", [True, False])
def test_relink_never_assigns_another_photos_hash(window, cached_target):
    old, new = window.other, window.new
    window.show_paths([old])
    index = window._image_metadata_index
    index.get(old)
    old_hash = index.sample_hash(old)
    expected = ImageMetadataIndex().sample_hash(new)
    assert old_hash and expected and old_hash != expected
    if cached_target:
        destination = index.get(new)
        index.sample_hash(new)
    Path(old).unlink()

    window._apply_missing_replacements({old: new})

    assert index.sample_hash(new) == expected
    assert index.peek(old) is None
    assert index.sample_hash(old) == ""
    if cached_target:
        assert index.peek(new) is destination


def test_new_target_does_not_inherit_failed_or_stale_thumbnails(window):
    old, new = window.old, window.new
    view = window.viewer
    view.tile_cache[old] = "stale"
    view._filmstrip_thumb_cache[old] = "stale"
    view.offline_paths.add(old)
    view.tile_errors[old] = "missing"
    user_setting_dict[_RATINGS] = {old: 5}

    window._apply_missing_replacements({old: new})

    assert view.tile_cache == view._filmstrip_thumb_cache == {}
    assert not view.offline_paths and not view.tile_errors
    assert user_setting_dict[_RATINGS] == {new: 5}


@pytest.mark.parametrize("stale", ["removed", "restored", "vanished", "directory", "inaccessible"])
def test_stale_relink_leaves_settings_library_and_viewer_intact(window, stale, monkeypatch):
    old, new = window.old, window.new
    if stale == "removed":
        window.show_paths([window.other])
    elif stale == "restored":
        Path(old).touch()
    elif stale == "vanished":
        Path(new).unlink()
    elif stale == "directory":
        new = window.folder
    elif stale == "inaccessible":
        original = Path.stat

        def guarded_stat(path, *args, **kwargs):
            if str(path) == old:
                raise PermissionError
            return original(path, *args, **kwargs)

        monkeypatch.setattr(Path, "stat", guarded_stat)
    view = window.viewer
    before = view.model.images.copy()
    view.offline_paths.add(old)
    view.selected_tiles.add(old)
    user_setting_dict[_RATINGS] = {old: 4}
    image_index.set_note(old, "keep")

    window._apply_missing_replacements({old: new})

    assert user_setting_dict[_RATINGS] == {old: 4}
    assert image_index.get_note(old) == "keep" and image_index.get_note(new) == ""
    assert view.model.images == view._unfiltered_images == before
    assert view.offline_paths == view.selected_tiles == {old}
    assert not window.filtered and not window.cleared
    assert window.toasts == [(_NONE, 0)]


def test_same_name_batch_skips_ambiguous_pairs_and_counts_only_unique_matches(window):
    base = Path(window.folder) / "old"
    a = str(base / "a" / "alpha.png")
    b = str(base / "b" / "ALPHA.PNG")
    single = str(base / "beta.jpg")
    window.show_paths([a, b, single, window.other])
    user_setting_dict[_RATINGS] = {a: 1, b: 2, single: 4}

    window._batch_auto_match_missing()

    assert window.viewer.model.images == [a, b, window.other]
    assert user_setting_dict[_RATINGS] == {a: 1, b: 2, window.other: 4}
    assert window.toasts == [(_RELINKED, 1)]


def test_relocate_root_rechecks_paths_after_chooser(window, monkeypatch):
    old = Path(window.folder) / "old"
    old.mkdir()
    a, b, c = (old / name for name in ("alpha.png", "beta.jpg", "gamma.png"))
    paths = [str(a), str(b), str(c)]
    window.show_paths(paths)
    user_setting_dict[_RATINGS] = dict(zip(paths, [1, 2, 3], strict=True))

    def choose(*_args):
        a.touch()
        window.show_paths(paths[:2])
        return window.folder

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", choose)
    window._batch_relocate_root()

    assert window.viewer.model.images == [str(a), window.other]
    assert user_setting_dict[_RATINGS] == {str(a): 1, window.other: 2, str(c): 3}
    assert window.toasts == [(_RELINKED, 1)]


def test_relink_uses_the_indexed_spelling_of_an_existing_file(window):
    old, new = window.old, window.new
    window.show_paths([old, new])
    alternate = os.path.join(window.folder, ".", Path(new).name)
    user_setting_dict[_RATINGS] = {old: 5, new: 2}
    image_index.set_note(old, "take me")

    window._apply_missing_replacements({old: alternate})

    assert window.viewer.model.images == [new]
    assert user_setting_dict[_RATINGS] == {old: 5, new: 2}
    assert image_index.get_note(new) == "take me"


def test_unlisted_target_keeps_data_saved_with_native_separators(window):
    old, new = window.old, window.new
    user_setting_dict[_RATINGS] = {old: 5, new: 2}
    image_index.set_note(old, "original")
    image_index.set_note(new, "already saved")

    window._apply_missing_replacements({old: Path(new).as_posix()})

    assert window.viewer.model.images == [new]
    assert user_setting_dict[_RATINGS] == {old: 5, new: 2}
    assert image_index.get_note(new) == "already saved"


def test_relinking_many_issues_keeps_the_unresolved_row(window):
    panel = ImageIssuePanel(None)
    window.image_issue_panel = panel
    mapping = {str(Path(window.folder) / "gone" / Path(new).name): new
               for new in (window.new, window.other, window.current)}
    window.show_paths(list(mapping))
    try:
        for path in mapping:
            panel.add_issue(path, "missing")
        panel.add_issue(window.new, "failed to decode")
        model = panel._list.model()
        row = next(i for i in range(model.rowCount()) if panel._list.item(i).toolTip() == window.new)
        survivor = QPersistentModelIndex(model.index(row, 0))
        resets, inserts = QSignalSpy(model.modelReset), QSignalSpy(model.rowsInserted)

        window._apply_missing_replacements(mapping)

        assert panel.issue_count() == panel._list.count() == 1
        assert panel._list.item(0).toolTip() == window.new
        assert survivor == model.index(0, 0) and survivor.data(Qt.ItemDataRole.UserRole) == window.new
        assert resets.count() == inserts.count() == 0
    finally:
        panel.deleteLater()


@pytest.mark.parametrize("side", ["source", "destination"])
def test_relink_skips_paths_awaiting_deletion(window, side):
    old, new = window.old, window.new
    window.show_paths([window.other], [window.other, old, new])
    deleted = old if side == "source" else new
    window.viewer.undo_stack = [{"mode": "delete", "deleted_paths": [deleted]}]
    image_index.set_note(old, "saved")

    window._apply_missing_replacements({old: new})

    assert window.viewer._unfiltered_images == [window.other, old, new]
    assert image_index.get_note(old) == "saved"
    assert window.toasts == [(_NONE, 0)]


@pytest.mark.parametrize("mode", ["active", "grid", "preview"])
def test_only_the_open_deep_zoom_error_can_relink_an_unlisted_path(filtered_window, mode):
    window = filtered_window
    old, new = window.old, window.new
    window.show_paths([])
    view = window.viewer
    view._deep_zoom_error = (old, "missing")
    view._deep_zoom_path = old
    view.tile_grid_mode = mode == "grid"
    if mode == "preview":
        view.deep_zoom = object()
    loaded = []
    view.load_deep_zoom_image = loaded.append

    window._apply_missing_replacements({old: new})

    if mode == "active":
        assert view.model.images == view._unfiltered_images == [new]
        assert loaded == [new] and view._deep_zoom_error is None
    else:
        assert not view.model.images and not loaded
        assert window.toasts == [(_NONE, 0)]


def test_only_the_stale_texture_is_freed_under_the_viewer_context(window, monkeypatch):
    from Imervue.gpu_image_view import tile_textures

    old, new = window.old, window.new
    view = window.viewer
    view.tile_textures = {old: 101, new: 102}
    view._tile_tex_sizes = {old: 512, new: 256}
    view._vram_usage = 768
    view._current_gl_context = nullcontext
    deleted = []
    monkeypatch.setattr(tile_textures, "glDeleteTextures", deleted.extend)

    window._apply_missing_replacements({old: new})

    assert view.tile_textures == {new: 102}
    assert view._tile_tex_sizes == {new: 256}
    assert view._vram_usage == 256
    assert deleted == [101]


@pytest.mark.parametrize("inaccessible", [True, False])
def test_auto_match_never_picks_an_arbitrary_case_variant(window, monkeypatch, inaccessible):
    old = str(Path(window.folder) / "old" / "alpha.png")
    window.show_paths([old])
    variants = [Path(window.new), Path(window.folder) / "ALPHA.PNG"]
    variants[1].touch()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "iterdir", lambda _dir: iter(variants))
        if inaccessible:
            patch.setattr(Path, "is_file", lambda path: path.name != "ALPHA.PNG")
        window._batch_auto_match_missing()

    assert window.viewer.model.images == [old]
    assert window.toasts == [(_NONE, 0)]


def test_shift_selection_starts_at_the_relinked_tile(window):
    old, new, other, current = window.old, window.new, window.other, window.current
    window.show_paths([old, other, current])
    view = window.viewer
    view.selected_tiles = {old}
    view._selection_anchor = old

    window._apply_missing_replacements({old: new})
    selection, anchor = click_selection(view.selected_tiles, view.model.images, current,
                                        ctrl=False, shift=True, anchor=view._selection_anchor)

    assert selection == {new, other, current}
    assert anchor == new


def test_auto_match_needs_a_readable_folder(window, monkeypatch):
    monkeypatch.chdir(window.folder)
    assert auto_match_same_name(["old/alpha.png"], "") == {}

    def denied(_folder):
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr(Path, "iterdir", denied)
        assert auto_match_same_name(["old/alpha.png"], window.folder) == {}


def test_root_and_same_name_matches_dont_merge_notes_from_multiple_files(window):
    root = Path(window.folder)
    sources = [str(root / old / "alpha.png") for old in ("a", "b")]
    assert auto_match_same_name(sources, window.folder) == {}
    assert relocate_root(sources, str(root / "a"), window.folder) == {}


def test_manual_batch_skips_a_duplicate_target_even_with_different_spelling(window):
    old, new = window.old, window.new
    second = str(Path(window.folder) / "second.png")
    window.show_paths([old, second])
    alternate = os.path.join(window.folder, ".", Path(new).name)

    window._apply_missing_replacements({old: new, second: alternate})

    assert window.viewer.model.images == [old, second]
    assert window.toasts == [(_NONE, 0)]


@pytest.fixture
def filtered_window(window):
    view = window.viewer
    view.tile_grid_mode = False
    view.deep_zoom = None
    view.update = lambda: None
    view._current_path = lambda: view.model.images[view.current_index] if view.model.images else None
    return window


def test_removing_the_last_missing_row_clears_the_real_filtered_table(filtered_window):
    window = filtered_window
    assert window.viewer.model.images == [window.old]
    window._batch_remove_missing()
    assert window.viewer._unfiltered_images == window.viewer.model.images == []
    assert window.image_list_view.model().rowCount() == 0
    assert window.toasts == [("missing_batch_removed_done", 1)]


def test_current_image_keeps_its_occurrence_when_a_preceding_row_disappears(filtered_window):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([other, old, new, other])
    window.viewer.current_index = window.viewer.focused_tile_index = 3
    window._apply_missing_replacements({old: new})
    assert window.viewer.current_index == window.viewer.focused_tile_index == 2


def test_retrying_a_missing_photo_keeps_its_current_occurrence(filtered_window):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other, old])
    view = window.viewer
    view.current_index = 2
    view._deep_zoom_error = (old, "missing")
    loaded = []
    view.load_deep_zoom_image = loaded.append

    window._apply_missing_replacements({old: new})

    assert view.model.images == [new, other, new]
    assert view.current_index == 2
    assert loaded == [new]


def test_relink_does_not_override_a_newer_load_before_its_index_changes(filtered_window):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other, old, new])
    view = window.viewer
    view.current_index = 2
    view._deep_zoom_loading = other
    view._schedule_settle_refit = lambda: None

    window._apply_missing_replacements({old: new})

    assert view.model.images == [other, new]
    assert view._current_path() == view._deep_zoom_loading == other


@pytest.mark.parametrize("also_select", [None, "first", "other"])
@pytest.mark.parametrize("sorted_rows", [True, False])
def test_relink_selection_and_cursor_follow_the_second_occurrence(filtered_window, also_select, sorted_rows):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other, old])
    window.viewer.current_index = 2
    table = window.image_list_view
    model = table.model()
    if sorted_rows:
        table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    selection = table.selectionModel()
    flags = QItemSelectionModel.SelectionFlag
    if also_select:
        path = old if also_select == "first" else other
        row = next(i for i in range(3) if model.path_at(i) == path)
        selection.select(model.index(row, 0), flags.Select | flags.Rows)
    selection.setCurrentIndex(model.index(2, model.COL_NAME), flags.Select | flags.Rows)

    window._apply_missing_replacements({old: new})

    assert window.viewer.model.images == [new, other, new]
    assert window.viewer.current_index == 2
    second = 1 if sorted_rows else 2
    assert table.currentIndex().row() == second
    expected = {second}
    if also_select:
        expected.add(0 if also_select == "first" else (2 if sorted_rows else 1))
    assert {index.row() for index in selection.selectedRows()} == expected


@pytest.mark.parametrize("copies", [1, 2])
@pytest.mark.parametrize("sorted_rows", [False, True])
def test_duplicate_missing_rows_follow_only_the_first_existing_target(filtered_window, copies, sorted_rows):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other, old] + [new] * copies)
    window.viewer.current_index = 2
    table = window.image_list_view
    model = table.model()
    if sorted_rows:
        table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    second = max(i for i in range(model.rowCount()) if model.path_at(i) == old)
    selection = table.selectionModel()
    flags = QItemSelectionModel.SelectionFlag
    selection.setCurrentIndex(model.index(second, model.COL_NAME), flags.Select | flags.Rows)

    window._apply_missing_replacements({old: new})

    first = 0 if sorted_rows else 1
    assert window.viewer.model.images == [other] + [new] * copies
    assert window.viewer.current_index == 1
    assert [index.row() for index in selection.selectedRows()] == [first]
    assert table.currentIndex().row() == first


@pytest.mark.parametrize("mode", ["failed", "preview", "list"])
def test_only_open_zoom_retries_keep_a_filtered_out_replacement(filtered_window, mode):
    window = filtered_window
    old, new = window.old, window.new
    window.image_filter = SimpleNamespace(text=lambda: "gone")
    window.show_paths([old], [window.other, old])
    view = window.viewer
    if mode != "list":
        view._deep_zoom_path = old
        view._deep_zoom_error = (old, "missing")
    if mode == "preview":
        view.deep_zoom = object()
        view._clear_deep_zoom = lambda: None
    loaded = []
    view.load_deep_zoom_image = loaded.append

    window._apply_missing_replacements({old: new})

    assert view._unfiltered_images == [window.other, new]
    assert view.model.images == loaded == ([] if mode == "list" else [new])
    assert view._deep_zoom_error is None
    assert view._current_path() == (None if mode == "list" else new)


@pytest.mark.parametrize("loading", [True, False])
def test_relink_preserves_a_different_active_photo_or_newer_load(filtered_window, loading):
    window = filtered_window
    old, new, other = window.old, window.new, window.other
    window.show_paths([old, other])
    view = window.viewer
    view.current_index = 1
    view._deep_zoom_error = (old, "missing")
    view._deep_zoom_path = other
    view._deep_zoom_loading = other if loading else None
    view.deep_zoom = None if loading else object()
    view._schedule_settle_refit = lambda: None
    loaded = []
    view.load_deep_zoom_image = loaded.append

    window._apply_missing_replacements({old: new})

    assert view.model.images == [new, other]
    assert view._current_path() == other
    assert not loaded


def test_model_closed_during_chooser_cannot_move_saved_data(window):
    window.viewer.model = None
    user_setting_dict[_RATINGS] = {window.old: 5}
    window._apply_missing_replacements({window.old: window.new})
    assert user_setting_dict[_RATINGS] == {window.old: 5}
    assert window.toasts == [(_NONE, 0)]


def test_batch_remove_keeps_files_that_cannot_be_checked(window, monkeypatch):
    window.show_paths([window.old, window.new])
    stat = Path.stat

    def denied(path, *args, **kwargs):
        if str(path) == window.new:
            raise PermissionError
        return stat(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", denied)
        # Python 3.14's exists() asks the OS directly and returns False on access errors.
        patch.setattr(Path, "exists", lambda _path: False)
        window._batch_remove_missing()
    assert window.viewer._unfiltered_images == [window.new]
    assert window.toasts == [("missing_batch_removed_done", 1)]


@pytest.mark.parametrize("pick", [0, 1, 2, None, "failure", "menu", "parent"])
def test_batch_menu_releases_every_popup_and_dispatches_only_a_live_choice(qapp, monkeypatch, pick):
    calls = []

    class Host(QWidget, MainWindowMissingMixin):
        def _batch_auto_match_missing(self):
            calls.append(0)

        def _batch_remove_missing(self):
            calls.append(1)

        def _batch_relocate_root(self):
            calls.append(2)

    class Menu(QMenu):
        def exec(self, *_args):
            if pick == "failure":
                raise RuntimeError("menu failed")
            if pick in ("parent", "menu"):
                chosen = self.actions()[0]
                widget = self if pick == "menu" else self.parent()
                widget.deleteLater()
                QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)
                return chosen
            return self.actions()[pick] if pick is not None else None

    monkeypatch.setattr(main_window_missing, "QMenu", Menu)
    ui = Host()
    ui.missing_batch_button = QPushButton(ui)
    try:
        if pick == "failure":
            with pytest.raises(RuntimeError, match="menu failed"):
                ui._show_missing_batch_menu()
        else:
            ui._show_missing_batch_menu()
        assert calls == ([pick] if isinstance(pick, int) else [])
        if isValid(ui):
            for menu in ui.findChildren(Menu):
                QCoreApplication.sendPostedEvents(menu, QEvent.Type.DeferredDelete)
            assert not ui.findChildren(Menu)
    finally:
        if isValid(ui):
            ui.deleteLater()
