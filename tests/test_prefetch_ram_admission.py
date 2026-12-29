"""Real worker admission retains blocked decoders until their terminal callback."""
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from shiboken6 import isValid
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QThread, QThreadPool, Qt

from Imervue.gpu_image_view.images import image_loader
from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin
from Imervue.gpu_image_view.prefetch_memory import PrefetchMemoryMixin
from Imervue.gpu_image_view.prefetch_scheduler import PrefetchScheduler
from Imervue.gpu_image_view.ram_budget import RamBudget
from Imervue.gpu_image_view.shown_file_watch import ShownFileWatch
from Imervue.gpu_image_view.view_recipe import ViewRecipeMixin


class _View(QObject, ViewRecipeMixin):
    def __init__(self):
        super().__init__()
        self.model = SimpleNamespace(images=["a.png", "b.png", "c.png"])
        self.current_index = 0
        self.main_window = SimpleNamespace()
        self._hover_tile_path = None
        self.deep_zoom = None
        self.prefetch_pool = QThreadPool()
        self.prefetch_pool.setMaxThreadCount(2)
        self._prefetch = PrefetchScheduler(self)
        self._prefetch.budget = RamBudget(100)
        self.errors = []
        self.callback_threads = []

    def _on_prefetch_loaded(self, dzi, path):
        self.callback_threads.append(QThread.currentThread())
        self._prefetch.pop_worker(path)
        self._prefetch.store(path, dzi)

    def _on_prefetch_error(self, path, message):
        self.errors.append((path, message))
        self._prefetch.pop_worker(path)


class _WatchingView(_View, DeepZoomLoadingMixin):
    _on_prefetch_loaded = PrefetchMemoryMixin._on_prefetch_loaded

    def __init__(self, path):
        super().__init__()
        self.model.images = [path]
        self._deep_zoom_request_id = 0
        self._deep_zoom_loading = self.on_filename_changed = None
        self._view_memory = {}
        self._shown_file_watch = ShownFileWatch(lambda _path: True, Mock(), self)
        self.main_window = SimpleNamespace()
        self._start_deep_zoom_worker = Mock()
        self._finalize_deep_zoom_display = Mock()
        for name in ("_save_view_state", "_cancel_deep_zoom_worker", "_clear_deep_zoom",
                     "_push_history", "_restore_view_state", "_init_video",
                     "_set_modify_menu_visible", "_notify_deep_zoom_chrome", "update"):
            setattr(self, name, Mock())


