"""Queued worker results and delayed retries belong to a single thumbnail request."""
from __future__ import annotations

import json
import os
from collections import OrderedDict
from threading import Event
from types import SimpleNamespace
from weakref import ref

import pytest
from PIL import Image
from PySide6.QtCore import QThread

from Imervue.gpu_image_view import tile_loader, tile_loader_offline, tile_loader_results
from Imervue.gpu_image_view.actions import delete_view, restore
from Imervue.gpu_image_view.actions import recipe_commands
from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin
from Imervue.gpu_image_view.images import load_thumbnail_worker
from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gpu_image_view.view_recipe import ViewRecipeMixin
from Imervue.gpu_image_view.view_resources import ViewResourcesMixin
from Imervue.gpu_image_view.view_tile_grid import ViewTileGridMixin
from Imervue.gui.image_view_removal import discard_view_paths
from Imervue.image.develop_presets import write_preset
from Imervue.image.recipe import Recipe, clear_identity_cache, file_identity
from Imervue.image.recipe_store import RecipeStore
from Imervue.menu.right_click_recovery import _retry_load
from tests.test_thumbnail_queue_qt import Host

_OLD = (192, 0, 0)
_NEW = (0, 0, 192)
_OTHER = (0, 192, 0)
_BUSY = "Resource busy"
_BROKEN = "Invalid pixels"
_FULL_ERROR = "Full resolution decode failed"
_ROUTES = [
    ("wall", True), ("strip", True), ("strip", False),
    ("retry", True), ("retry", False), ("restore", False),
]


class _Cache(dict):
    def __init__(self):
        super().__init__()
        self.writes = []

    def __setitem__(self, path, data):
        self.writes.append((path, tuple(data[0, 0, :3]), QThread.currentThread()))
        super().__setitem__(path, data)


class _View(Host, ViewTileGridMixin, DeepZoomLoadingMixin, ViewRecipeMixin):
    def __init__(self, paths):
        super().__init__()
        self.model = ImageModel()
        self.model.set_images(paths)
        self.tile_cache = _Cache()
        self.thread_pool = self.thumbnail_pool
        self.current_index = 1
        self.focused_tile_index = -1
        self.tile_grid_mode = False
        self.issues = issues = []
        self.main_window.record_image_issue = lambda p, message: issues.append(
            (p, message, QThread.currentThread()))

    def start(self, route):
        path = self.model.images[0]
        if route == "wall":
            self.tile_grid_mode = True
            tile_loader.pump_thumbnail_workers(self)
        elif route == "strip":
            tile_loader.ensure_filmstrip_thumbnail(self, path)
        elif route == "restore":
            restore.reload_thumbnail(self, path)
        else:
            tile_loader._retry_thumbnail(self, path, self._load_generation)

    def remove_then_restore(self, path, *, panel=False):
        if panel:
            self.model.delete_images([path])
            discard_view_paths(SimpleNamespace(viewer=self), {path})
        else:
            delete_view.apply_image_removal(self, [0], [path], lambda *_: None, from_tiles=False)
        self.model.restore_images([(path, 0)])


def _write(path, colour):
    Image.new("RGB", (32, 24), colour).save(path)


@pytest.fixture
def view(qapp, tmp_path, monkeypatch):
    paths = [str(tmp_path / name) for name in ("first.png", "other.png")]
    _write(paths[0], _OLD)
    _write(paths[1], _OTHER)
    stub = SimpleNamespace(get_for_decode=lambda path: (None, os.stat(path)))
    monkeypatch.setattr(load_thumbnail_worker, "recipe_store", stub)
    cache = SimpleNamespace(get=lambda *_a, **_kw: None, put=lambda *_a, **_kw: None)
    monkeypatch.setattr(load_thumbnail_worker, "thumbnail_disk_cache", cache)
    host = _View(paths)
    try:
        yield host
    finally:
        ViewResourcesMixin._cancel_tile_workers(host)
        assert host.thumbnail_pool.waitForDone(10_000)
        host.deleteLater()


