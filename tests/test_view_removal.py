"""Removing photos from this view keeps the surviving rows and their loaded images."""
from __future__ import annotations

from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QItemSelectionModel, QPersistentModelIndex, Qt
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QWidget

from Imervue.gpu_image_view import tile_loader
from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin
from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.prefetch_scheduler import PrefetchScheduler
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gpu_image_view.view_browse_actions import ViewBrowseActionsMixin
from Imervue.gpu_image_view.view_resources import ViewResourcesMixin
from Imervue.gui.image_filter_bar import ImageFilterBar
from Imervue.gui.image_issue_panel import ImageIssuePanel
from Imervue.gui.image_list_view import ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.image.browser_state import ImageMetadataIndex, remove_missing


class _View(ViewBrowseActionsMixin, ViewResourcesMixin, DeepZoomLoadingMixin):
    _current_gl_context = staticmethod(nullcontext)
    _animation = tile_manager = active_deep_zoom_worker = active_deep_zoom_preview_worker = None
    _deep_zoom_path = _deep_zoom_loading = _deep_zoom_error = deep_zoom = None
    _deep_zoom_request_id = 7
    _load_generation = 1
    tile_grid_mode = False
    focus_ring_visible = tile_selection_mode = True

    def __init__(self, window):
        self.main_window = window
        self.model = ImageModel()
        self.active_tile_workers = set()
        self.tile_cache = {}
        self._filmstrip_thumb_cache = {}
        self._filmstrip_pending = set()
        self._tile_load_times = {}
        self.tile_textures = {}
        self.undo_stack = []
        self._prefetch = PrefetchScheduler(self)
        self._shown_file_watch = Mock(path=None)
        self._schedule_settle_refit = Mock()
        self.load_deep_zoom_image = Mock()
        self.update = Mock()


class _Window(MainWindowMissingMixin, MainWindowFilterMixin, MainWindowFoldersMixin,
              MainWindowBrowseMixin, QWidget):
    _browse_mode = "list"

    def __init__(self, folder):
        super().__init__()
        self.a, self.b, self.c, self.bad = (
            str(Path(folder) / name) for name in ("alpha.png", "beta.jpg", "gamma.png", "bad.png")
        )
        self.viewer = _View(self)
        self._image_metadata_index = ImageMetadataIndex()
        self.image_list_view = ImageListView(self)
        self.image_issue_panel = ImageIssuePanel(self)
        self._toast_missing_result = Mock()
        self._filter_bar = ImageFilterBar(self)
        self.image_filter = self._filter_bar.filename
        self._update_filter_results = Mock(wraps=self._update_filter_results)

    def show_rows(self, paths, row=0, *, base=None, query=""):
        self.image_filter.setText(query)
        view = self.viewer
        view._unfiltered_images = list(base if base is not None else paths)
        view.model.set_images(paths)
        view.current_index = view.focused_tile_index = row
        view.selected_tiles = {paths[row]} if paths else set()
        view._selection_anchor = paths[row] if paths else None
        view._tile_queue = ThumbnailQueue(view.model.images, view._load_generation)
        self.refresh_list_view()

    def remove(self, entry, *paths):
        panel = self.image_issue_panel
        for path in paths:
            if path not in panel._issues:
                panel.add_issue(path, "failed")
        if entry == "batch":
            self._batch_remove_missing()
        else:
            for row in range(panel._list.count()):
                item = panel._list.item(row)
                item.setSelected(item.toolTip() in paths)
            panel.remove_selected()


