"""Record candidate files before a soft delete hides them from the viewer."""
from __future__ import annotations

import logging
import os
import stat
import time
from collections import defaultdict, deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from threading import Event, Lock, Thread

from Imervue.gpu_image_view.actions import delete_watch
from Imervue.gpu_image_view.shown_file_watch import displayed_signature
from Imervue.image.file_stat import usable_file_id
from Imervue.system import deletion_guard
from Imervue.system.deletion_guard import (
    DeletionGuard, DeletionSnapshot, FileIdentity, SnapshotSource,
)

logger = logging.getLogger("Imervue.delete_observation")
_SYNC_LIMIT = 8
_WAIT_SECONDS = 30
_CONFLICTING_PREVIEWS = object()


def _parent(path: str) -> str:
    return os.path.dirname(path) or "."


def _directory_stamp(directory: str) -> tuple[int, int, int, int] | None:
    try:
        info = os.stat(directory)
    except (OSError, ValueError):
        return None
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns


def _newer(identity, marked_ns: int) -> bool:
    return isinstance(identity, FileIdentity) and max(
        identity.mtime_ns, identity.ctime_ns, identity.birthtime_ns or 0) > marked_ns


def _matches_preview(entry: FileIdentity, signature) -> bool:
    """A marked name must still hold the regular file whose pixels were displayed."""
    if entry.kind != stat.S_IFREG or signature[:2] != (entry.size, entry.mtime_ns):
        return False
    if len(signature) < 4 or signature[3] is None:  # Older marks have no file ID.
        return True
    shown = usable_file_id(*signature[3])
    current = usable_file_id(entry.device, entry.inode)
    return shown is None or current is None or shown == current


def _read(path: str, signature, marked_ns: int | None = None) -> DeletionSnapshot | None:
    if signature is _CONFLICTING_PREVIEWS:
        return None
    try:
        snapshot = deletion_guard.capture(path)
    except (OSError, ValueError, RuntimeError):
        return None
    entry = snapshot.identity
    if (signature is not None and isinstance(entry, FileIdentity)
            and not _matches_preview(entry, signature)):
        return None
    if marked_ns is not None and (
            _newer(entry, marked_ns)
            or any(_newer(side, marked_ns) for _, side in snapshot.sidecars)):
        return None
    return snapshot


class _Batch:
    def __init__(self, paths: tuple[str, ...], signatures: dict, marked_ns: int):
        self.marked_ns = marked_ns
        self.signatures = signatures
        self.before = {}
        self._lock = Lock()
        self.results: dict[str, DeletionSnapshot | None] = {}
        self.cancelled = Event()
        self.finished = Event()
        self.groups: dict[str, list[str]] = {}
        self._watches = None
        try:
            self._watches = delete_watch.new_watches()
            self._arm(paths)
        except Exception:
            self._close_watches()
            self.groups.clear()
            self.results.clear()
            logger.exception("Could not start deletion observations")

    def _arm(self, paths: tuple[str, ...]) -> None:
        groups = defaultdict(list)
        for path in paths:
            groups[_parent(path)].append(path)
        immediate = []
        # Keep the largest groups off the GUI thread when the watch budget is tight.
        for directory, names in sorted(groups.items(), key=lambda pair: -len(pair[1])):
            if self._watches is not None:
                try:
                    if self._watches.add(directory):
                        self.before[directory] = _directory_stamp(directory)
                        self.groups[directory] = names
                    continue
                except delete_watch.WatchBudgetError:
                    pass
            immediate.extend(names)
        for path in immediate:
            self.results[path] = _read(path, self.signatures.get(path), self.marked_ns)

    def cancel(self) -> None:
        self.cancelled.set()
        self._close_watches()
        self.finished.set()

    def _close_watches(self) -> None:
        with self._lock:
            if self._watches is not None:
                self._watches.close()
                self._watches = None

    def resolve(self, path: str) -> DeletionSnapshot | None:
        if not self.finished.wait(_WAIT_SECONDS):
            self.cancel()
        return None if self.cancelled.is_set() else self.results.get(path)

    def _unchanged(self, directory: str) -> bool:
        # Renaming an older file over a marked name can preserve every file timestamp.
        after = _directory_stamp(directory)
        with self._lock:
            if self._watches is None or not self._watches.unchanged(directory):
                return False
        return (after is not None and max(after[2:]) <= self.marked_ns
                and self.before[directory] == after)

    def run(self) -> None:
        try:
            for directory, paths in self.groups.items():
                scanned = {}
                for path in paths:
                    if self.cancelled.is_set():
                        return
                    scanned[path] = _read(path, self.signatures.get(path), self.marked_ns)
                if self._unchanged(directory):
                    self.results.update(scanned)
        except Exception:
            self.cancel()
            logger.exception("Could not observe marked files")
        finally:
            self._close_watches()
            self.groups.clear()
            self.signatures.clear()
            self.before.clear()
            self.finished.set()