@pytest.fixture
def timers(monkeypatch):
    calls = []
    monkeypatch.setattr(tile_loader_results, "call_later", lambda ms, _owner, fn: calls.append((ms, fn)))
    return calls


def _manage(view, managed=True, *, limit=2):
    if managed:
        view._tile_queue = ThumbnailQueue(view.model.images, view._load_generation, limit=limit)


def _drain(view, pump_until):
    assert pump_until(lambda: not view.active_tile_workers)
    assert not getattr(getattr(view, "_tile_queue", None), "active", {})
    assert not view._filmstrip_pending


@pytest.mark.parametrize(("route", "managed"), _ROUTES)
@pytest.mark.parametrize("action", ["undo", "rewrite", "panel", "recipe"])
@pytest.mark.parametrize("failure", [None, _BUSY, _BROKEN])
def test_replaced_request_never_lands_even_for_the_same_path(
        view, pump_until, monkeypatch, timers, route, managed, action, failure):
    path, other = view.model.images
    _manage(view, managed)
    if failure:
        decode = load_thumbnail_worker.LoadThumbnailWorker._bake_fresh

        def fail_first(worker, recipe):
            if worker.path == path:
                raise OSError(failure)
            return decode(worker, recipe)

        monkeypatch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", fail_first)
    view.start(route)
    # Finish the decode while the GUI thread is blocked. Qt already posted both
    # result and eviction, so a late abort or disconnect alone cannot protect us.
    assert view.thumbnail_pool.waitForDone(10_000)
    assert not view.tile_cache.writes and not view.issues
    if failure:
        monkeypatch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", decode)
    _write(path, _NEW)
    if action == "rewrite":
        tile_loader.refresh_rewritten_tile(view, path, view._load_generation)
    elif action == "recipe":
        occupied = view.active_tile_workers.copy()
        ViewRecipeMixin.reload_images_with_recipes(view, [path])
        ViewRecipeMixin.reload_images_with_recipes(view, [path])
        assert view.active_tile_workers == occupied
    else:
        view.remove_then_restore(path, panel=action == "panel")
        view.start(route)
    _drain(view, pump_until)
    assert [write for write in view.tile_cache.writes if write[0] == path] == [(path, _NEW, view.thread())]
    if route == "wall":
        assert [write for write in view.tile_cache.writes if write[0] == other] == [(other, _OTHER, view.thread())]
    assert not view.issues and not view.tile_errors and not view.offline_paths and not timers
    assert view._load_generation == 1


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("late", [True, False])
def test_recipe_change_does_not_revive_offline_running_preview(view, pump_until, managed, late):
    path = view.model.images[0]
    _manage(view, managed)
    view.start("strip")
    assert view.thumbnail_pool.waitForDone(10_000)
    if not late:
        view.offline_paths.add(path)
    ViewRecipeMixin.reload_images_with_recipes(view, [path])
    if late:
        view.offline_paths.add(path)
    _drain(view, pump_until)
    assert view.offline_paths == {path}
    assert not view.tile_cache.writes and not view._tile_requests
    tile_loader.on_offline_scan_finished(view, [], view._load_generation)
    _drain(view, pump_until)
    assert not view.offline_paths and set(view.tile_cache) == {path}


@pytest.mark.parametrize("wall", [True, False])
def test_edit_refills_a_warm_direct_wall_only_when_displayed(view, pump_until, wall):
    first, other = view.model.images
    for path in (first, other):
        tile_loader.ensure_filmstrip_thumbnail(view, path)
    _drain(view, pump_until)
    assert set(view.tile_cache) == {first, other}
    view.tile_grid_mode = wall
    view.grid_offset_y = -3
    view.selected_tiles = {other}
    _write(first, _NEW)
    ViewRecipeMixin.reload_images_with_recipes(view, [first])
    _drain(view, pump_until)
    assert view.grid_offset_y == -3 and view.selected_tiles == {other}
    assert view._load_generation == 1
    if wall:
        assert view.tile_cache.writes[2:] == [(first, _NEW, view.thread())]
        assert set(view.tile_cache) == {first, other}
    else:
        assert getattr(view, "_tile_queue", None) is None
        assert set(view.tile_cache) == {other}