@pytest.mark.parametrize("phase", ["cache", "queued", "active"])
def test_shared_master_retires_only_its_own_prefetch_after_identity_cache_eviction(
        qapp, tmp_path, monkeypatch, pump_until, phase):
    from pathlib import Path

    from Imervue.gpu_image_view import ram_budget
    from Imervue.gpu_image_view.actions.recipe_commands import notify_recipe_changes
    from Imervue.image import recipe_store as stores
    from Imervue.image.develop_presets import write_preset
    from Imervue.image.recipe import Recipe, clear_identity_cache

    view = _View()
    view.tile_grid_mode = True
    scheduler = view._prefetch
    source, copy, sibling = (tmp_path / name for name in view.model.images)
    for path in (source, copy, sibling):
        path.write_bytes(b"other" if path == sibling else b"same")
    view.model.images = [str(source), str(copy), str(sibling)]
    store = stores.RecipeStore(tmp_path / "recipes.json")
    monkeypatch.setattr(stores, "recipe_store", store)
    entered, release = Event(), Event()

    def decode(path, **_kwargs):
        if path == str(copy):
            entered.set()
            if phase == "active" and not release.wait(10):
                raise TimeoutError("test decoder was not released")
        return np.zeros((2, 2, 4), dtype=np.uint8)

    monkeypatch.setattr(image_loader, "load_image_file", decode)
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)
    try:
        scheduler._spawn_workers([str(sibling)])
        assert pump_until(lambda: scheduler.has(str(sibling)))
        scheduler._spawn_workers([str(copy)])
        worker = scheduler.workers[str(copy)]
        assert entered.wait(5)
        if phase == "cache":
            assert pump_until(lambda: scheduler.has(str(copy)))
        elif phase == "queued":
            assert view.prefetch_pool.waitForDone(5000)
        clear_identity_cache()
        changes = write_preset(Recipe(exposure=.5), [source], store)
        stat = Path.stat

        def check_stat(path, *args, **kwargs):
            assert path not in (copy, sibling)
            return stat(path, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(Path, "stat", check_stat)
            notify_recipe_changes(view, changes)
        if phase != "cache":
            assert worker in scheduler.budget.reservations
        release.set()
        assert pump_until(lambda: not scheduler.workers and not scheduler._retired)
        assert list(scheduler.cache) == [str(sibling)] and not view.errors
    finally:
        release.set()
        scheduler.cancel_all()
        view.prefetch_pool.waitForDone(10000)
        view.deleteLater()


@pytest.mark.parametrize(("phase", "changed", "failed"), [
    ("cache", False, False), ("cache", True, False),
    ("queued", False, False), ("queued", True, False), ("queued", True, True),
    ("active", False, False), ("active", True, False), ("active", True, True),
    ("active", False, True),
])
def test_open_checks_the_version_from_before_a_speculative_decode(
        qapp, tmp_path, pump_until, monkeypatch, phase, changed, failed):
    from Imervue.gpu_image_view import ram_budget
    from Imervue.image.recipe_store import recipe_store

    source = tmp_path / "photo.png"
    source.write_bytes(b"old")
    path = str(source)
    view = _WatchingView(path)
    entered, release = Event(), Event()

    def decode(*_args, **_kwargs):
        if changed:
            source.write_bytes(b"replacement")
        entered.set()
        if phase == "active" and not release.wait(10):
            raise TimeoutError("test decoder was not released")
        if failed:
            raise OSError("old failure")
        return np.zeros((2, 2, 4), dtype=np.uint8)

    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)
    monkeypatch.setattr(recipe_store, "get_for_decode", lambda _path, **kw: (None, source.stat()))
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    scheduler = view._prefetch
    try:
        scheduler._spawn_workers([path])
        assert entered.wait(5)
        if phase == "cache":
            assert pump_until(lambda: scheduler.has(path))
        elif phase == "queued":
            assert view.prefetch_pool.waitForDone(5000)
        view.load_deep_zoom_image(path)
        if phase == "active":
            assert scheduler.budget.used_bytes == 40
        release.set()
        assert pump_until(lambda: not scheduler.workers and not scheduler._retired)
        assert not scheduler.cache and not scheduler.budget.used_bytes
        assert view.errors == ([(path, "old failure")] if failed and not changed else [])
        if changed:
            view._start_deep_zoom_worker.assert_called_once_with(path, 1)
            view._finalize_deep_zoom_display.assert_not_called()
            assert view.deep_zoom is None
        elif failed:
            view._start_deep_zoom_worker.assert_not_called()
            view._finalize_deep_zoom_display.assert_not_called()
        else:
            view._start_deep_zoom_worker.assert_not_called()
            view._finalize_deep_zoom_display.assert_called_once_with(path)
            assert view.deep_zoom is not None
    finally:
        release.set()
        scheduler.cancel_all()
        view.prefetch_pool.waitForDone(10000)
        view._shown_file_watch.follow(None)
        view.deleteLater()


@pytest.mark.parametrize("phase", ["cache", "promotion", "direct", "preview"])
@pytest.mark.parametrize("weak", ["open", "decode", None])
def test_display_adopts_the_decoded_version_before_callbacks(
        qapp, pump_until, monkeypatch, phase, weak):
    from Imervue.gpu_image_view import ram_budget, shown_file_watch
    from Imervue.gpu_image_view.images import image_loader_deep_zoom
    from Imervue.image.recipe_store import recipe_store

    path = "photo.png"
    view = _WatchingView(path)
    watch = view._shown_file_watch
    version = (20, 30, ".png", (0, 7))
    opening = version[:3] if weak == "open" else version
    decoded = version[:3] if weak == "decode" else version
    if weak is None and phase in ("direct", "preview"):
        opening = (*version[:3], (0, 6))  # Replaced while the worker was queued.
    read = Mock(return_value=opening)
    monkeypatch.setattr(shown_file_watch, "file_signature", read)
    stat = SimpleNamespace(st_size=20, st_mtime_ns=30, st_dev=0, st_ino=0 if weak == "decode" else 7)
    monkeypatch.setattr(image_loader_deep_zoom, "os", SimpleNamespace(stat=lambda _p: stat))
    decode = Mock(return_value=np.zeros((2, 2, 4), np.uint8))
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_a: 40)
    monkeypatch.setattr(recipe_store, "get_for_decode", lambda _p, **kw: (None, stat))
    observed = []
    view._fit_to_window = lambda: observed.append(watch.signature)
    view._finalize_deep_zoom_display = lambda _p: observed.append(watch.signature)
    view.active_deep_zoom_worker = view.active_deep_zoom_preview_worker = view.tile_manager = None
    view.deepzoom_pool = view.prefetch_pool
    try:
        if phase in ("cache", "promotion"):
            view._prefetch._spawn_workers([path])
            assert view.prefetch_pool.waitForDone(5000)
            if phase == "cache":
                assert pump_until(lambda: view._prefetch.has(path))
        elif phase == "preview":
            view._should_progressive_decode = lambda _p: True
            monkeypatch.setattr("Imervue.gpu_image_view.deep_zoom_loading.call_later", Mock())
        else:
            del view._start_deep_zoom_worker
        view.load_deep_zoom_image(path)
        watch._poll.stop()
        stale = SimpleNamespace(source_signature=(*version[:3], (0, 9)))
        view._on_deep_zoom_preview_loaded(stale, path, 0)  # Superseded request.
        assert pump_until(lambda: bool(observed))
        assert observed == [version]
        assert view.deep_zoom.source_signature == decoded
        read.assert_called_once_with(path)
        decode.assert_called_once()
        view._on_deep_zoom_preview_loaded(stale, path, 1)  # Frame already installed.
        assert watch.signature == version
    finally:
        view.prefetch_pool.waitForDone(10000)
        watch.follow(None)
        view.deleteLater()