@pytest.fixture
def window(qapp, image_folder, monkeypatch):
    monkeypatch.setattr(tile_loader, "_spawn_thumbnail_workers", lambda *_: None)
    ui = _Window(image_folder)
    try:
        yield ui
    finally:
        ui.viewer._prefetch.deleteLater()
        ui.image_list_view.deleteLater()
        ui.deleteLater()


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("mode", ["grid", "list", "zoom"])
def test_preceding_removal_keeps_the_second_occurrence_and_selection(window, entry, mode):
    a, b, bad = window.a, window.b, window.bad
    window.show_rows([a, bad, b, bad, a], 4)
    view = window.viewer
    view.tile_grid_mode = mode == "grid"
    if mode == "zoom":
        view.deep_zoom, view._deep_zoom_path = object(), a
    view.selected_tiles = {bad, b}
    view._selection_anchor = bad
    table = window.image_list_view
    model = table.model()
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    flags = QItemSelectionModel.SelectionFlag
    for row in (2, 1):
        table.selectionModel().setCurrentIndex(model.index(row, model.COL_NAME), flags.Select | flags.Rows)

    window.remove(entry, bad)

    assert view.model.images == view._unfiltered_images == [a, b, a]
    assert view.current_index == view.focused_tile_index == 2
    assert view.selected_tiles == {b} and view.tile_selection_mode
    assert view._selection_anchor is None
    assert table.selected_paths() == [a] and table.currentIndex().row() == 1
    view.load_deep_zoom_image.assert_not_called()
    window._update_filter_results.assert_called_once()
    if entry == "batch":
        window._toast_missing_result.assert_called_once_with("missing_batch_removed_done", 2)


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("mode", ["failed", "preview", "loading", "shown"])
def test_removing_zoom_target_opens_next_surviving_row(window, entry, mode):
    a, b, bad = window.a, window.b, window.bad
    window.show_rows([bad, a, bad, b], 2)
    view = window.viewer
    view._deep_zoom_path = view._shown_file_watch.path = bad
    if mode in ("failed", "preview"):
        view._deep_zoom_error = (bad, "missing")
    if mode in ("shown", "preview"):
        view.deep_zoom = object()
    if mode == "loading":
        view._deep_zoom_loading = bad
    request = view._deep_zoom_request_id
    worker = view.active_deep_zoom_worker = Mock()

    window.remove(entry, bad)

    assert view._current_path() == b and view.focused_tile_index == 1
    assert not view.tile_grid_mode and not view.selected_tiles and not view.tile_selection_mode
    assert view._deep_zoom_error is view._deep_zoom_path is view._deep_zoom_loading is None
    worker.abort.assert_called_once()
    view._shown_file_watch.follow.assert_called_once_with(None)
    view.model.set_images([a, b, bad])
    view._retry_deep_zoom_if_current(bad, request)
    view.load_deep_zoom_image.assert_called_once_with(b)


@pytest.mark.parametrize("entry", ["batch", "panel"])
def test_last_filtered_failure_returns_to_wall_without_restoring_hidden_or_pending(window, entry):
    bad, a, b = window.bad, window.a, window.b
    window.show_rows([bad], base=[a, b, bad], query="png")
    view = window.viewer
    pending = {"mode": "delete", "deleted_paths": [a]}
    view.undo_stack.append(pending)
    view._deep_zoom_error = (bad, "offline")
    view._deep_zoom_path = bad
    request = view._deep_zoom_request_id

    window.remove(entry, bad)

    assert view._unfiltered_images == [a, b] and view.undo_stack == [pending]
    assert not view.model.images and view.current_index == 0
    assert view.focused_tile_index == -1 and not view.focus_ring_visible
    assert view.tile_grid_mode and view._deep_zoom_error is view._deep_zoom_path is None
    assert window.image_list_view.model().rowCount() == 0
    view.model.set_images([bad])
    view._retry_deep_zoom_if_current(bad, request)
    view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("entry", ["batch", "panel"])
def test_newer_load_survives_an_error_for_the_removed_path(window, entry):
    bad, a, b = window.bad, window.a, window.b
    window.show_rows([bad, a, b])
    view = window.viewer
    view._deep_zoom_error = (bad, "missing")
    view._deep_zoom_path = view._deep_zoom_loading = view._shown_file_watch.path = b
    request = view._deep_zoom_request_id
    worker = view.active_deep_zoom_worker = Mock()

    window.remove(entry, bad)

    assert view._deep_zoom_error is None
    assert view._current_path() == view._deep_zoom_loading == b
    assert view._deep_zoom_request_id == request
    view._shown_file_watch.follow.assert_not_called()
    worker.abort.assert_not_called()
    view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("mode", ["shown", "loading", "failed"])
