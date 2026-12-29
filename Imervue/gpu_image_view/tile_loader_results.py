"""Thumbnail-wall worker results: landing, failure states, retries and progress.

Applies one decode worker's outcome to the view: a landed thumbnail goes into
the tile cache under the grid mutex, a failure becomes a quiet 'Missing' slot
or a toasted error with a bounded transient retry, and the status-bar counter
is coalesced. Split from :mod:`tile_loader`, which re-exports the public names.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING
from weakref import ref

from PySide6.QtCore import QMutexLocker, QObject
from shiboken6 import isValid

from Imervue.system.qt_timers import call_later
from Imervue.image.browser_state import is_missing_file_error, is_transient_load_error
from Imervue.gpu_image_view.tile_viewport import record_tile_extent
from Imervue.gpu_image_view.tile_loader_offline import mark_image_online, take_landed_signature

if TYPE_CHECKING:  # pragma: no cover - typing only
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView


def _view_ref(view: GPUImageView):
    # Plain, non-Qt hosts need not support weak references.
    return ref(view) if isinstance(view, QObject) else lambda: view


def _tile_requests(view: GPUImageView) -> dict[str, object]:
    """Only the current worker or one outstanding retry may deliver for each path."""
    requests = getattr(view, "_tile_requests", None)
    if requests is None:
        view._tile_requests = requests = {}
    return requests


def image_is_current(view: GPUImageView, path: str) -> bool:
    """Validate a worker source against the live model with indexed membership."""
    queue = getattr(view, "_tile_queue", None)
    images = getattr(getattr(view, "model", None), "images", [])
    if queue is None:
        return path in images
    return queue.contains(images, path)


def on_thumbnail_loaded(view: GPUImageView, img_data, path, generation) -> None:
    """Worker callback: stash one decoded thumbnail and schedule a refresh."""
    if generation != view._load_generation:
        return
    if not image_is_current(view, path):
        return
    if path in view.tile_cache and path in getattr(view, "tile_textures", {}):
        # A fresh decode of a rewritten file: the texture still holds the old pixels.
        from Imervue.gpu_image_view.tile_textures import free_tile_textures
        free_tile_textures(view, (path,))
    with QMutexLocker(view.grid_mutex):
        view.tile_cache[path] = img_data
    _thumbnail_ready(view, img_data, path, wall=True)

    # Coalesce the progress update — a folder of N thumbnails finishing in
    # quick succession otherwise re-lays out the status bar N times. The
    # coalescer caps that at one update per ~16 ms; the force-flush makes
    # sure the bar lands at 100 % even if the last tile arrived inside the
    # window.
    _bump_tile_progress(view)
    view.update()


def _finish_request(view: GPUImageView, path: str):
    worker = _tile_requests(view).pop(path, None)
    identity = getattr(worker, "recipe_identity", "")
    identities = getattr(view, "_tile_recipe_identities", None)
    if identity:
        if identities is None:
            view._tile_recipe_identities = identities = {}
        identities[path] = identity
    elif identities:
        identities.pop(path, None)
    return worker


def _thumbnail_ready(view: GPUImageView, img_data, path: str, *, wall: bool) -> None:
    """Reconcile wall and filmstrip state when either route supplies fresh pixels."""
    worker = _finish_request(view, path)
    # Publish the displayed version before any recovery callback can observe the new pixels.
    sig = getattr(worker, "source_signature", None)
    if wall and worker is None:
        sig = take_landed_signature(path)
    signatures = getattr(view, "_tile_file_signatures", None)
    if sig is not None:
        if not isinstance(signatures, dict):
            view._tile_file_signatures = signatures = {}
        signatures[path] = sig
    elif signatures:
        signatures.pop(path, None)
    _finish_filmstrip_request(view, path)
    # A paint may have rebuilt the filmstrip pixmap while the old tile stayed visible.
    getattr(view, "_filmstrip_thumb_cache", {}).pop(path, None)
    record_tile_extent(view, img_data)
    # A late preview may belong to a photo whose full decode failed before
    # navigation cleared _deep_zoom_error. Only resolve its own thumbnail issue.
    errors = getattr(view, "tile_errors", {})
    recovered = mark_image_online(view, path)
    clear_issue = wall or path in errors or recovered
    errors.pop(path, None)
    getattr(view, "_tile_error_toasted", set()).discard(path)
    getattr(view, "_tile_retry_counts", {}).pop(path, None)
    view._tile_load_times[path] = time.monotonic()
    if clear_issue or hasattr(getattr(view, "main_window", None), "update_thumbnail_issue"):
        _update_tile_issue(view, path)
    view._overlay.ensure_fade_pump()


def _update_tile_issue(view: GPUImageView, path: str, message: str | None = None, *,
                       offline: bool = False) -> None:
    """Route preview and offline reports independently of full-image failures."""
    window = getattr(view, "main_window", None)
    if hasattr(window, "update_thumbnail_issue"):
        window.update_thumbnail_issue(path, message, offline=offline)
        return
    # Standalone hosts may only provide the original shared issue callbacks.
    error = getattr(view, "_deep_zoom_error", None)
    if error and error[0] == path:
        return
    if message is None:
        if hasattr(window, "clear_image_issue"):
            window.clear_image_issue(path)
    elif hasattr(window, "record_image_issue"):
        window.record_image_issue(path, message)


def on_thumbnail_error(view: GPUImageView, path: str, message: str, generation: int) -> None:
    """Worker callback: record a visible per-tile load failure."""
    if generation != view._load_generation:
        return
    if not image_is_current(view, path):
        return
    _finish_request(view, path)
    _finish_filmstrip_request(view, path)
    message = message or "Load failed"
    if is_missing_file_error(message):
        _record_missing_tile(view, path, message)
    else:
        _record_failed_tile(view, path, message, generation)
    _bump_tile_progress(view)
    view.update()


def _finish_filmstrip_request(view: GPUImageView, path: str) -> None:
    getattr(view, "_filmstrip_pending", set()).discard(path)
    queue = getattr(view, "_tile_queue", None)
    if queue is not None and queue.urgent.get(path) == "filmstrip":
        queue.urgent.pop(path)


def _record_missing_tile(view: GPUImageView, path: str, message: str) -> None:
    """A vanished file renders as a quiet 'Missing' slot, not a red failure."""
    getattr(view, "offline_paths", set()).add(path)
    getattr(view, "tile_errors", {}).pop(path, None)
    _update_tile_issue(view, path, message, offline=True)


def _record_failed_tile(view: GPUImageView, path: str, message: str, generation: int) -> None:
    getattr(view, "tile_errors", {})[path] = message
    # Reporting an issue can itself trigger a manual retry before eviction.
    _maybe_retry_thumbnail(view, path, message, generation)
    _update_tile_issue(view, path, message)
    toasted = getattr(view, "_tile_error_toasted", set())
    if path not in toasted and hasattr(view.main_window, "toast"):
        toasted.add(path)
        lang = view.main_window.language_wrapper.language_word_dict
        view.main_window.toast.error(
            lang.get("tile_load_failed_named", "Couldn't load thumbnail: {name}").format(
                name=Path(path).name,
            ),
        )


def _completed_tile_count(view: GPUImageView) -> int:
    """Tiles in a terminal state — decoded, failed, or missing on disk."""
    queue = getattr(view, "_tile_queue", None)
    if queue is not None:
        return queue.completed_count(view.tile_cache, getattr(view, "tile_errors", {}),
                                     getattr(view, "offline_paths", set()))
    done = set(view.tile_cache)
    done.update(getattr(view, "tile_errors", {}))
    done.update(getattr(view, "offline_paths", set()).intersection(view.model.images))
    return len(done)


def tile_progress_state(view: GPUImageView) -> tuple[int, int, int]:
    """What the status bar says about the thumbnails: generation, done and total."""
    return (getattr(view, "_load_generation", 0), view._tile_load_count,
            getattr(view, "_tile_load_total", 0))


def _bump_tile_progress(view: GPUImageView, *, painting: bool = False) -> None:
    """Report the thumbnails loaded so far; a finished wall is reported once.

    Every repaint of the wall comes through here. Repeating "Loading 9/9" for
    each one covered the message the repaint was about (a rating, a selection).

    While *painting*, the report waits for the coalescer's timer. The status
    bar's progress bar repaints the window at once when its value changes, and
    that would paint the viewer inside its own paint.
    """
    view._tile_load_count = _completed_tile_count(view)
    finished = view._tile_load_count >= getattr(view, "_tile_load_total", 0)
    if finished and getattr(view, "_tile_progress_shown", None) == tile_progress_state(view):
        return
    view._progress_coalescer.schedule()
    if finished and not painting:
        view._progress_coalescer.force_flush()


def _maybe_retry_thumbnail(view: GPUImageView, path: str, message: str, generation: int) -> None:
    if not is_transient_load_error(message):
        return
    retry_counts = getattr(view, "_tile_retry_counts", None)
    if not isinstance(retry_counts, dict):
        retry_counts = {}
        view._tile_retry_counts = retry_counts
    count = retry_counts.get(path, 0)
    if count >= 2:
        return
    retry_counts[path] = count + 1
    owner = _view_ref(view)
    token = object()
    _tile_requests(view)[path] = token

    def retry() -> None:
        target = owner()
        if target is None or not isValid(target) or _tile_requests(target).get(path) is not token:
            return
        _tile_requests(target).pop(path)
        from Imervue.gpu_image_view.tile_loader import _retry_thumbnail
        _retry_thumbnail(target, path, generation)

    call_later(200 * (count + 1), view, retry)


def add_thumbnail(view: GPUImageView, img_data, path, generation=None) -> None:
    """Insert a thumbnail directly (undo_delete restore path)."""
    if generation is not None and generation != view._load_generation:
        return
    if not image_is_current(view, path):
        return
    view.tile_cache[path] = img_data
    _thumbnail_ready(view, img_data, path, wall=False)
    view.update()


def on_filmstrip_thumbnail_loaded(view: GPUImageView, img_data, path,
                                  generation) -> None:
    """Worker callback: clear the in-flight marker then stash the thumbnail."""
    if generation != view._load_generation and getattr(view, "_tile_queue", None) is not None:
        return
    view._filmstrip_pending.discard(path)
    add_thumbnail(view, img_data, path, generation)
