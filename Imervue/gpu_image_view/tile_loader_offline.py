"""Thumbnail-wall file sweep: missing, recovered and rewritten files.

A background worker stats every folder path; its result flips tiles to and
from the 'Missing' state, reloads recovered and rewritten thumbnails, and has
the list view read the changed rows again. Split from :mod:`tile_loader`,
which owns the sweep timer and re-exports the public names.
"""

from __future__ import annotations

import os
import threading
from collections import OrderedDict
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QRunnable, Signal

from Imervue.image.file_stat import file_id_from_stat

if TYPE_CHECKING:  # pragma: no cover - typing only
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

FileAttributes = tuple[int, int, str]
FileSignature = FileAttributes | tuple[int, int, str, tuple[int, int]]


def file_signature(
    path: str, source_stat: os.stat_result | None = None,
) -> FileSignature | None:
    """Return size, mtime_ns, suffix and an optional file ID, or None if stat failed."""
    try:
        # *path* is the picture the viewer is showing, from the user's own folder.
        st = source_stat if source_stat is not None else os.stat(path)  # NOSONAR
    except OSError:
        return None
    suffix = Path(path).suffix.lower()
    file_id = file_id_from_stat(st)
    if file_id is None:
        return st.st_size, st.st_mtime_ns, suffix
    return st.st_size, st.st_mtime_ns, suffix, file_id


def same_file_signature(first: FileSignature | None, second: FileSignature | None) -> bool:
    """Compare IDs when both observations have one, otherwise compare attributes alone."""
    if first is None or second is None or len(first) == len(second):
        return first == second
    return first[:3] == second[:3]


# Signatures the thumbnail workers took next to their decode, waiting for the
# GUI thread to collect them when the tile lands; bounded because a worker
# whose result is discarded never comes to collect.
_SIGNATURE_LIMIT = 4096
_landed_signatures: OrderedDict[str, FileSignature | None] = OrderedDict()
_landed_lock = threading.Lock()


def note_landed_signature(path: str, source_stat: os.stat_result | None = None) -> None:
    """Record the version the worker decoded so a later edit triggers a reload."""
    sig = file_signature(path, source_stat)
    with _landed_lock:
        _landed_signatures[path] = sig
        _landed_signatures.move_to_end(path)
        while len(_landed_signatures) > _SIGNATURE_LIMIT:
            _landed_signatures.popitem(last=False)


def take_landed_signature(path: str) -> FileSignature | None:
    """The signature a worker took for *path*, or a stat now if none is waiting."""
    with _landed_lock:
        if path in _landed_signatures:
            return _landed_signatures.pop(path)
    return file_signature(path)


class _OfflineScanSignals(QObject):
    finished = Signal(object, int, object)  # missing set, load generation, rewritten set


class OfflineScanWorker(QRunnable):
    """Stat every folder path off the GUI thread; report the missing and the rewritten ones."""

    def __init__(self, paths: list[str], generation: int,
                 known: dict[str, FileSignature] | None = None) -> None:
        super().__init__()
        self._paths = paths
        self._generation = generation
        self._known = known or {}
        self.signals = _OfflineScanSignals()

    def run(self) -> None:
        missing, rewritten = scan_folder_paths(self._paths, self._known)
        self.signals.finished.emit(missing, self._generation, rewritten)


def scan_folder_paths(paths, known) -> tuple[set[str], set[str]]:
    """Pure sweep body: ``(missing, rewritten)`` among *paths*, one stat each.

    Missing: no longer on disk. Rewritten: still there, but its size, file ID or
    modification time moved away from the signature *known* recorded when its
    thumbnail was decoded - another program saved over it. A path *known*
    has no signature for is never rewritten.
    """
    missing: set[str] = set()
    rewritten: set[str] = set()
    for path in paths:
        signature = file_signature(path)
        if signature is None:
            missing.add(path)
        elif path in known and not same_file_signature(known[path], signature):
            rewritten.add(path)
    return missing, rewritten


def on_offline_scan_finished(view: GPUImageView, missing, generation: int, rewritten=()) -> None:
    """Apply one sweep result: flip offline states, reload recovered and rewritten tiles."""
    view._offline_scan_inflight = False
    if generation != view._load_generation:
        return
    current = set(view.model.images)
    missing = set(missing) & current
    rewritten = (set(rewritten) & current) - missing
    for path in rewritten:
        refresh_rewritten_tile(view, path, generation)
    offline = getattr(view, "offline_paths", set())
    recovered = (offline & current) - missing
    newly_missing = missing - offline
    offline.difference_update(recovered)
    offline.update(newly_missing)
    refetch_list_rows(view, rewritten, recovered=recovered, missing=newly_missing)
    if not recovered and not newly_missing:
        return
    _report_offline_changes(view, newly_missing, recovered, generation)
    view.update()


def _report_offline_changes(view: GPUImageView, newly_missing: set[str],
                            recovered: set[str], generation: int) -> None:
    # Worker spawning lives in tile_loader, which imports this module.
    from Imervue.gpu_image_view.tile_loader import _retry_thumbnail
    from Imervue.gpu_image_view.tile_loader_results import _update_tile_issue

    for path in newly_missing:
        _update_tile_issue(view, path, "File not found", offline=True)
    for path in recovered:
        _update_tile_issue(view, path, offline=True)
        # The tile was drawn as "Missing" while offline — reload it now that
        # the file is back (drive re-mounted, file restored).
        if path not in view.tile_cache:
            _retry_thumbnail(view, path, generation)


def mark_image_online(view: GPUImageView, path: str) -> bool:
    """Refresh the list once, whichever decode first confirms a photo is back."""
    offline = getattr(view, "offline_paths", None)
    if not offline or path not in offline:
        return False
    offline.remove(path)
    refetch_list_rows(view, (), recovered={path})
    return True


def recover_loaded_image(view: GPUImageView, path: str) -> None:
    """A foreground decode, unlike cached pixels, confirms an offline photo is readable."""
    if not mark_image_online(view, path) or path in getattr(view, "tile_errors", {}):
        return
    if (path in getattr(view, "tile_cache", {})
            or path in getattr(view, "_filmstrip_thumb_cache", {})):
        refresh_rewritten_tile(view, path, view._load_generation)


def refresh_rewritten_tile(view: GPUImageView, path: str, generation: int) -> None:
    """Decode *path*'s thumbnail again: another program rewrote the file.

    Keep the old thumbnail and its signature together until the new pixels
    land. A deletion marked while decoding must still check the displayed
    version. Drop the filmstrip copy and any prefetched full decode now.
    """
    getattr(view, "_filmstrip_thumb_cache", {}).pop(path, None)
    prefetch = getattr(view, "_prefetch", None)
    if prefetch is not None:
        prefetch.discard(path)
    # Worker spawning lives in tile_loader, which imports this module.
    from Imervue.gpu_image_view.tile_loader import _retry_thumbnail
    _retry_thumbnail(view, path, generation, replay=True)


def refetch_list_rows(view: GPUImageView, paths, *, recovered=(), missing=()) -> None:
    """Have the list view read *paths* again: rewritten, gone, or back on disk.

    One call per batch: the list finds its rows in a single pass.
    """
    window = getattr(view, "main_window", None)
    if missing or recovered:
        report = getattr(window, "refetch_offline_rows", None)
        if report is not None:
            report(set(paths), set(recovered), set(missing))
            return
    refetch = getattr(window, "refetch_list_rows", None)
    if refetch is not None and (paths or recovered or missing):
        refetch(set(paths).union(recovered, missing))