@pytest.mark.parametrize("route", ["direct", "preview", "prefetch"])
@pytest.mark.parametrize("cancel", ["queued", "lookup", None])
def test_stored_recipe_is_resolved_on_the_worker_before_admission(
        qapp, tmp_path, pump_until, monkeypatch, route, cancel):
    from Imervue.gpu_image_view import ram_budget
    from Imervue.image.recipe import Recipe
    from Imervue.image.recipe_store import recipe_store

    path = str(tmp_path / "queued.png")
    view = _WatchingView(path)
    queued, calls = [], []
    pool = QThreadPool()
    view.prefetch_pool = view.deepzoom_pool = SimpleNamespace(start=lambda w, *_a: queued.append(w))
    view.active_deep_zoom_worker = view.active_deep_zoom_preview_worker = None
    latest = Recipe(exposure=-1)

    def lookup(_path, *, on_identity):
        calls.append(("lookup", QThread.currentThread() == qapp.thread()))
        on_identity("master")
        if cancel == "lookup" and queued:
            queued[0].abort()
        return latest, None

    def estimate(_path, recipe):
        calls.append(("estimate", recipe.exposure))
        return 40

    def decode(_path, *, thumbnail, recipe):
        calls.append(("decode", thumbnail, recipe.exposure))
        return np.zeros((2, 2, 4), np.uint8)

    monkeypatch.setattr(recipe_store, "get_for_decode", lookup)
    monkeypatch.setattr(ram_budget, "decode_reservation", estimate)
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    try:
        if route == "direct":
            DeepZoomLoadingMixin._start_deep_zoom_worker(view, path, 1)
        elif route == "preview":
            view._start_deep_zoom_preview_worker(path, 1)
        else:
            view._prefetch._spawn_workers([path])
        assert not calls
        latest = Recipe(exposure=0.5)
        if cancel == "queued":
            queued[0].abort()
        pool.start(queued[0])
        assert pool.waitForDone(5000)
        if route == "prefetch":
            assert pump_until(lambda: not view._prefetch.has_worker(path))
        expected = [] if cancel == "queued" else [("lookup", False)]
        if not cancel:
            if route == "prefetch":
                expected.append(("estimate", 0.5))
            expected.append(("decode", route == "preview", 0.5))
        assert calls == expected
        assert queued[0].recipe_identity == ("" if cancel == "queued" else "master")
        assert not view._prefetch.budget.reservations
    finally:
        pool.waitForDone(10000)
        view._prefetch.cancel_all()
        view.deleteLater()


def test_abort_during_the_file_stat_skips_decode_and_releases_the_ticket(qapp, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    from Imervue.gpu_image_view.images import image_loader_deep_zoom

    budget = RamBudget(100)
    worker = image_loader.LoadDeepZoomWorker("a.png", memory_budget=budget)
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)
    monkeypatch.setattr(image_loader_deep_zoom, "os", SimpleNamespace(stat=lambda _p: worker.abort()))
    decode = Mock()
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    worker.run()
    decode.assert_not_called()
    assert worker.completed.is_set() and budget.used_bytes == 0


