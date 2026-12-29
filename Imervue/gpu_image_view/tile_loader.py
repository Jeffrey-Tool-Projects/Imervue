"""Thumbnail-wall async loading for :class:`GPUImageView`.

Spawns per-thumbnail decode workers with distance-aware priority and owns the
worker slots, the retry and filmstrip spawns and the offline-sweep timer. The
result handling, the image-list sync and the file sweep live in the
``tile_loader_results`` / ``tile_loader_sync`` / ``tile_loader_offline``
siblings; this module stays the public import location for all of them, so the
view keeps thin forwarders for the signal callbacks and the public
``load_tile_grid_async`` / ``add_thumbnail`` entry points.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from weakref import ref

from PySide6.QtCore import QObject, QThreadPool, Slot
from shiboken6 import isValid

from Imervue.system.best_effort import best_effort
from Imervue.gpu_image_view.images.load_thumbnail_worker import LoadThumbnailWorker
from Imervue.gpu_image_view.tile_viewport import viewport_for
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gpu_image_view.tile_loader_offline import (
    OfflineScanWorker,
    file_signature,
    on_offline_scan_finished,
    refetch_list_rows,
    refresh_rewritten_tile,
    scan_folder_paths,
)
from Imervue.gpu_image_view.tile_loader_results import (
    _bump_tile_progress,
    _tile_requests,
    _view_ref,
    add_thumbnail,
    image_is_current,
    on_filmstrip_thumbnail_loaded,
    on_thumbnail_error,
    on_thumbnail_loaded,
    tile_progress_state,
)
from Imervue.gpu_image_view.tile_loader_sync import (
    images_changed,
    needs_filmstrip_thumbnail,
    reset_view_memory_on_switch,
    sync_tile_grid_incremental,
    tile_grid_needs_reload,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

__all__ = [
    "OFFLINE_SWEEP_INTERVAL_MS",
    "OfflineScanWorker",
    "add_thumbnail",
    "discard_tile_worker",
    "ensure_filmstrip_thumbnail",
    "file_signature",
    "flush_thumbnail_progress",
    "image_is_current",
    "images_changed",
    "load_tile_grid_async",
    "needs_filmstrip_thumbnail",
    "on_filmstrip_thumbnail_loaded",
    "on_offline_scan_finished",
    "on_thumbnail_error",
    "on_thumbnail_loaded",
    "pump_thumbnail_workers",
    "refetch_list_rows",
    "refresh_recipe_tiles",
    "refresh_rewritten_tile",
    "reset_view_memory_on_switch",
    "scan_folder_paths",
    "start_offline_sweep",
    "stop_offline_sweep",
    "sync_tile_grid_incremental",
    "tick_offline_sweep",
    "tile_grid_needs_reload",
    "track_tile_worker",
]

# Low-frequency file sweep — keeps every stat call off the GL paint path. 4 s
# notices an unplugged drive, or a picture another program rewrote, promptly
# without hammering network shares the way a per-frame check would.
OFFLINE_SWEEP_INTERVAL_MS = 4000


def load_tile_grid_async(view: GPUImageView, image_paths) -> None:
    """Reset the wall and start bounded viewport-first thumbnail decoding."""
    view._cancel_tile_workers()
    view._cancel_deep_zoom_worker()
    view._cancel_all_prefetch()
    view._load_generation += 1
    gen = view._load_generation

    # Compared against the *old* list before set_images below, so a genuine
    # folder switch drops the previous folder's per-image zoom memory and view
    # lock — otherwise the next deep-zoom open inherits stale state and skips
    # its auto-fit-to-window.
    reset_view_memory_on_switch(view, image_paths)
    view.model.set_images(image_paths)
    view.tile_cache.clear()
    for name in ("_tile_file_signatures", "_filmstrip_thumb_cache", "_tile_recipe_identities"):
        if cache := getattr(view, name, None):
            cache.clear()
    view._tile_max_dimensions = (0, 0)
    getattr(view, "tile_errors", {}).clear()
    getattr(view, "_tile_error_toasted", set()).clear()
    getattr(view, "offline_paths", set()).clear()
    getattr(view, "_tile_retry_counts", {}).clear()
    view._filmstrip_pending.clear()
    view._delete_all_tile_textures()
    view._clear_deep_zoom()

    view.tile_grid_mode = True
    view._tile_load_total = len(image_paths)
    view._tile_load_count = 0

    _spawn_thumbnail_workers(view, gen)
    start_offline_sweep(view)

    flush_thumbnail_progress(view)
    # 同步 list view（若處於 list 模式或之後會切換）
    if hasattr(view.main_window, "refresh_list_view"):
        with best_effort("refresh the list view"):
            view.main_window.refresh_list_view()
    view.update()


def _spawn_thumbnail_workers(view: GPUImageView, gen: int) -> None:
    _create_thumbnail_queue(view, gen)
    pump_thumbnail_workers(view)


def _create_thumbnail_queue(view: GPUImageView, gen: int) -> ThumbnailQueue:
    limit = getattr(view.thumbnail_pool, "maxThreadCount", lambda: 8)()
    view._tile_queue = queue = ThumbnailQueue(view.model.images, gen, limit=limit)
    tile_requests = getattr(view, "_tile_requests", {})
    for worker in view.active_tile_workers:
        if worker.generation != gen:
            continue
        path = worker.path
        queue.started(path, worker)
        owner = tile_requests.get(path)
        if isinstance(owner, _TileDelivery):
            if owner.retry_requested:
                tile_requests.pop(path)
            queue.request(path, filmstrip=path in view._filmstrip_pending, replay=True)
    return queue


def _edited_tiles(
    view: GPUImageView, paths: set[str], identities: set[str],
) -> tuple[set[str], set[str]]:
    cached = getattr(view, "_tile_recipe_identities", {})
    aliases = {path for path, key in cached.items() if key in identities and path not in paths}
    retire = set()
    for path, owner in getattr(view, "_tile_requests", {}).items():
        key = getattr(owner, "recipe_identity", None)
        if path in paths or key in identities or (key is None and path in aliases):
            retire.add(path)
            if path not in paths:
                aliases.add(path)
    return (paths | aliases if aliases else paths), retire


def refresh_recipe_tiles(
    view: GPUImageView, paths: set[str], *, identities: set[str] | None = None,
) -> None:
    """Evict baked pixels together and replay only work that already had a slot."""
    retire = paths
    if identities:
        paths, retire = _edited_tiles(view, paths, identities)
    cached = getattr(view, "tile_cache", {})
    evicted = cached.keys() & paths
    for path in evicted:
        cached.pop(path)
    errors = getattr(view, "tile_errors", {})
    for path in errors.keys() & paths:
        if path not in getattr(view, "offline_paths", ()):
            errors.pop(path)
            evicted.add(path)
    for name in ("_filmstrip_thumb_cache", "_tile_load_times", "_tile_retry_counts",
                 "_tile_recipe_identities"):
        cache = getattr(view, name, {})
        for path in cache.keys() & paths:
            cache.pop(path)
    textures = getattr(view, "tile_textures", {}).keys() & paths
    if textures:
        from Imervue.gpu_image_view.tile_textures import free_tile_textures
        free_tile_textures(view, textures)

    queue = getattr(view, "_tile_queue", None)
    if (queue is None and evicted and getattr(view, "tile_grid_mode", False)
            and hasattr(view, "thumbnail_pool") and view.model.images):
        queue = _create_thumbnail_queue(view, view._load_generation)
    _retire_recipe_requests(view, retire, queue)
    if queue is not None and evicted:
        if view.thumbnail_size is None:
            queue.sync(view.model.images)
            queue.revisit(evicted)
        if view.tile_grid_mode:
            pump_thumbnail_workers(view)
    if hasattr(view, "update"):
        view.update()


def _retire_recipe_requests(view, paths: set[str], queue: ThumbnailQueue | None) -> None:
    tile_requests = getattr(view, "_tile_requests", {})
    pending = getattr(view, "_filmstrip_pending", set())
    for path in tile_requests.keys() & paths:
        owner = tile_requests[path]
        if isinstance(owner, _TileDelivery):
            continue
        tile_requests.pop(path)
        delivery = getattr(owner, "_tile_delivery", None)
        if delivery is None:
            continue
        if (path in getattr(view, "offline_paths", ()) or owner not in view.active_tile_workers
                or owner.generation != view._load_generation):
            pending.discard(path)
            if queue is not None:
                queue.urgent.pop(path, None)
        else:
            tile_requests[path] = delivery
            if queue is not None:
                queue.request(path, filmstrip=path in pending, replay=True)


def pump_thumbnail_workers(view: GPUImageView, *, allow_lookahead: bool = False,
                           painting: bool = False) -> None:
    """Admit viewport or explicit jobs only when a real worker slot is free.

    *painting* says the call comes from inside ``paintGL``: the status bar is
    then told a moment later, never during the paint.
    """
    queue = getattr(view, "_tile_queue", None)
    if queue is None or queue.generation != view._load_generation:
        return
    queue.sync(view.model.images)
    offline = getattr(view, "offline_paths", set())
    tile_requests = getattr(view, "_tile_requests", {})
    paths = queue.plan(
        viewport_for(view), view.tile_cache, getattr(view, "tile_errors", {}),
        offline, wall=getattr(view, "tile_grid_mode", True),
        hover=getattr(view, "_hover_tile_path", None),
        full_resolution=view.thumbnail_size is None, allow_lookahead=allow_lookahead,
    )
    slots = max(0, queue.limit - len(view.active_tile_workers))
    for path in paths:
        if not slots:
            break
        edit = isinstance(tile_requests.get(path), _TileDelivery)
        if (edit and path in offline) or not image_is_current(view, path):
            queue.urgent.pop(path, None)
            queue.requested.discard(path)
            if edit:
                tile_requests.pop(path)
                view._filmstrip_pending.discard(path)
            continue
        worker = LoadThumbnailWorker(path, view.thumbnail_size, queue.generation)
        mode = queue.started(path, worker)
        track_tile_worker(view, worker, mode=mode)
        view.thumbnail_pool.start(worker, 10)
        slots -= 1
    view._tile_load_total = len(queue.requested)
    _bump_tile_progress(view, painting=painting)


class _TileDelivery(QObject):
    """Receive one worker's queued signals on the GUI thread, even after Undo."""

    def __init__(self, view, worker, mode):
        super().__init__()
        self._view = _view_ref(view)
        self._worker = ref(worker)
        self._mode = mode
        self.retry_requested = False

    def _current_view(self, path: str, generation: int):
        view, worker = self._view(), self._worker()
        if (view is not None and isValid(view) and worker in view.active_tile_workers
                and view._load_generation == generation
                and _tile_requests(view).get(path) is worker):
            return view
        return None

    @Slot(object, str, int)
    def loaded(self, image, path: str, generation: int) -> None:
        """Forward pixels only while this worker still owns the request."""
        view = self._current_view(path, generation)
        if view is None:
            return
        if self._mode == "filmstrip":
            view._on_filmstrip_thumbnail_loaded(image, path, generation)
        elif self._mode == "restore":
            view.add_thumbnail(image, path, generation)
        else:
            view._on_thumbnail_loaded(image, path, generation)

    @Slot(str, str, int)
    def failed(self, path: str, message: str, generation: int) -> None:
        """A stale error must never toast, record an issue or schedule a retry."""
        view = self._current_view(path, generation)
        if view is not None:
            view._on_thumbnail_error(path, message, generation)

    @Slot()
    def discard(self, *_args) -> None:
        """Release the slot even if the result was superseded by a rewrite."""
        view, worker = self._view(), self._worker()
        if view is not None and isValid(view) and worker is not None:
            discard_tile_worker(view, worker)
            tile_requests = getattr(view, "_tile_requests", {})
            if (getattr(view, "_tile_queue", None) is None and tile_requests
                    and tile_requests.get(worker.path) is self):
                tile_requests.pop(worker.path)
                self._replay_direct(view, worker)

    def _replay_direct(self, view, worker) -> None:
        path = worker.path
        if worker.generation != view._load_generation:
            return
        getattr(view, "_filmstrip_pending", set()).discard(path)
        if self.retry_requested:
            _retry_thumbnail(view, path, worker.generation)
            return
        if path in getattr(view, "offline_paths", ()):
            return
        if self._mode == "filmstrip":
            ensure_filmstrip_thumbnail(view, path)
        elif self._mode == "restore":
            from Imervue.gpu_image_view.actions.restore import reload_thumbnail
            if image_is_current(view, path):
                reload_thumbnail(view, path)
        else:
            _retry_thumbnail(view, path, worker.generation)