@pytest.mark.parametrize("queued", [False, True])
@pytest.mark.parametrize("command", [False, True])
def test_edit_through_a_copy_replaces_only_related_thumbnails(
        view, tmp_path, monkeypatch, pump_until, queued, command):
    first, other = view.model.images
    alias = str(tmp_path / "copy.png")
    _write(alias, _OLD)
    store = RecipeStore(tmp_path / "recipes.json")
    monkeypatch.setattr(load_thumbnail_worker, "recipe_store", store)
    monkeypatch.setattr(recipe_commands, "recipe_store", store)
    _manage(view)
    view.start("wall")
    assert view.thumbnail_pool.waitForDone(10_000)
    if not queued:
        _drain(view, pump_until)
    clear_identity_cache()
    preset = Recipe(exposure=-1)
    if command:
        edit = recipe_commands.EditRecipeCommand(view, alias, Recipe(), preset)
        edit.redo()
    else:
        recipe_commands.notify_recipe_changes(view, write_preset(preset, [alias], store))
    _drain(view, pump_until)
    writes = [colour for path, colour, _ in view.tile_cache.writes if path == first]
    assert len(writes) == (1 if queued else 2)
    assert 0 < writes[-1][0] < _OLD[0]
    if command:
        edit.undo()
        _drain(view, pump_until)
        assert view.tile_cache.writes[-1][:2] == (first, _OLD)
    assert sum(path == other for path, *_ in view.tile_cache.writes) == 1


@pytest.mark.parametrize("deferred", [False, True])
def test_warm_wall_refill_waits_for_an_existing_direct_slot(view, pump_until, deferred):
    first, other = view.model.images
    view.thumbnail_pool.setMaxThreadCount(1)
    tile_loader.ensure_filmstrip_thumbnail(view, other)
    _drain(view, pump_until)
    view.start("strip")
    assert view.thumbnail_pool.waitForDone(10_000)
    occupied = view.active_tile_workers.copy()
    _write(first, _NEW)
    if deferred:
        ViewRecipeMixin.reload_images_with_recipes(view, [first])
    view.tile_grid_mode = True
    ViewRecipeMixin.reload_images_with_recipes(view, [first, other])
    assert view.active_tile_workers == occupied
    _drain(view, pump_until)
    assert view.tile_cache.writes[1:] == [
        (first, _NEW, view.thread()), (other, _OTHER, view.thread())]
    assert not view._tile_requests


@pytest.mark.parametrize("managed", [True, False])
def test_editing_an_old_copy_keeps_the_replacements_active_decode(
        view, tmp_path, monkeypatch, pump_until, managed):
    path = view.model.images[0]
    alias = str(tmp_path / "copy.png")
    _write(alias, _OLD)
    store = RecipeStore(tmp_path / "recipes.json")
    monkeypatch.setattr(load_thumbnail_worker, "recipe_store", store)
    _manage(view, managed)
    view.start("strip")
    _drain(view, pump_until)
    replacement = tmp_path / "new.png"
    _write(replacement, _NEW)
    replacement.replace(path)
    tile_loader.refresh_rewritten_tile(view, path, view._load_generation)
    assert view.thumbnail_pool.waitForDone(10_000)
    current = view._tile_requests[path]
    assert current.recipe_identity != view._tile_recipe_identities[path]
    changes = write_preset(Recipe(exposure=-1), [alias], store)
    recipe_commands.notify_recipe_changes(view, changes)
    assert path not in view.tile_cache and view._tile_requests[path] is current
    _drain(view, pump_until)
    assert [colour for _, colour, _ in view.tile_cache.writes] == [_OLD, _NEW]