@pytest.mark.parametrize("failure", ["", "stale error"])
def test_promoted_mismatch_adopts_the_fresh_foreground_version_before_display(
        qapp, tmp_path, pump_until, monkeypatch, failure):
    from Imervue.gpu_image_view.tile_loader_offline import file_signature
    from Imervue.image.recipe_store import recipe_store

    source = tmp_path / "queued.png"
    source.write_bytes(b"first")
    path = str(source)
    view = _WatchingView(path)
    del view._start_deep_zoom_worker  # Use the actual foreground worker for this fallback.
    view.active_deep_zoom_worker = view.active_deep_zoom_preview_worker = view.tile_manager = None
    view.deepzoom_pool = QThreadPool()
    watch = view._shown_file_watch
    observed = []
    view._finalize_deep_zoom_display = lambda _p: observed.append(watch.signature)
    decode = Mock(return_value=np.zeros((2, 2, 4), dtype=np.uint8))
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    monkeypatch.setattr(recipe_store, "get_for_decode", lambda _p, **kw: (None, source.stat()))
    try:
        worker = image_loader.LoadDeepZoomWorker(path, memory_budget=view._prefetch.budget)
        view._prefetch.workers[path] = worker
        view.load_deep_zoom_image(path)
        watch._poll.stop()  # Drive both settling polls explicitly after delivery.
        source.write_bytes(b"another")
        worker.source_signature = file_signature(path)
        # Even the newly started speculative read can be stale by delivery.
        source.write_bytes(b"foreground")
        view._prefetch._on_completed(worker, None if failure else object(), failure)
        assert pump_until(lambda: bool(observed))
        assert observed == [file_signature(path)]
        view._on_deep_zoom_loaded(worker, path, view._deep_zoom_request_id - 1)
        assert watch.signature == observed[0]
        watch._tick()
        watch._tick()
        watch._on_rewritten.assert_not_called()
        decode.assert_called_once()
    finally:
        view.deepzoom_pool.waitForDone(10000)
        watch.follow(None)
        view.deleteLater()


def test_cancelled_blocked_decode_keeps_reservation(qapp, pump_until, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    entered, release = Event(), Event()
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 60)

    def blocked(*_args, **_kwargs):
        entered.set()
        if not release.wait(10):
            raise TimeoutError("test decoder was not released")
        return np.zeros((2, 2, 4), dtype=np.uint8)

    monkeypatch.setattr(image_loader, "load_image_file", blocked)
    view = _View()
    try:
        view._prefetch.schedule()
        assert pump_until(entered.is_set)
        assert pump_until(lambda: len(view._prefetch.workers) == 1)
        assert view._prefetch.budget.used_bytes == 60
        view._prefetch.cancel_all()
        assert not view._prefetch.workers
        assert view._prefetch.budget.used_bytes == 60
        view._prefetch.schedule()
        assert not view._prefetch.budget.reserve("extra", 41)
        assert pump_until(lambda: not view._prefetch.workers)
        assert not view._prefetch.workers
        release.set()
        assert pump_until(lambda: view.prefetch_pool.activeThreadCount() == 0)
        assert pump_until(lambda: view._prefetch.budget.used_bytes == 0)
        assert not view._prefetch.cache
    finally:
        view._prefetch.cancel_all()
        release.set()
        view.prefetch_pool.waitForDone(10000)
        view.deleteLater()


def test_queued_result_transfers_actual_pyramid_bytes(qapp, pump_until, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)
    monkeypatch.setattr(image_loader, "load_image_file",
                        lambda *_args, **_kwargs: np.zeros((2, 2, 4), dtype=np.uint8))
    view = _View()
    try:
        view._prefetch.schedule()
        assert pump_until(lambda: len(view._prefetch.cache) == 2)
        assert view._prefetch.budget.used_bytes == 32
        assert view.callback_threads == [view.thread(), view.thread()]
        assert not view._prefetch.budget.reservations
        view._prefetch.take("b.png")
        assert view._prefetch.budget.used_bytes == 16
        view._prefetch.discard("c.png")
        assert view._prefetch.budget.used_bytes == 0
    finally:
        view._prefetch.cancel_all()
        view.prefetch_pool.waitForDone(10000)
        view.deleteLater()


def test_decode_failure_releases_ticket_and_is_reported_on_ui(qapp, pump_until, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)

    def damaged(*_args, **_kwargs):
        raise OSError("damaged camera file")

    monkeypatch.setattr(image_loader, "load_image_file", damaged)
    view = _View()
    try:
        view._prefetch.schedule()
        assert pump_until(lambda: not view._prefetch.workers)
        assert sorted(view.errors) == [
            ("b.png", "damaged camera file"), ("c.png", "damaged camera file"),
        ]
        assert view._prefetch.budget.used_bytes == 0
        assert not view._prefetch.cache
    finally:
        view._prefetch.cancel_all()
        view.prefetch_pool.waitForDone(10000)
        view.deleteLater()


