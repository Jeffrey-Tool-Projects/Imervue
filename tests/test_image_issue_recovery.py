"""Full-image and thumbnail recovery in the same issue panel, without a GL surface."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PySide6.QtCore import QMutex
from PySide6.QtWidgets import QFileDialog, QPushButton, QStackedWidget, QWidget

from Imervue.gpu_image_view import tile_loader, tile_loader_results
from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin
from Imervue.gpu_image_view.images.image_loader import LoadDeepZoomWorker
from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.prefetch_scheduler import PrefetchScheduler
from Imervue.gui.image_issue_panel import ImageIssuePanel
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.multi_language.language_wrapper import language_wrapper

_A, _B, _C, _D = ("a.jpg", "b.jpg", "c.jpg", "d.jpg")
_FULL = "Full image failed"
_THUMB = "Thumbnail failed"
_MISSING = "File not found"
_PIXELS = np.zeros((8, 8, 4), dtype=np.uint8)


class _Viewer(QWidget, DeepZoomLoadingMixin):
    def __init__(self, window):
        super().__init__()
        self.main_window = window
        self.model = ImageModel()
        self.model.set_images([_B, _A, _C, _D])
        self.current_index = 0
        self.tile_grid_mode = True
        self._deep_zoom_request_id = self._load_generation = 0
        self._deep_zoom_retry_counts = {}
        self.offline_paths = set()
        self.tile_errors = {}
        self.tile_cache = {}
        self.active_tile_workers = set()
        self.thumbnail_size = 32
        self.thumbnail_pool = SimpleNamespace(
            start=lambda worker: window.thumbnails.append(worker.path))
        self._tile_load_times = {}
        self._tile_max_dimensions = (0, 0)
        self._filmstrip_pending = set()
        self.grid_mutex = QMutex()
        self._overlay = Mock()
        self._progress_coalescer = Mock()
        self.enforce_memory_pressure = self._apply_initial_view = self._init_animation = Mock()
        self._prefetch_neighbors = self._update_status_info = Mock()
        self._notify_deep_zoom_displayed = self._notify_plugins_image_loaded = Mock()
        self._browse = Mock()
        self.active_deep_zoom_preview_worker = None
        self.loads = []

    def load_deep_zoom_image(self, path):
        visible = self.main_window._view_stack.currentWidget() is self and not self.tile_grid_mode
        self.loads.append((path, self.model.images[self.current_index], visible))
        self._deep_zoom_request_id += 1
        self._deep_zoom_loading = path
        self._deep_zoom_error = None
        self.tile_manager = None

    def fail(self, path, message=_FULL):
        self.main_window._on_list_activated(path)
        self._on_deep_zoom_failed(path, message, self._deep_zoom_request_id)

    def finish(self, path):
        self._on_deep_zoom_loaded(object(), path, self._deep_zoom_request_id)


class _Window(QWidget, MainWindowMissingMixin, MainWindowBrowseMixin):
    def __init__(self):
        super().__init__()
        self.viewer = _Viewer(self)
        self._view_stack = QStackedWidget(self)
        self._view_stack.addWidget(self.viewer)
        self.image_list_view = QWidget()
        self.image_list_view.refetch = Mock()
        self._view_stack.addWidget(self.image_list_view)
        self.image_issue_panel = ImageIssuePanel(self)
        self.thumbnails = []

    def retry(self):
        panel = self.image_issue_panel
        label = language_wrapper.language_word_dict.get("image_issues_retry", "Retry")
        next(btn for btn in panel.findChildren(QPushButton) if btn.text() == label).click()


@pytest.fixture
def window(qapp, monkeypatch):
    monkeypatch.setattr(tile_loader_results, "take_landed_signature", lambda _path: None)
    ui = _Window()
    try:
        yield ui
    finally:
        ui.deleteLater()


@pytest.mark.parametrize("route", ["wall", "filmstrip", "restore", "offline"])
def test_full_failure_survives_navigation_and_late_thumbnail_recovery(window, route):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_A)
    panel._list.setCurrentRow(0)
    item = panel._list.currentItem()
    window._on_list_activated(_B)
    view.finish(_B)
    if route == "offline":
        view.tile_cache[_A] = object()
        tile_loader.on_offline_scan_finished(view, {_A}, 0)
        tile_loader.on_offline_scan_finished(view, set(), 0)
    else:
        tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
        callback = {
            "wall": tile_loader.on_thumbnail_loaded,
            "filmstrip": tile_loader.on_filmstrip_thumbnail_loaded,
            "restore": tile_loader.add_thumbnail,
        }[route]
        callback(view, _PIXELS, _A, 0)
    assert panel._list.currentItem() is item and item.text().endswith(_FULL)
    assert panel.selected_paths() == [_A]
    window._view_stack.setCurrentIndex(1)
    view.tile_grid_mode = True
    window.retry()
    assert view.loads[-1] == (_A, _A, True)
    assert not window.thumbnails
    view.finish(_A)
    assert panel.issue_count() == 0


def test_dual_failure_retries_full_first_then_the_unresolved_thumbnail(window):
    view, panel = window.viewer, window.image_issue_panel
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    panel._list.setCurrentRow(0)
    item = panel._list.currentItem()
    view.fail(_A)
    view.loads.clear()
    window.retry()
    assert view.loads == [(_A, _A, True)] and not window.thumbnails
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    assert panel._list.currentItem() is item and item.text().endswith(_FULL)
    view.finish(_A)
    assert panel._list.currentItem() is item and item.text().endswith(_THUMB)
    window.retry()
    assert window.thumbnails == [_A] and len(view.loads) == 1


def test_explicit_window_clear_forgets_all_failures_for_one_path(window):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_A)
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    window.clear_image_issue(_A)
    assert panel.issue_count() == 0


def test_legacy_panel_receives_single_photo_reports_and_recoveries(window):
    view = window.viewer
    rows = {}
    window.image_issue_panel = SimpleNamespace(add_issue=rows.__setitem__, clear_issue=rows.pop)
    view.fail(_A)
    tile_loader.on_thumbnail_error(view, _B, _THUMB, 0)
    assert rows == {_A: _FULL, _B: _THUMB}
    window._on_list_activated(_A)
    view.finish(_A)
    assert rows == {_B: _THUMB}
    tile_loader.on_thumbnail_loaded(view, _PIXELS, _B, 0)
    assert not rows


def test_offline_sweep_cannot_resolve_either_decode_failure(window):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_A)
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    panel._list.setCurrentRow(0)
    item = panel._list.currentItem()
    view.tile_cache[_A] = _PIXELS
    tile_loader.on_offline_scan_finished(view, {_A}, 0)
    tile_loader.on_offline_scan_finished(view, set(), 0)
    assert item.text().endswith(_FULL)
    window.retry()
    view.finish(_A)
    assert panel._list.currentItem() is item and item.text().endswith(_THUMB)
    window.retry()
    assert window.thumbnails == [_A]


@pytest.mark.parametrize("clear_all", [True, False])
def test_cleared_photo_can_retry_a_new_thumbnail_issue_twice_without_opening_it(window, clear_all):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_A)
    view.fail(_B)
    panel.clear_issues([_A, _B] if clear_all else [_A])
    view.loads.clear()
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    panel._list.setCurrentRow(0)
    window.retry()
    window.retry()
    assert window.thumbnails == [_A]
    assert not view.loads
    assert panel.selected_paths() == [_A]


@pytest.mark.parametrize("prior_full_failure", [False, True])
@pytest.mark.parametrize("succeeds", [True, False])
def test_full_success_keeps_a_pending_thumbnail_retry_until_it_finishes(
        window, monkeypatch, prior_full_failure, succeeds):
    view, panel = window.viewer, window.image_issue_panel
    scheduled = []
    monkeypatch.setattr(tile_loader_results, "call_later", lambda _ms, _v, fn: scheduled.append(fn))
    if prior_full_failure:
        view.fail(_A)
    window._on_list_activated(_A)
    tile_loader.on_thumbnail_error(view, _A, "Resource busy", 0)
    panel._list.setCurrentRow(0)
    item = panel._list.currentItem()
    scheduled.pop()()
    assert window.thumbnails == [_A] and not view.tile_errors
    view.finish(_A)
    assert panel._list.currentItem() is item and panel.selected_paths() == [_A]
    assert item.text().endswith("Resource busy")
    if succeeds:
        tile_loader.on_thumbnail_loaded(view, _PIXELS, _A, 0)
        assert panel.issue_count() == 0
    else:
        tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
        assert panel._list.currentItem() is item and item.text().endswith(_THUMB)


def test_retry_skips_hidden_and_pending_paths_and_keeps_the_current_occurrence(window):
    view, panel = window.viewer, window.image_issue_panel
    for path in (_D, _C, _B, _A):
        view.fail(path)
    tile_loader.on_thumbnail_error(view, _B, _THUMB, 0)
    view.model.set_images([_C, _B, _C, _D])
    view.current_index = 2
    view.undo_stack = [{"mode": "delete", "deleted_paths": [_B]}]
    view.loads.clear()
    panel._list.selectAll()
    window.retry()
    assert view.loads == [(_C, _C, True)] and view.current_index == 2
    assert not window.thumbnails
    assert panel.selected_paths() == [_A, _B, _C, _D]


def test_mixed_retry_opens_one_full_photo_in_panel_order_and_all_other_thumbnails(window):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_B)
    view.fail(_A)
    for path in (_D, _C):
        tile_loader.on_thumbnail_error(view, path, _THUMB, 0)
    view.loads.clear()
    panel._list.selectAll()
    window.retry()
    assert view.loads == [(_A, _A, True)]
    assert window.thumbnails == [_C, _D]


@pytest.mark.parametrize("full_listed", [True, False])
def test_offline_retry_opens_a_photo_only_when_no_listed_full_failure_remains(window, full_listed):
    view, panel = window.viewer, window.image_issue_panel
    view.fail(_B)
    tile_loader.on_thumbnail_error(view, _A, _MISSING, 0)
    if not full_listed:
        view.model.set_images([_A])
    panel._list.selectAll()
    view.loads.clear()
    window.retry()
    expected = _B if full_listed else _A
    assert view.loads == [(expected, expected, True)]


@pytest.mark.parametrize("prefetch", ["cached", "running"])
def test_offline_retry_requires_a_fresh_load_then_allows_filmstrip_thumbnails(window, prefetch):
    view, panel = window.viewer, window.image_issue_panel
    view._prefetch = PrefetchScheduler(view)
    view._prefetch.store(_B, _PIXELS)
    if prefetch == "cached":
        view._prefetch.store(_A, _PIXELS)
    else:
        view._prefetch.workers[_A] = LoadDeepZoomWorker(_A)
    tile_loader.on_thumbnail_error(view, _A, _MISSING, 0)
    panel._list.selectAll()
    window.retry()
    assert not view._prefetch.has(_A) and not view._prefetch.has_worker(_A)
    assert view._prefetch.has(_B)
    view._on_deep_zoom_loaded(object(), _A, view._deep_zoom_request_id - 1)
    assert _A in view.offline_paths and panel.selected_paths() == [_A]
    view.finish(_A)
    assert _A not in view.offline_paths and panel.issue_count() == 0
    tile_loader.ensure_filmstrip_thumbnail(view, _A)
    assert window.thumbnails == [_A]


def test_prefetched_display_alone_cannot_resolve_an_offline_file(window):
    view, panel = window.viewer, window.image_issue_panel
    tile_loader.on_thumbnail_error(view, _A, _MISSING, 0)
    panel._list.selectAll()
    window._on_list_activated(_A)
    view._finalize_deep_zoom_display(_A)
    assert _A in view.offline_paths and panel.selected_paths() == [_A]


@pytest.mark.parametrize("thumbnail_failed", [False, True])
def test_offline_recovery_refreshes_cached_pixels_but_keeps_a_thumbnail_error(window, thumbnail_failed):
    view, panel = window.viewer, window.image_issue_panel
    view.tile_cache[_A] = object()
    view._filmstrip_thumb_cache = {_A: object()}
    view._tile_file_signatures = {_A: (1, 2, ".jpg")}
    tile_loader.on_thumbnail_error(view, _A, _MISSING, 0)
    if thumbnail_failed:
        view.fail(_A)
        tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    panel._list.selectAll()
    window.retry()
    view.finish(_A)
    assert _A not in view.offline_paths
    window.image_list_view.refetch.assert_called_once_with({_A})
    if thumbnail_failed:
        assert view.tile_errors == {_A: _THUMB} and not window.thumbnails
        assert panel.selected_paths() == [_A] and panel._list.item(0).text().endswith(_THUMB)
    else:
        assert window.thumbnails == [_A] and panel.issue_count() == 0
        assert not view._filmstrip_thumb_cache
        # The old tile's version protects it until the replacement actually arrives.
        assert view._tile_file_signatures == {_A: (1, 2, ".jpg")}
        view._tile_requests[_A].source_signature = (1, 3, ".jpg", (0, 7))
        tile_loader.on_thumbnail_loaded(view, _PIXELS, _A, 0)
        assert view.tile_cache[_A] is _PIXELS
        assert view._tile_file_signatures == {_A: (1, 3, ".jpg", (0, 7))}


def test_relocation_clears_both_failures_and_allows_a_new_thumbnail_at_the_old_path(
        window, monkeypatch, tmp_path):
    view, panel = window.viewer, window.image_issue_panel
    old = str(tmp_path / _A)
    replacement = tmp_path / _B
    replacement.touch()
    view.model.set_images([old])
    view.fail(old)
    tile_loader.on_thumbnail_error(view, old, _THUMB, 0)
    panel._list.selectAll()
    window._reapply_filter_preserving_current = Mock()
    monkeypatch.setattr("Imervue.gui.main_window_missing.relink_saved_data", Mock())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(replacement), ""))
    panel.relocate_selected()
    assert view.model.images == [str(replacement)]
    assert not view.tile_errors and panel.issue_count() == 0
    view.model.set_images([old, str(replacement)])
    tile_loader.on_thumbnail_error(view, old, _THUMB, 0)
    panel._list.selectAll()
    window.retry()
    assert window.thumbnails == [old]


def test_relink_rejects_same_message_from_a_new_failure_source(window, monkeypatch):
    view, panel = window.viewer, window.image_issue_panel
    tile_loader.on_thumbnail_error(view, _A, _THUMB, 0)
    panel._list.selectAll()
    window._apply_missing_replacements = Mock(return_value=True)

    def choose(*_args):
        view.fail(_A, _THUMB)
        return "replacement.jpg", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    panel.relocate_selected()
    window._apply_missing_replacements.assert_not_called()
    assert panel.selected_paths() == [_A]