@pytest.mark.parametrize("managed", [True, False])
def test_manual_retry_supersedes_a_deferred_edit_replay(view, pump_until, managed):
    path = view.model.images[0]
    _manage(view, managed)
    view.start("strip")
    assert view.thumbnail_pool.waitForDone(10_000)
    ViewRecipeMixin.reload_images_with_recipes(view, [path])
    view.offline_paths.add(path)
    tile_loader._retry_thumbnail(view, path, view._load_generation)
    _drain(view, pump_until)
    assert not view.offline_paths and set(view.tile_cache) == {path}
    assert len(view.tile_cache.writes) == 1


@pytest.mark.parametrize(("wall", "managed"), [(True, True), (False, True), (False, False)])
def test_replacing_an_invalid_recipe_recovers_only_that_preview(
        view, pump_until, tmp_path, monkeypatch, wall, managed):
    first, second = view.model.images
    _manage(view, managed)
    store = RecipeStore(tmp_path / "recipes.json")
    broken = {file_identity(path): {"recipe": {"exposure": "invalid"}} for path in (first, second)}
    store.path.write_text(json.dumps(broken), encoding="utf-8")
    monkeypatch.setattr(load_thumbnail_worker, "recipe_store", store)
    issues = {}

    def report(path, message, **kwargs):
        if message:
            issues[path] = message
        else:
            issues.pop(path, None)

    view.main_window.update_thumbnail_issue = report
    for path in (first, second):
        tile_loader.ensure_filmstrip_thumbnail(view, path)
    _drain(view, pump_until)
    assert set(issues) == set(view.tile_errors) == {first, second}
    view.tile_grid_mode = wall
    accepted = store.apply_preset([first], Recipe(exposure=-1))
    ViewRecipeMixin.reload_images_with_recipes(view, accepted)
    assert set(issues) == {first, second}
    if not wall:
        assert not view.active_tile_workers
        tile_loader.ensure_filmstrip_thumbnail(view, first)
    _drain(view, pump_until)
    assert set(view.tile_cache) == {first}
    assert set(issues) == set(view.tile_errors) == {second}


def test_recipe_change_retires_only_its_old_retry_timer(view, timers):
    first, second = view.model.images
    for path in (first, second):
        tile_loader.on_thumbnail_error(view, path, _BUSY, 1)
    ViewRecipeMixin.reload_images_with_recipes(view, [first])
    assert view._tile_retry_counts == {second: 1}
    assert view.tile_errors == {second: _BUSY}
    timers[0][1]()
    assert set(view._tile_requests) == {second} and not view.active_tile_workers


@pytest.mark.parametrize("managed", [True, False])
@pytest.mark.parametrize("action", ["manual", "rewrite", "permanent", "cancel", "undo", "fresh"])
def test_delayed_retry_cannot_reopen_a_replaced_request(view, timers, pump_until, managed, action):
    path = view.model.images[0]
    _manage(view, managed)
    tile_loader.on_thumbnail_error(view, path, _BUSY, 1)
    delay, stale = timers.pop()
    assert delay == 200
    if action == "manual":
        _retry_load(view, path)
    elif action == "rewrite":
        tile_loader.refresh_rewritten_tile(view, path, 1)
    elif action == "cancel":
        ViewResourcesMixin._cancel_tile_workers(view)
    else:
        if action != "permanent":
            view.remove_then_restore(path)
        tile_loader.on_thumbnail_error(view, path, _BUSY if action == "fresh" else _BROKEN, 1)
    _drain(view, pump_until)
    stale()
    assert not view.active_tile_workers
    if action == "fresh":
        delay, current = timers.pop()
        assert delay == 200
        current()
        _drain(view, pump_until)
        current()
        assert not view.active_tile_workers
    if action in {"manual", "rewrite", "fresh"}:
        assert view.tile_cache.writes == [(path, _OLD, view.thread())]
        assert not view.tile_errors
    elif action != "cancel":
        assert view.tile_errors == {path: _BROKEN}
        assert not view.tile_cache


def test_aborted_worker_releases_the_only_slot_for_a_waiting_filmstrip(view, pump_until):
    path, other = view.model.images
    _manage(view, limit=1)
    view.start("strip")
    tile_loader.ensure_filmstrip_thumbnail(view, other)
    assert set(view._tile_queue.urgent) == {other}
    view.model.delete_images([path])
    discard_view_paths(SimpleNamespace(viewer=view), {path})
    _drain(view, pump_until)
    assert view.tile_cache.writes == [(other, _OTHER, view.thread())]