def track_tile_worker(view: GPUImageView, worker, *, mode: str | None = None) -> None:
    """Keep the receiver alive through delivery, without retaining finished workers."""
    view.active_tile_workers.add(worker)
    # The pool can delete the C++ runnable before Qt delivers the result. Keep
    # the receiver on its tracked Python wrapper and use only weak links back.
    worker._tile_delivery = delivery = _TileDelivery(view, worker, mode)
    error_signal = getattr(worker.signals, "error", None)
    if mode is not None:
        _tile_requests(view)[worker.path] = worker
        worker.signals.finished.connect(delivery.loaded)
        if error_signal is not None and mode != "restore":
            error_signal.connect(delivery.failed)
    worker.signals.finished.connect(delivery.discard)
    if error_signal is not None:
        error_signal.connect(delivery.discard)


def discard_tile_worker(view: GPUImageView, worker) -> None:
    """Drop a finished/aborted *worker* from the in-flight set (idempotent).

    Keyed on worker identity, so a late eviction landing after a folder switch
    already rebuilt the set is a harmless no-op rather than a cross-generation
    corruption.
    """
    view.active_tile_workers.discard(worker)
    tile_requests = getattr(view, "_tile_requests", {})
    if tile_requests and tile_requests.get(worker.path) is worker:
        tile_requests.pop(worker.path)
    queue = getattr(view, "_tile_queue", None)
    if queue is not None and queue.active.get(worker.path) is worker:
        queue.active.pop(worker.path)
        pump_thumbnail_workers(view)