@dataclass(frozen=True, slots=True)
class _Pending:
    _batch: _Batch
    _path: str

    def __call__(self) -> DeletionSnapshot | None:
        return self._batch.resolve(self._path)

    def __deepcopy__(self, memo):
        return self


# An independent reader can finish while the disk worker or shutdown waits for its marks.
_queue: deque[_Batch] = deque()
_lock = Lock()


def _drain() -> None:
    while True:
        with _lock:
            batch = _queue[0]
        batch.run()
        with _lock:
            _queue.popleft()
            if not _queue:
                return


def _submit(batch: _Batch) -> None:
    with _lock:
        _queue.append(batch)
        if len(_queue) > 1:
            return
    try:
        Thread(target=_drain, name="Imervue deletion observations", daemon=True).start()
    except (OSError, RuntimeError):
        with _lock:
            while _queue:
                _queue.popleft().cancel()


def observe_delete(view, action: dict) -> None:
    """Capture one immutable source per marked name without rereading previous marks."""
    if "observations" in action or action.get("mode") not in ("delete", "delete_external"):
        return
    action["observations"] = observe_paths(view, action.get("deleted_paths", ()))


def _list_is_displayed(window) -> bool:
    tabs = getattr(window, "_main_tabs", None)
    if tabs is not None and tabs.currentIndex() != 0:
        return False
    stack = getattr(window, "_view_stack", None)
    return stack is not None and stack.currentIndex() == 1


def observe_paths(view, paths: Iterable[str]) -> dict[str, SnapshotSource]:
    """Record the entries accepted for one delete command before UI callbacks run."""
    marked_ns = time.time_ns()
    paths = dict.fromkeys(paths)
    cached = getattr(view, "_tile_file_signatures", None) or {}
    # Freeze the selected versions together before the first filesystem observation.
    signatures = {path: cached[path] for path in paths if path in cached}
    # A displayed pyramid (including a progressive frame) supersedes its wall
    # tile. While only the loading thumbnail is visible the tile still owns it.
    shown = getattr(view, "_deep_zoom_path", None)
    frame = getattr(view, "deep_zoom", None)
    if (shown and frame is not None and not getattr(view, "tile_grid_mode", False)
            and shown in paths):
        watch = getattr(view, "_shown_file_watch", None)
        watched = (getattr(watch, "signature", None)
                   if getattr(watch, "path", None) == shown else None)
        version = displayed_signature(getattr(frame, "source_signature", None), watched)
        if isinstance(version, tuple):
            signatures[shown] = version
    window = getattr(view, "main_window", None)
    table = getattr(window, "image_list_view", None)
    previews = getattr(table, "preview_signatures", None)
    if previews is not None and _list_is_displayed(window):
        for path, version in previews(paths.keys()).items():
            signatures[path] = version if version is not None else _CONFLICTING_PREVIEWS
    paths = tuple(paths)
    if len(paths) <= _SYNC_LIMIT:
        return {path: _read(path, signatures.get(path)) for path in paths}
    batch = _Batch(paths, signatures, marked_ns)
    if not batch.groups:
        batch.run()
        return {path: batch.results.get(path) for path in paths}
    observations = {path: _Pending(batch, path) for path in paths}
    _submit(batch)
    return observations


def cancel_path_observations(sources: Mapping[str, SnapshotSource]) -> None:
    """Release the watches for a standalone request that cannot run."""
    for batch in {source._batch for source in sources.values() if isinstance(source, _Pending)}:
        if not batch.finished.is_set():
            batch.cancel()


def cancel_observations(action: dict | Iterable[dict], remaining: Iterable[dict] = ()) -> None:
    """Stop reads for fully restored actions unless another pending row shares a batch."""
    released = (action,) if isinstance(action, dict) else action
    batches = set()
    for entry in released:
        sources = entry.get("observations")
        if isinstance(sources, Mapping):
            batches.update(s._batch for s in sources.values()
                           if isinstance(s, _Pending) and not s._batch.finished.is_set())
    if not batches:
        return
    for other in remaining:
        marks = other.get("observations")
        if other.get("restored") or not isinstance(marks, Mapping):
            continue
        for path in other.get("deleted_paths", ()):
            source = marks.get(path)
            if isinstance(source, _Pending):
                batches.discard(source._batch)
                if not batches:
                    return
    for batch in batches:
        if not batch.finished.is_set():
            batch.cancel()


def guard_for(actions: Iterable[dict]) -> DeletionGuard | None:
    """Use only live marked paths, allowing legacy input only for wholly unobserved stacks."""
    mappings: list[dict[str, SnapshotSource]] = []
    observed = False
    for action in actions:
        observed |= "observations" in action
        if (action.get("restored")
                or action.get("mode", "delete") not in ("delete", "delete_external")):
            continue
        sources = action.get("observations")
        if not isinstance(sources, Mapping):
            sources = {}
        mappings.append({p: sources.get(p) for p in action.get("deleted_paths", ())})
    return DeletionGuard.from_mappings(mappings) if observed else None