@pytest.mark.parametrize("managed", [True, False])
def test_filmstrip_repaint_cannot_bypass_retry_delays_or_permanent_failure(
        view, timers, pump_until, managed, monkeypatch):
    path = view.model.images[0]
    _manage(view, managed)
    failures = iter([_BUSY, _BUSY, _BROKEN])
    decode = load_thumbnail_worker.LoadThumbnailWorker._bake_fresh

    def sometimes_busy(worker, recipe):
        if message := next(failures, None):
            raise OSError(message)
        return decode(worker, recipe)

    monkeypatch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", sometimes_busy)
    view.start("strip")
    for delay in (200, 400):
        _drain(view, pump_until)
        assert view.tile_errors == {path: _BUSY}
        view.start("strip")
        assert not view.active_tile_workers
        ms, retry = timers.pop()
        assert ms == delay
        retry()
    _drain(view, pump_until)
    assert view.tile_errors == {path: _BROKEN}
    assert not timers
    view.start("strip")
    assert not view.active_tile_workers
    view.start("retry")
    _drain(view, pump_until)
    assert not view.tile_errors and not view._tile_retry_counts
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]
    assert [issue[1] for issue in view.issues] == [_BUSY, _BUSY, _BROKEN]


@pytest.mark.parametrize("managed", [True, False])
def test_fresh_pixels_evict_a_filmstrip_copy_recreated_during_rewrite(view, managed, pump_until):
    path = view.model.images[0]
    _manage(view, managed)
    view.start("strip")
    _drain(view, pump_until)
    _write(path, _NEW)
    tile_loader.refresh_rewritten_tile(view, path, 1)
    # A paint can build a pixmap from the old pixels until the replacement lands.
    view._filmstrip_thumb_cache = {path: view.tile_cache[path]}
    _drain(view, pump_until)
    assert path not in view._filmstrip_thumb_cache
    assert view.tile_cache.writes[-1] == (path, _NEW, view.thread())


def test_same_path_signatures_are_bound_to_the_decode_without_gui_stats(view, monkeypatch, pump_until):
    path = view.model.images[0]
    monkeypatch.setattr(tile_loader_offline, "_landed_signatures", OrderedDict())
    view.start("retry")
    assert view.thumbnail_pool.waitForDone(10_000)
    expected = tile_loader.file_signature(path)
    # Another window can decode a different version of this path before Qt
    # delivers this window's pixels. Keep both the version and pixels together.
    Image.new("RGB", (64, 64), _NEW).save(path)
    tile_loader_offline.note_landed_signature(path)
    assert tile_loader.file_signature(path) != expected
    monkeypatch.setattr(tile_loader_offline, "file_signature", lambda *_: pytest.fail("GUI stat"))
    _drain(view, pump_until)
    assert view._tile_file_signatures == {path: expected}
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]


@pytest.mark.parametrize(("route", "managed"), _ROUTES)
def test_sweep_refreshes_a_file_rewritten_during_full_size_decode(
        view, route, managed, monkeypatch, pump_until):
    path = view.model.images[0]
    view.model.set_images([path])
    view.thumbnail_size = None
    _manage(view, managed)
    initial = tile_loader.file_signature(path)
    decode = load_thumbnail_worker.LoadThumbnailWorker._bake_fresh

    def rewrite(worker, recipe):
        pixels = decode(worker, recipe)
        Image.new("RGB", (64, 64), _NEW).save(path)
        return pixels

    with monkeypatch.context() as patch:
        patch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", rewrite)
        view.start(route)
        _drain(view, pump_until)
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]
    assert view._tile_file_signatures == {path: initial}
    missing, changed = tile_loader.scan_folder_paths([path], view._tile_file_signatures)
    assert not missing and changed == {path}
    tile_loader.on_offline_scan_finished(view, missing, 1, changed)
    _drain(view, pump_until)
    assert view.tile_cache.writes[-1] == (path, _NEW, view.thread())
    assert tile_loader.scan_folder_paths([path], view._tile_file_signatures) == (set(), set())