def _retry_thumbnail(
    view: GPUImageView, path: str, generation: int, *, replay: bool = False,
) -> None:
    if generation != getattr(view, "_load_generation", None):
        return
    if not image_is_current(view, path):
        return
    getattr(view, "tile_errors", {}).pop(path, None)
    queue = getattr(view, "_tile_queue", None)
    tile_requests = _tile_requests(view)
    if queue is not None:
        # A rewrite reserves a fresh decode behind the running one. Keep its
        # slot occupied until completion, but discard any posted result.
        running = queue.active.get(path)
        if running is not None and tile_requests.get(path) is not running:
            replay = True
        if replay or running is None:
            tile_requests.pop(path, None)
        queue.request(path, replay=replay)
        pump_thumbnail_workers(view)
        return
    current = tile_requests.get(path)
    if isinstance(current, _TileDelivery):
        current.retry_requested = True
        return
    if current in view.active_tile_workers:
        if not replay:
            return
        view.active_tile_workers.discard(current)
        current.abort()
    worker = LoadThumbnailWorker(path, view.thumbnail_size, generation)
    track_tile_worker(view, worker, mode="wall")
    view.thumbnail_pool.start(worker)


def flush_thumbnail_progress(view: GPUImageView) -> None:
    """Report an unknown total only while the folder scan is running."""
    if hasattr(view.main_window, "show_progress") and (
        view._tile_load_total or getattr(view, "_folder_scan_active", False)
    ):
        view._tile_progress_shown = tile_progress_state(view)
        view.main_window.show_progress(view._tile_load_count, view._tile_load_total)