def test_removing_another_row_preserves_the_open_photo_outside_the_filter(window, entry, mode):
    a, outside, bad = window.a, window.b, window.bad
    hidden = str(Path(a).with_name("delta.bmp"))
    window.show_rows([a, outside, bad, hidden, window.c], 1, query="png")
    view = window.viewer
    pending = {"mode": "delete", "deleted_paths": [window.c]}
    view.undo_stack.append(pending)
    window._reapply_filter_preserving_current()
    assert view.model.images == [a, outside, bad]
    window._update_filter_results.reset_mock()
    if mode == "shown":
        view.deep_zoom, view._deep_zoom_path = object(), outside
    elif mode == "loading":
        view._deep_zoom_loading = outside
        view._deep_zoom_error = (bad, "old failure")
    else:
        view._deep_zoom_error = (outside, "failed")
    view.current_index = 0
    request = view._deep_zoom_request_id

    window.remove(entry, bad)

    assert view.model.images == [a, outside]
    assert view._current_path() == outside and view.focused_tile_index == 1
    assert view.selected_tiles == {outside}
    assert view.undo_stack == [pending] and view._unfiltered_images == [a, outside, hidden, window.c]
    assert view._deep_zoom_request_id == request and not view.tile_grid_mode
    assert view._deep_zoom_error == ((outside, "failed") if mode == "failed" else None)
    assert view._schedule_settle_refit.call_count == (0 if mode == "failed" else 1)
    assert window.image_filter.text() == "png"
    assert "1 / 3" in window._filter_bar.summary.text()
    assert not window._filter_bar.retained.isHidden()
    view.load_deep_zoom_image.assert_not_called()
    window._update_filter_results.assert_called_once_with([a, outside, hidden], [a], current=outside)


@pytest.mark.parametrize("entry", ["batch", "panel"])
def test_removing_the_retained_photo_opens_only_a_matching_neighbour(window, entry):
    a, outside, c = window.a, window.b, window.c
    hidden = str(Path(a).with_name("delta.bmp"))
    window.show_rows([a, outside, hidden, c], 1, query="png")
    window._reapply_filter_preserving_current()
    view = window.viewer
    assert view.model.images == [a, outside, c]
    window._update_filter_results.reset_mock()
    view._deep_zoom_path = outside
    view.deep_zoom = object()
    if entry == "batch":
        Path(outside).unlink()

    window.remove(entry, outside)

    assert view.model.images == [a, c] and view._current_path() == c
    assert view.focused_tile_index == 1
    assert not window._retained_filter_path and window._filter_bar.retained.isHidden()
    view.load_deep_zoom_image.assert_called_once_with(c)
    window._update_filter_results.assert_called_once_with([a, hidden, c], [a, c])


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("destination", ["unchanged", "matching", "retained"])
def test_retained_notice_follows_the_viewed_photo_after_removal(window, entry, destination):
    a, outside, bad = window.a, window.b, window.bad
    paths = {
        "unchanged": [a, outside, bad],
        "matching": [outside, bad, a],
        "retained": [a, bad, outside],
    }[destination]
    window.show_rows(paths, paths.index(outside), query="png")
    window._reapply_filter_preserving_current()
    assert not window._filter_bar.retained.isHidden()

    view = window.viewer
    current = a if destination == "unchanged" else bad
    view.current_index = paths.index(current)
    view._deep_zoom_path = current
    window.filename_label = Mock()
    window.exif_sidebar = Mock()
    window._on_viewer_filename_changed(Path(current).name)
    assert window._filter_bar.retained.isHidden()
    view.deep_zoom = object()

    window.remove(entry, bad)

    expected = outside if destination == "retained" else a
    assert view._current_path() == expected
    assert window._retained_filter_path == outside
    assert "1 / 2" in window._filter_bar.summary.text()
    assert window._filter_bar.retained.isHidden() == (expected != outside)


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("mode", ["grid", "shown", "loading"])
def test_query_result_keeps_its_order_and_duplicate_focus_after_removal(window, entry, mode):
    a, hidden, c, bad = window.a, window.b, window.c, window.bad
    pending = str(Path(a).with_name("delta.bmp"))
    base = [hidden, bad, a, pending, c, c]
    window.show_rows([c, bad, pending, a, c], 4, base=base)
    view = window.viewer
    view.tile_grid_mode = mode == "grid"
    view.undo_stack = [{"mode": "delete", "deleted_paths": [pending]}]
    view.selected_tiles.update([a, bad, pending])
    view.tile_cache = dict.fromkeys(base, 1)
    if mode == "shown":
        view.deep_zoom, view._deep_zoom_path = object(), c
    elif mode == "loading":
        view._deep_zoom_loading = c

    window.remove(entry, bad)

    assert view.model.images == [c, a, c]
    assert view._unfiltered_images == [hidden, a, pending, c, c]
    assert view._tile_queue.images is view.model.images
    assert view.current_index == view.focused_tile_index == 2
    assert view.selected_tiles == {a, c} and view._selection_anchor == c
    assert view.tile_grid_mode == (mode == "grid")
    assert set(view.tile_cache) == {hidden, a, pending, c}
    assert window.image_list_view.model().rowCount() == 3
    assert "3 / 4" in window._filter_bar.summary.text()
    window._update_filter_results.assert_called_once()
    view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("result", ["empty", "last", "neighbour"])