def test_a_direct_filmstrip_paint_shares_an_outstanding_manual_retry(view, pump_until):
    path = view.model.images[0]
    view.start("retry")
    first = set(view.active_tile_workers)
    view.start("strip")
    assert view.active_tile_workers == first
    _drain(view, pump_until)
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]


def test_fresh_filmstrip_pixels_clear_previous_failure_and_retry(view, timers, pump_until):
    path = view.model.images[0]
    view.start("strip")
    view.tile_errors[path] = _BUSY
    view.offline_paths.add(path)
    view._tile_retry_counts[path] = 1
    cleared = []
    view.main_window.clear_image_issue = cleared.append
    _drain(view, pump_until)
    assert not view.tile_errors and not view.offline_paths and not view._tile_retry_counts
    assert cleared == [path]
    assert not timers


def _fail_full_image(view, path):
    rows = {}
    view.main_window.record_image_issue = rows.__setitem__
    view.main_window.clear_image_issue = lambda p: rows.pop(p, None)
    view._deep_zoom_loading = path
    view._on_deep_zoom_failed(path, _FULL_ERROR)
    return rows


@pytest.mark.parametrize("route", ["strip", "wall", "restore", "retry"])
def test_late_pixels_keep_the_full_image_retry_row(view, route, pump_until):
    path, other = view.model.images
    _manage(view, route == "wall")
    view.start(route)
    assert view.thumbnail_pool.waitForDone(10_000)
    rows = _fail_full_image(view, path)
    view.tile_errors[path] = _BROKEN
    if route == "wall":
        rows[other] = view.tile_errors[other] = _BROKEN
    _drain(view, pump_until)
    assert path in view.tile_cache and not view.tile_errors
    assert rows == {path: _FULL_ERROR}
    assert view._deep_zoom_error == (path, _FULL_ERROR)


@pytest.mark.parametrize(("route", "managed"), [("strip", True), ("strip", False), ("restore", False)])
def test_late_preview_keeps_a_full_image_failure_after_navigation(view, route, managed, pump_until):
    path, other = view.model.images
    _manage(view, managed)
    view.current_index = 0
    view.start(route)
    assert view.thumbnail_pool.waitForDone(10_000)
    rows = _fail_full_image(view, path)
    view.current_index = 1
    view._deep_zoom_path = view._deep_zoom_loading = other
    view._deep_zoom_error = None
    _drain(view, pump_until)
    assert path in view.tile_cache and not view.tile_errors
    assert rows == {path: _FULL_ERROR}


@pytest.mark.parametrize("message", [_BUSY, _BROKEN, "No such file or directory"])
def test_tile_failures_never_replace_the_full_image_report(view, message, timers):
    path = view.model.images[0]
    rows = _fail_full_image(view, path)
    tile_loader.on_thumbnail_error(view, path, message, 1)
    assert rows == {path: _FULL_ERROR}
    assert view._tile_load_count == 1
    assert bool(timers) == (message == _BUSY)
    if message in {_BUSY, _BROKEN}:
        assert view.tile_errors == {path: message}
    else:
        assert view.offline_paths == {path}


def test_worker_and_timer_do_not_retain_a_closed_view(qapp, timers):
    host = _View(["first.png", "other.png"])
    worker = load_thumbnail_worker.LoadThumbnailWorker("first.png", size=16, generation=1)
    tile_loader.track_tile_worker(host, worker, mode="wall")
    tile_loader.on_thumbnail_error(host, "other.png", _BUSY, 1)
    owner = ref(host)
    del host
    assert owner() is None
    worker.signals.error.emit(worker.path, _BROKEN, worker.generation)
    timers.pop()[1]()
    assert not timers


