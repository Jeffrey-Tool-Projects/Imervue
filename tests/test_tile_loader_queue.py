"""Loading and cancellation use bounded viewport jobs, including filmstrip retries."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QMutex

from Imervue.gpu_image_view import tile_loader, tile_loader_offline, tile_loader_results
from Imervue.gpu_image_view.tile_viewport import viewport_for
from tests.test_tile_loader import _FakePoolClass, _FakeWorker, _fake_view

_PHOTO = "photo.png"
_OLD = (10, 20, ".png", (0, 1))
_NEW = (10, 20, ".png", (0, 2))


@pytest.fixture
def queued_view(monkeypatch):
    _FakeWorker.created = []
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view([str(i) for i in range(100_000)])
    view.width = lambda: 500
    view.height = lambda: 300
    view.devicePixelRatio = lambda: 1.
    view.tile_scale = 1.
    view.tile_padding = 8
    view.grid_offset_x = 0.
    view.grid_offset_y = -5_400_000.
    view.grid_mutex = QMutex()
    view.thumbnail_pool.maxThreadCount = lambda: 2
    view._tile_max_dimensions = (0, 0)
    view.tile_grid_mode = True
    view._on_thumbnail_error = lambda path, message, gen: tile_loader.on_thumbnail_error(
        view, path, message, gen)
    tile_loader._spawn_thumbnail_workers(view, 1)
    return view


def _finish(view, worker):
    array = np.ones((20, 32, 4), dtype=np.uint8)
    for callback in tuple(worker.signals.finished.connected):
        callback(array, worker.path, worker.generation)


@pytest.fixture
def rewrite_view(monkeypatch, qapp):
    monkeypatch.setattr(_FakeWorker, "created", [])
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    monkeypatch.setattr(tile_loader, "QThreadPool", _FakePoolClass)
    monkeypatch.setattr(_FakePoolClass, "started", [])
    monkeypatch.setattr(tile_loader_offline, "file_signature", lambda _path: _NEW)
    view = _fake_view([_PHOTO], cache={_PHOTO: "old"})
    view.grid_mutex = QMutex()
    view.thumbnail_pool.maxThreadCount = lambda: 1
    view.tile_grid_mode = True
    view._tile_file_signatures[_PHOTO] = _OLD
    view._on_offline_scan_finished = lambda *args: tile_loader.on_offline_scan_finished(view, *args)
    return view


def _sweep(view):
    tile_loader.tick_offline_sweep(view)
    worker = _FakePoolClass.started.pop()
    worker.run()
    return worker._known


@pytest.mark.parametrize("managed", [False, True])
def test_slow_refresh_keeps_the_displayed_version_and_finishes_once(rewrite_view, managed):
    view = rewrite_view
    if managed:
        view.model.images.append("busy")
        tile_loader._spawn_thumbnail_workers(view, 1)
    assert _sweep(view) == {_PHOTO: _OLD}
    if managed:
        assert _PHOTO in view._tile_queue.urgent and _PHOTO not in view._tile_requests
        assert _PHOTO not in _sweep(view)
        _finish(view, view._tile_queue.active["busy"])
    worker = view._tile_requests[_PHOTO]
    assert _PHOTO not in _sweep(view)
    assert view.tile_cache[_PHOTO] == "old" and view._tile_file_signatures[_PHOTO] == _OLD
    worker.source_signature = _NEW
    _finish(view, worker)
    assert _sweep(view)[_PHOTO] == _NEW
    assert view.tile_cache[_PHOTO][0, 0, 0] == 1
    assert not view.active_tile_workers and not view._tile_requests
    assert sum(w.path == _PHOTO for w in view.thumbnail_pool.started) == 1


def test_offline_recovery_publishes_the_new_version_before_callbacks(rewrite_view, monkeypatch):
    view = rewrite_view
    _sweep(view)
    worker = view._tile_requests[_PHOTO]
    with monkeypatch.context() as patch:
        patch.setattr(tile_loader_offline, "file_signature", lambda _path: None)
        _sweep(view)
    assert view.offline_paths == {_PHOTO}
    versions = []
    view.main_window.refetch_list_rows = lambda _paths: versions.append(
        view._tile_file_signatures[_PHOTO])
    worker.source_signature = _NEW
    _finish(view, worker)
    assert versions == [_NEW] and not view.offline_paths


def test_late_worker_cannot_replace_the_new_preview_signature(rewrite_view):
    view = rewrite_view
    _sweep(view)
    stale = view._tile_requests[_PHOTO]
    stale.source_signature = _OLD
    fresh = _FakeWorker(_PHOTO, 32, 1)
    fresh.source_signature = _NEW
    tile_loader.track_tile_worker(view, fresh, mode="wall")
    _finish(view, fresh)
    pixels = view.tile_cache[_PHOTO]
    _finish(view, stale)
    assert view.tile_cache[_PHOTO] is pixels
    assert view._tile_file_signatures == {_PHOTO: _NEW}
    assert not view._tile_requests and not view.active_tile_workers


@pytest.mark.parametrize(("message", "attempts"), [("resource busy", 3), ("bad pixels", 1)])
def test_refresh_failures_obey_backoff_and_wait_for_an_explicit_retry(
        rewrite_view, monkeypatch, message, attempts):
    view = rewrite_view
    retries = []
    monkeypatch.setattr(tile_loader_results, "call_later",
                        lambda _delay, _owner, callback: retries.append(callback))
    tile_loader._spawn_thumbnail_workers(view, 1)
    _sweep(view)
    for attempt in range(attempts):
        worker = view._tile_requests[_PHOTO]
        tile_loader.on_thumbnail_error(view, _PHOTO, message, 1)
        tile_loader.discard_tile_worker(view, worker)
        assert _PHOTO not in _sweep(view)
        assert not view.active_tile_workers and view._tile_file_signatures[_PHOTO] == _OLD
        if attempt + 1 < attempts:
            retries.pop()()
    assert not retries and view.tile_errors == {_PHOTO: message}
    tile_loader._retry_thumbnail(view, _PHOTO, 1)
    worker = view._tile_requests[_PHOTO]
    worker.source_signature = _NEW
    _finish(view, worker)
    assert _sweep(view) == {_PHOTO: _NEW}
    assert not view.tile_errors and not view.active_tile_workers


class _ObservedCache(dict):
    def __init__(self):
        super().__init__()
        self.probes = []

    def __contains__(self, path):
        self.probes.append(path)
        return super().__contains__(path)


@pytest.mark.parametrize("index", [0, 50_000, 100_000])
def test_inserting_into_a_large_wall_only_probes_requested_thumbnails(
        queued_view, monkeypatch, index):
    view = queued_view
    queue = view._tile_queue
    active = queue.active.copy()
    queue.request("99999", filmstrip=True)
    cache = view.tile_cache = _ObservedCache()
    view.focused_tile_index = 90_000
    view.selected_tiles = {"450", "90000", "stale"}
    paths = view.model.images.copy()
    paths.insert(index, "inserted")
    swept = []
    monkeypatch.setattr(tile_loader, "start_offline_sweep", swept.append)

    tile_loader.sync_tile_grid_incremental(view, paths)

    assert view._load_generation == 1 and view._tile_queue is queue
    assert queue.images is view.model.images and queue.images is not paths
    assert queue.active == active and queue.urgent["99999"] == "filmstrip"
    assert queue.positions["inserted"] == index
    assert view.focused_tile_index == queue.positions["90000"] == paths.index("90000")
    assert view.selected_tiles == {"450", "90000"}
    visible = {paths[i] for i in viewport_for(view).indices(buffer=0)}
    assert queue.requested == visible | set(active) | {"99999"}
    assert len(cache.probes) <= 2 * len(queue.requested)
    assert set(cache.probes) <= queue.requested
    assert (view._tile_load_count, view._tile_load_total) == (0, len(queue.requested))
    assert swept == [view]


def test_append_keeps_progress_local_to_the_current_wall(monkeypatch):
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    cache = _ObservedCache()
    view = _fake_view(["ready", "broken", "offline", "loading"], cache=cache)
    cache["ready"] = object()
    view.tile_errors["broken"] = "bad pixels"
    view.offline_paths.add("offline")
    tile_loader._spawn_thumbnail_workers(view, 1)
    cache.probes.clear()
    tile_loader.sync_tile_grid_incremental(view, [*view.model.images, *map(str, range(1000))])
    assert set(cache.probes) <= view._tile_queue.requested
    assert (view._tile_load_count, view._tile_load_total) == (3, 4)
    assert [w.path for w in view.thumbnail_pool.started] == ["loading"]


def test_append_after_a_same_length_legacy_edit_rebuilds_the_actual_order(monkeypatch):
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view(["a", "b", "c"], cache={"a": 1, "b": 2, "c": 3})
    tile_loader._spawn_thumbnail_workers(view, 1)
    view.model.images[:] = ["c", "changed", "a"]
    view.focused_tile_index = 2
    view.selected_tiles = {"changed", "b"}
    tile_loader.sync_tile_grid_incremental(view, [*view.model.images, "c", "d"])
    assert view._tile_queue.positions == {"c": 0, "changed": 1, "a": 2, "d": 4}
    assert view.focused_tile_index == 2 and view.selected_tiles == {"changed"}


@pytest.mark.parametrize("change", ["reorder", "append", "replace"])
def test_sync_with_an_already_edited_model_repairs_stale_indices_without_new_jobs(
        monkeypatch, change):
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view(["a", "b", "c"])
    tile_loader._spawn_thumbnail_workers(view, 1)
    queue = view._tile_queue
    workers = list(view.thumbnail_pool.started)
    if change == "reorder":
        view.model.images.reverse()
    elif change == "append":
        view.model.images.append("d")
    else:
        view.model.set_images(["c", "a", "b"])
    tile_loader.sync_tile_grid_incremental(view, view.model.images)
    assert view._tile_queue is queue and queue.images is view.model.images
    assert queue.positions == {path: index for index, path in enumerate(view.model.images)}
    assert view.thumbnail_pool.started == workers


def test_many_insertions_and_duplicate_paths_keep_their_first_index_and_workers(monkeypatch):
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view(["a", "b", "c", "c"])
    tile_loader._spawn_thumbnail_workers(view, 1)
    running = view._tile_queue.active.copy()
    view.focused_tile_index = 3
    view.selected_tiles = {"b", "c"}
    paths = ["c", "a", "x", "b", "y", "c"]
    tile_loader.sync_tile_grid_incremental(view, paths)
    assert view._load_generation == 1 and view.model.images == paths
    assert view._tile_queue.positions == {"c": 0, "a": 1, "x": 2, "b": 3, "y": 4}
    assert view.focused_tile_index == 0 and view.selected_tiles == {"b", "c"}
    assert all(view._tile_queue.active[p] is w for p, w in running.items())


def test_larger_list_can_also_rename_or_remove_paths_in_original_order(monkeypatch):
    from Imervue.gpu_image_view import tile_loader_sync

    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view(["same", "b", "a", "gone"], cache={"same": 0, "b": 1, "a": 2, "gone": 3})
    tile_loader._spawn_thumbnail_workers(view, 1)
    view.selected_tiles = {"a", "gone"}
    view._tile_file_signatures = {"a": (1, 2, ".jpg"), "b": (1, 2, ".jpg"), "gone": (4, 5, ".jpg")}
    checked = []

    def signature(path):
        checked.append(path)
        return (1, 2, ".jpg") if path.startswith("renamed") else None

    monkeypatch.setattr(tile_loader_sync, "file_signature", signature)
    tile_loader.sync_tile_grid_incremental(view, ["same", "renamed-y", "renamed-x", "new", "extra"])
    assert checked == ["renamed-y", "renamed-x", "new", "extra"]
    assert view._load_generation == view._tile_queue.generation == 2
    assert view.tile_cache == {"same": 0, "renamed-y": 1, "renamed-x": 2}
    assert view.selected_tiles == {"renamed-x"}


def test_hundred_thousand_paths_create_only_worker_slots_for_visible_buffer(queued_view):
    view = queued_view
    assert len(_FakeWorker.created) == 2
    assert len(view.active_tile_workers) == 2
    assert all(18_000 < int(worker.path) < 20_000 for worker in view.active_tile_workers)
    assert view._tile_load_total <= 10
    for worker in tuple(view.active_tile_workers):
        _finish(view, worker)
    assert len(view.active_tile_workers) <= 2
    assert len(_FakeWorker.created) <= 4


def test_pan_promotes_new_viewport_before_unstarted_old_rows(queued_view):
    view = queued_view
    old = list(view.active_tile_workers)
    view.grid_offset_y = 0
    tile_loader.pump_thumbnail_workers(view)
    assert len(_FakeWorker.created) == 2
    _finish(view, old[0])
    assert int(_FakeWorker.created[-1].path) < 10
    assert len(view.active_tile_workers) == 2


def test_completed_viewport_does_not_backfill_unvisited_library(queued_view):
    view = queued_view
    for _ in range(20):
        for worker in tuple(view.active_tile_workers):
            _finish(view, worker)
    assert not view.active_tile_workers
    assert len(_FakeWorker.created) <= 10
    assert view._tile_load_count == view._tile_load_total


def test_filmstrip_attaches_to_existing_decode_without_a_duplicate(queued_view):
    view = queued_view
    worker = next(iter(view.active_tile_workers))
    tile_loader.ensure_filmstrip_thumbnail(view, worker.path)
    assert worker.path in view._filmstrip_pending
    _finish(view, worker)
    assert worker.path not in view._filmstrip_pending
    assert sum(w.path == worker.path for w in _FakeWorker.created) == 1


def test_explicit_filmstrip_path_outside_wall_gets_next_free_slot(queued_view):
    view = queued_view
    tile_loader.ensure_filmstrip_thumbnail(view, "99999")
    worker = next(iter(view.active_tile_workers))
    _finish(view, worker)
    requested = _FakeWorker.created[-1]
    assert requested.path == "99999"
    _finish(view, requested)
    assert "99999" in view.tile_cache
    assert "99999" not in view._filmstrip_pending


def test_retired_generation_completion_cannot_pump_new_queue(queued_view):
    view = queued_view
    old = list(view.active_tile_workers)
    view.active_tile_workers.clear()
    view._tile_queue = None
    view._load_generation += 1
    _finish(view, old[0])
    assert not view.tile_cache
    assert len(_FakeWorker.created) == 2


def test_old_filmstrip_result_does_not_clear_current_generation_marker(queued_view):
    view = queued_view
    worker = next(iter(view.active_tile_workers))
    tile_loader.ensure_filmstrip_thumbnail(view, worker.path)
    tile_loader.on_filmstrip_thumbnail_loaded(view, object(), worker.path, 0)
    assert worker.path in view._filmstrip_pending
    assert worker.path not in view.tile_cache
    _finish(view, worker)
    assert worker.path not in view._filmstrip_pending


def test_force_retry_preserves_valid_cache_until_new_result_and_deduplicates(queued_view):
    view = queued_view
    view.tile_cache["99999"] = np.zeros((20, 32, 4), dtype=np.uint8)
    view.tile_errors["99999"] = "failed"
    tile_loader._retry_thumbnail(view, "99999", 1)
    tile_loader._retry_thumbnail(view, "99999", 1)
    assert view.tile_cache["99999"][0, 0, 0] == 0
    _finish(view, next(iter(view.active_tile_workers)))
    worker = _FakeWorker.created[-1]
    assert worker.path == "99999"
    _finish(view, worker)
    assert view.tile_cache["99999"][0, 0, 0] == 1
    assert sum(w.path == "99999" for w in _FakeWorker.created) == 1


def test_preset_batch_evicts_once_without_queuing_cold_paths(queued_view, monkeypatch):
    from Imervue.gpu_image_view import tile_textures
    from Imervue.gpu_image_view.view_recipe import ViewRecipeMixin

    view = queued_view
    view.selected_tiles = selected = set(view.model.images[1::2])
    view.offline_paths.add("1")
    for cache in (view.tile_cache, view._filmstrip_thumb_cache, view.tile_textures):
        cache.update(dict.fromkeys(view.model.images[:10], object()))
    view._tile_file_signatures = {"1": _OLD, "2": _NEW}
    view.tile_errors.update({"11": "bad recipe", "12": "failed"})
    view.thumbnail_size = None
    freed, pumps, revisited = [], [], []

    def release(target, paths):
        freed.append(set(paths))
        for path in paths:
            target.tile_textures.pop(path)

    monkeypatch.setattr(tile_textures, "free_tile_textures", release)
    monkeypatch.setattr(tile_loader, "pump_thumbnail_workers", pumps.append)
    monkeypatch.setattr(view._tile_queue, "revisit", revisited.append)
    running = view.active_tile_workers.copy()
    ViewRecipeMixin.reload_images_with_recipes(view, selected)
    assert freed == [set(view.model.images[1:10:2])]
    assert revisited == [freed[0] | {"11"}]
    assert view.tile_errors == {"12": "failed"}
    assert set(view.tile_cache) == set(view._filmstrip_thumb_cache) == set(view.model.images[:10:2])
    assert set(view.tile_textures) == set(view.tile_cache)
    assert view._tile_file_signatures == {"1": _OLD, "2": _NEW}
    assert view.offline_paths == {"1"} and len(view.selected_tiles) == 50_000
    assert view.active_tile_workers == running and len(pumps) <= 1
    assert set(view._tile_queue.urgent) <= {worker.path for worker in running}


def test_permanent_error_finishes_pending_filmstrip_and_does_not_auto_loop(queued_view):
    view = queued_view
    worker = next(iter(view.active_tile_workers))
    tile_loader.ensure_filmstrip_thumbnail(view, worker.path)
    tile_loader.on_thumbnail_error(view, worker.path, "invalid pixels", 1)
    tile_loader.discard_tile_worker(view, worker)
    assert worker.path not in view._filmstrip_pending
    assert worker.path in view.tile_errors
    assert sum(w.path == worker.path for w in _FakeWorker.created) == 1


def test_zero_pool_size_is_clamped_and_missing_urgent_path_is_discarded(monkeypatch):
    _FakeWorker.created = []
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    view = _fake_view(["a"])
    view.thumbnail_pool.maxThreadCount = lambda: 0
    tile_loader._spawn_thumbnail_workers(view, 1)
    assert len(_FakeWorker.created) == 1
    view.tile_cache["a"] = object()
    view._tile_queue.request("stale")
    tile_loader.discard_tile_worker(view, next(iter(view.active_tile_workers)))
    assert "stale" not in view._tile_queue.urgent


def test_retry_while_active_deduplicates_but_rewrite_requires_one_fresh_decode(queued_view):
    view = queued_view
    worker = next(iter(view.active_tile_workers))
    tile_loader._retry_thumbnail(view, worker.path, 1)
    assert worker.path not in view._tile_queue.urgent
    tile_loader.refresh_rewritten_tile(view, worker.path, 1)
    assert worker.path in view._tile_queue.urgent
    _finish(view, worker)
    assert sum(w.path == worker.path for w in _FakeWorker.created) == 2


def test_a_paint_that_finds_the_wall_finished_reports_it_after_the_paint(queued_view):
    """The progress bar repaints the window at once: during a paint that is a crash."""
    view = queued_view
    while view.active_tile_workers:
        _finish(view, next(iter(view.active_tile_workers)))
    calls = []
    view._progress_coalescer = SimpleNamespace(
        schedule=lambda: calls.append("later"), force_flush=lambda: calls.append("now"))
    view._tile_progress_shown = None

    tile_loader.pump_thumbnail_workers(view, painting=True)
    assert calls == ["later"]

    tile_loader.pump_thumbnail_workers(view)
    assert calls == ["later", "later", "now"]


def test_repainting_a_finished_wall_does_not_repeat_its_loading_message(queued_view):
    view = queued_view
    shown = []
    view.main_window = SimpleNamespace(show_progress=lambda done, total: shown.append((done, total)))
    view._progress_coalescer = SimpleNamespace(
        schedule=lambda: tile_loader.flush_thumbnail_progress(view),
        force_flush=lambda: tile_loader.flush_thumbnail_progress(view))
    while view.active_tile_workers:
        _finish(view, next(iter(view.active_tile_workers)))
    assert shown[-1][0] == shown[-1][1] > 0

    reported = len(shown)
    tile_loader.pump_thumbnail_workers(view)
    tile_loader.pump_thumbnail_workers(view)
    assert len(shown) == reported, "a repaint with nothing to load leaves the status bar alone"

    view.grid_offset_y = 0
    tile_loader.pump_thumbnail_workers(view)
    while view.active_tile_workers:
        _finish(view, next(iter(view.active_tile_workers)))
    assert len(shown) > reported, "thumbnails loaded after a scroll are reported"
    assert shown[-1][0] == shown[-1][1] > 0