def ensure_filmstrip_thumbnail(view: GPUImageView, path: str) -> None:
    """Schedule one deduplicated thumbnail decode for a cold filmstrip path.

    The wall warms its visible buffer; filmstrip paths outside it, direct file
    opens and folder refreshes may still be cold. A managed queue admits these
    explicit requests within its worker slots and shares an existing decode.
    Legacy direct-open views retain one worker per missing path. Results land
    through generation checks so a folder change cannot insert stale pixels.
    """
    # An overlay repaint must not bypass the retry timer or reopen a permanent error.
    if (not path or path in view.tile_cache or path in view._filmstrip_pending
            or path in getattr(view, "tile_errors", {})
            or path in getattr(view, "offline_paths", ())
            or not image_is_current(view, path)):
        return
    queue = getattr(view, "_tile_queue", None)
    if queue is None and path in _tile_requests(view):
        return
    view._filmstrip_pending.add(path)
    if queue is not None:
        # A reused name can still occupy a slot after its old result was retired.
        running = queue.active.get(path)
        replay = running is not None and _tile_requests(view).get(path) is not running
        queue.request(path, filmstrip=True, replay=replay)
        pump_thumbnail_workers(view)
        return
    worker = LoadThumbnailWorker(path, view.thumbnail_size, view._load_generation)
    track_tile_worker(view, worker, mode="filmstrip")
    view.thumbnail_pool.start(worker)


def start_offline_sweep(view: GPUImageView) -> None:
    """Run an immediate existence scan, then keep it repeating on the timer.

    No-op on views without the sweep timer (stub views in tests), so the
    loaders stay callable with plain fakes.
    """
    timer = getattr(view, "_offline_sweep_timer", None)
    if timer is None:
        return
    tick_offline_sweep(view)
    timer.start()


def stop_offline_sweep(view: GPUImageView) -> None:
    timer = getattr(view, "_offline_sweep_timer", None)
    if timer is not None:
        timer.stop()


def tick_offline_sweep(view: GPUImageView) -> None:
    """Spawn one background stat sweep unless one is already in flight."""
    if getattr(view, "_offline_scan_inflight", False):
        return
    if not getattr(view, "tile_grid_mode", False):
        return
    paths = list(view.model.images)
    if not paths:
        return
    view._offline_scan_inflight = True
    # Keep checking every path for absence. Exclude busy or failed previews
    # only from rewrite detection so a slow refresh or retry cannot restart
    # every sweep, and a permanent error still waits for a manual retry.
    known = dict(getattr(view, "_tile_file_signatures", None) or {})
    queue = getattr(view, "_tile_queue", None)
    for pending in (getattr(view, "_tile_requests", None) or (), getattr(queue, "active", ()),
                    getattr(queue, "urgent", ()), getattr(view, "tile_errors", ())):
        for path in pending:
            known.pop(path, None)
    worker = OfflineScanWorker(paths, view._load_generation, known)
    worker.signals.finished.connect(view._on_offline_scan_finished)
    QThreadPool.globalInstance().start(worker)