def test_failed_query_target_cannot_open_a_hidden_photo(window, entry, result):
    hidden, bad, c = window.a, window.bad, window.c
    visible = [] if result == "empty" else [bad]
    if result == "neighbour":
        visible.append(c)
    window.show_rows(visible, base=[hidden, bad, window.b, c])
    view = window.viewer
    if visible:
        view._deep_zoom_path = bad
        view._deep_zoom_error = (bad, "missing")

    window.remove(entry, bad)

    expected = [c] if result == "neighbour" else []
    assert view.model.images == expected and view.current_index == 0
    assert view.focused_tile_index == (0 if expected else -1)
    assert view.tile_grid_mode == (not expected)
    assert window.image_list_view.model().rowCount() == len(expected)
    assert f"{len(expected)} / 3" in window._filter_bar.summary.text()
    if expected:
        view.load_deep_zoom_image.assert_called_once_with(c)
    else:
        view.load_deep_zoom_image.assert_not_called()


@pytest.mark.parametrize("entry", ["batch", "panel"])
@pytest.mark.parametrize("mode", ["failed", "loading", "shown", "removed"])
def test_empty_result_keeps_an_unlisted_zoom_until_its_own_removal(window, entry, mode):
    bad = window.bad
    window.tree = Mock()
    window.tree._tree_state.root = str(Path(bad).parent)
    window.show_rows([], base=[bad])
    view = window.viewer
    target = bad if mode == "removed" else str(Path(bad).with_name("unlisted.jpg"))
    view._deep_zoom_path = target
    if mode == "loading":
        view._deep_zoom_loading = target
    elif mode == "shown":
        view.deep_zoom = object()
    else:
        view._deep_zoom_error = (target, "offline")
        window.image_issue_panel.add_issue(target, "offline")
    request = view._deep_zoom_request_id

    window.remove(entry, bad)

    assert view.model.images == view._unfiltered_images == []
    assert view.current_index == 0 and view.focused_tile_index == -1
    view.load_deep_zoom_image.assert_not_called()
    if mode == "removed":
        assert view.tile_grid_mode and view._deep_zoom_error is view._deep_zoom_path is None
        assert not window._missing_candidates()
    else:
        assert not view.tile_grid_mode and view._deep_zoom_path == target
        assert view._deep_zoom_request_id == request
        if mode == "failed":
            assert window._missing_candidates() == [target]
            assert window.image_issue_panel.issue_count() == 1


@pytest.mark.parametrize("entry", ["batch", "panel"])
def test_only_matching_thumbnail_workers_stop(window, entry):
    bad, a = window.bad, window.a
    window.show_rows([bad, a], 1)
    view = window.viewer
    stopped, live = Mock(path=bad), Mock(path=a)
    view.active_tile_workers.update((stopped, live))
    view._tile_queue.started(bad, stopped)
    view._tile_queue.started(a, live)

    window.remove(entry, bad)

    assert view.active_tile_workers == {live}
    assert view._tile_queue.active == {a: live}
    stopped.abort.assert_called_once()
    live.abort.assert_not_called()