@pytest.mark.parametrize("managed", [True, False])
def test_manual_retry_before_error_eviction_still_owns_the_fresh_request(
        view, managed, timers, monkeypatch, pump_until):
    path = view.model.images[0]
    _manage(view, managed)

    def busy(_worker, _recipe):
        raise OSError(_BUSY)

    with monkeypatch.context() as patch:
        patch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", busy)
        view.start("strip")
        assert view.thumbnail_pool.waitForDone(10_000)
    # Opening the issue panel can run UI callbacks before the worker's second
    # queued signal connection releases its slot.
    view.main_window.record_image_issue = lambda p, _message: _retry_load(view, p)
    _drain(view, pump_until)
    for _delay, retry in timers:
        retry()
    assert not view.active_tile_workers
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]
    assert not view._tile_requests


def test_successive_rewrites_share_one_slot_until_a_blocked_decode_finishes(
        view, monkeypatch, pump_until):
    path = view.model.images[0]
    _manage(view, limit=1)
    entered, release = Event(), Event()
    decode = load_thumbnail_worker.LoadThumbnailWorker._bake_fresh
    reads = []

    def block_once(worker, recipe):
        pixels = decode(worker, recipe)
        reads.append(worker.path)
        if len(reads) == 1:
            entered.set()
            if not release.wait(10):
                raise TimeoutError
        return pixels

    monkeypatch.setattr(load_thumbnail_worker.LoadThumbnailWorker, "_bake_fresh", block_once)
    view.start("strip")
    try:
        assert pump_until(entered.is_set)
        active = set(view.active_tile_workers)
        for colour in (_OTHER, _NEW):
            _write(path, colour)
            tile_loader.refresh_rewritten_tile(view, path, 1)
        assert view.active_tile_workers == active
        assert list(view._tile_queue.urgent) == [path]
    finally:
        release.set()
    _drain(view, pump_until)
    assert reads == [path, path]
    assert view.tile_cache.writes == [(path, _NEW, view.thread())]


def test_repeated_folder_resets_release_queued_jobs_and_retry_tokens(view, timers, pump_until):
    path, other = view.model.images
    refs = []
    for generation in range(1, 7):
        view._load_generation = generation
        _manage(view)
        view.start("strip")
        worker = next(iter(view.active_tile_workers))
        refs.extend((ref(worker), ref(worker.signals), ref(worker._tile_delivery)))
        del worker
        assert view.thumbnail_pool.waitForDone(10_000)
        tile_loader.on_thumbnail_error(view, other, _BUSY, generation)
        ViewResourcesMixin._cancel_tile_workers(view)
        assert not view._tile_requests and not view._tile_retry_counts
        assert not view.active_tile_workers
    _manage(view)
    view.start("strip")
    _drain(view, pump_until)
    assert len(timers) == 6
    for _delay, retry in timers:
        retry()
    assert not view.active_tile_workers and not view._tile_requests
    assert view.tile_cache.writes == [(path, _OLD, view.thread())]
    assert all(r() is None for r in refs)


@pytest.mark.parametrize("action", ["success", "error", "cancel"])
def test_terminal_workers_and_signals_are_released(view, timers, pump_until, monkeypatch, action):
    path = view.model.images[0]
    _manage(view)
    if action == "error":
        # Pytest's captured exception traceback itself keeps the worker frame alive.
        monkeypatch.setattr(load_thumbnail_worker.logger, "exception", lambda _message: None)
        view.model.set_images([path + ".absent"])
    view.start("retry")
    worker = next(iter(view.active_tile_workers))
    refs = [ref(worker), ref(worker.signals), ref(worker._tile_delivery)]
    del worker
    assert view.thumbnail_pool.waitForDone(10_000)
    if action == "cancel":
        ViewResourcesMixin._cancel_tile_workers(view)
    _drain(view, pump_until)
    if action == "cancel":
        assert not view.tile_cache and not view.issues
    elif action == "error":
        assert len(view.issues) == 1 and view.issues[0][2] == view.thread()
    else:
        assert view.tile_cache.writes == [(path, _OLD, view.thread())]
    assert not view._tile_requests
    assert all(r() is None for r in refs)