@pytest.mark.parametrize("abort,estimate,shape", [
    (True, 40, (2, 2, 4)), (False, 101, (2, 2, 4)), (False, 40, (6, 6, 4)),
])
def test_worker_terminal_signal_covers_abort_refusal_and_underestimated_result(
    qapp, monkeypatch, abort, estimate, shape,
):
    from Imervue.gpu_image_view import ram_budget
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: estimate)
    decoded, completed = [], []

    def decode(*_args, **_kwargs):
        decoded.append(True)
        return np.zeros(shape, dtype=np.uint8)

    monkeypatch.setattr(image_loader, "load_image_file", decode)
    budget = RamBudget(100)
    worker = image_loader.LoadDeepZoomWorker("a.png", memory_budget=budget)
    worker.signals.completed.connect(lambda *args: completed.append(args),
                                     Qt.ConnectionType.DirectConnection)
    if abort:
        worker.abort()
    worker.run()
    assert completed == [(worker, None, "")]
    assert bool(decoded) == (not abort and estimate <= 100)
    assert budget.used_bytes == 0


def test_old_same_path_completion_cannot_remove_replacement_worker(qapp):
    view = _View()
    try:
        old = image_loader.LoadDeepZoomWorker("b.png", memory_budget=view._prefetch.budget)
        new = image_loader.LoadDeepZoomWorker("b.png", memory_budget=view._prefetch.budget)
        view._prefetch.workers["b.png"] = new
        view._prefetch._retired.add(old)
        assert view._prefetch.budget.reserve(old, 40)
        assert view._prefetch.budget.reserve(new, 40)
        view._prefetch._on_completed(old, np.zeros((2, 2, 4), dtype=np.uint8), "")
        assert view._prefetch.workers["b.png"] is new
        assert not view._prefetch.cache
        assert view._prefetch.budget.used_bytes == 40
        assert old not in view._prefetch._retired
        view._prefetch._on_completed(new, np.zeros((2, 2, 4), dtype=np.uint8), "")
        assert not view._prefetch.workers
        assert view._prefetch.budget.used_bytes == 16
    finally:
        view._prefetch.cancel_all()
        view.deleteLater()


def test_refused_promoted_prefetch_starts_foreground_load(qapp, pump_until, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 101)
    started = []
    view = _View()
    view._deep_zoom_loading = "b.png"
    view._deep_zoom_request_id = 7
    view._start_deep_zoom_worker = lambda *args: started.append(args)
    try:
        view._prefetch.schedule()
        assert pump_until(lambda: not view._prefetch.workers)
        assert started == [("b.png", 7)]
        assert view._prefetch.budget.used_bytes == 0
        assert not view.errors
    finally:
        view._prefetch.cancel_all()
        view.prefetch_pool.waitForDone(10000)
        view.deleteLater()


def test_destroyed_owner_releases_result_queued_before_ui_delivery(qapp, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 40)
    monkeypatch.setattr(image_loader, "load_image_file",
                        lambda *_args, **_kwargs: np.zeros((2, 2, 4), dtype=np.uint8))
    view = _View()
    budget = view._prefetch.budget
    try:
        view._prefetch.schedule()
        assert view.prefetch_pool.waitForDone(10000)
        assert budget.used_bytes == 32
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert budget.used_bytes == 0
    finally:
        view.prefetch_pool.waitForDone(10000)
        if isValid(view):
            view.deleteLater()


def test_destroyed_owner_keeps_running_decode_reserved(qapp, pump_until, monkeypatch):
    from Imervue.gpu_image_view import ram_budget
    entered, release = Event(), Event()
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda *_args: 60)

    def blocked(*_args, **_kwargs):
        entered.set()
        if not release.wait(10):
            raise TimeoutError("test decoder was not released")
        return np.zeros((2, 2, 4), dtype=np.uint8)

    monkeypatch.setattr(image_loader, "load_image_file", blocked)
    view = _View()
    budget, pool = view._prefetch.budget, view.prefetch_pool
    try:
        view._prefetch.schedule()
        assert pump_until(entered.is_set)
        assert pump_until(lambda: len(view._prefetch.workers) == 1)
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert budget.used_bytes == 60
        release.set()
        assert pump_until(lambda: budget.used_bytes == 0)
    finally:
        release.set()
        pool.waitForDone(10000)
        if isValid(view):
            view._prefetch.cancel_all()
            view.deleteLater()