def test_batch_without_removable_rows_leaves_the_view_untouched(window):
    bad, a = window.bad, window.a
    window.show_rows([a, a], 1, base=[a, bad, a])
    view = window.viewer
    view.undo_stack = [{"mode": "delete", "deleted_paths": [bad]}]
    view.tile_errors = {bad: "pending", a: "busy"}
    window.image_issue_panel.add_issue(bad, "pending")

    window._batch_remove_missing()

    assert view.model.images == [a, a] and view._unfiltered_images == [a, bad, a]
    assert view.current_index == view.focused_tile_index == 1
    assert view.tile_errors == {bad: "pending", a: "busy"}
    assert window.image_issue_panel.issue_count() == 1
    window._update_filter_results.assert_not_called()
    window._toast_missing_result.assert_called_once_with("missing_batch_removed_done", 0)


def test_error_alone_identifies_the_last_photo_even_when_the_cursor_moved(window):
    a, b, bad = window.a, window.b, window.bad
    window.show_rows([a, b, bad], 0)
    view = window.viewer
    view._deep_zoom_error = (bad, "missing")

    window.remove("panel", bad)

    assert view._current_path() == b and view.focused_tile_index == 0
    view.load_deep_zoom_image.assert_called_once_with(b)


@pytest.mark.parametrize("entry", ["batch", "panel"])
def test_only_removed_paths_leave_caches_queue_and_panel(window, entry):
    a, b, c, bad = window.a, window.b, window.c, window.bad
    window.show_rows([bad, a, c], 1, base=[bad, a, b, c], query="png")
    view = window.viewer
    index = window._image_metadata_index
    index.prime([a, b, c])
    original = Path(b).read_bytes()
    if entry == "batch":
        Path(b).unlink()
    panel = window.image_issue_panel
    panel.add_issue(c, "busy")
    model = panel._list.model()
    survivor = QPersistentModelIndex(model.index(0, 0))
    panel.add_issue(bad, "missing")
    panel.add_issue(b, "broken")
    paths = {bad, a, b, c}
    view.tile_cache = dict.fromkeys(paths, 1)
    view._filmstrip_thumb_cache = view.tile_cache.copy()
    view._deep_zoom_retry_counts = view.tile_cache.copy()
    view._tile_retry_counts = view.tile_cache.copy()
    view.tile_errors = dict.fromkeys([bad, b, c, "other"], "error")
    view.offline_paths = {bad, b, "other"}
    view._tile_queue.requested.update(paths)
    for path in paths:
        view._tile_queue.request(path)
        view._prefetch.cache[path] = object()
    removed_worker = view._prefetch.workers[b] = Mock(path=b)
    live_worker = view._prefetch.workers[c] = Mock(path=c)
    view._on_prefetch_loaded = Mock()
    resets, inserts = QSignalSpy(model.modelReset), QSignalSpy(model.rowsInserted)

    window.remove(entry, bad, b)

    assert view._unfiltered_images == view.model.images == [a, c]
    assert view._selection_anchor == a
    assert set(view.tile_cache) == set(view._filmstrip_thumb_cache) == {a, c}
    assert set(view._deep_zoom_retry_counts) == set(view._tile_retry_counts) == {a, c}
    assert view.offline_paths == {"other"} and set(view.tile_errors) == {c, "other"}
    assert view._tile_queue.requested == set(view._tile_queue.urgent) == {a, c}
    assert view._tile_queue.images is view.model.images
    assert view._tile_queue.positions == {a: 0, c: 1}
    assert index.peek(b) is None and index.peek(a) is not None
    assert set(view._prefetch.cache) == {a, c}
    live_worker.abort.assert_not_called()
    removed_worker.abort.assert_called_once()
    view._prefetch._on_completed(removed_worker, object(), "")
    view._on_prefetch_loaded.assert_not_called()
    assert panel.issue_count() == 1 and panel._list.item(0).toolTip() == c
    assert survivor == model.index(0, 0) and survivor.data(Qt.ItemDataRole.UserRole) == c
    assert resets.count() == inserts.count() == 0
    if entry == "panel":
        assert Path(b).read_bytes() == original


def test_missing_scan_checks_each_distinct_path_once_and_keeps_locked_rows(window, monkeypatch):
    a, b, bad = window.a, window.b, window.bad
    calls = Counter()
    stat = Path.stat

    def check(path, *args, **kwargs):
        calls[str(path)] += 1
        if str(path) == b:
            raise PermissionError
        return stat(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", check)
        assert remove_missing(iter([a, bad, b, a, b, bad])) == [a, b, a, b]
    assert calls == {a: 1, b: 1, bad: 1}
