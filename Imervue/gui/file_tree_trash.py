"""Own queued OS-trash requests, worker completion, and shutdown draining."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from functools import partial
from Imervue.gpu_image_view.actions.delete_observation import (
    cancel_path_observations, observe_paths,
)
from Imervue.gui import deletion_notice
from Imervue.gui.pending_commit import join_without_delivery, start_delete_worker
from Imervue.gui.trash_failure_notice import offer_permanent_delete_async
from Imervue.gui.file_tree_feedback import toast
from Imervue.gui.file_tree_paths import _delete_key
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.deletion_guard import DeletionGuard, SnapshotSource

logger = logging.getLogger("Imervue.file_tree_trash")


@dataclass(frozen=True)
class _TrashRequest:
    """One queued OS-trash ask: the paths, and how to report what landed.

    Requests are merged into a single shell call, so each one carries its
    own completion callback — a single-file delete keeps naming its file in
    the toast even when it rides along with someone else's batch.
    """

    paths: tuple[str, ...]
    on_done: Callable[[list[str]], None] = field(repr=False)
    observations: Mapping[str, SnapshotSource] | None = field(default=None, repr=False)


def _batch_guard(batch: list[_TrashRequest]) -> DeletionGuard:
    """Merge original marks without granting permission for a missing observation."""
    return DeletionGuard.from_mappings(
        {path: (request.observations or {}).get(path) for path in request.paths}
        for request in batch
    )


def _closing(self) -> bool:
    return getattr(self, "_trash_closing", False)


@contextlib.contextmanager
def defer_trash_dispatch(tree):
    """Reserve loose targets before sibling callbacks, starting disk work afterwards."""
    previous = getattr(tree, "_trash_deferred", False)
    tree._trash_deferred = True
    try:
        yield
    finally:
        tree._trash_deferred = previous
        if not previous and getattr(tree, "_pending_trash", None):
            tree._pump_trash_queue()


def _trash_in_background(self, request: _TrashRequest) -> None:
    """Queue *request* for the OS-trash worker and pump the queue."""
    if _closing(self):
        if request.observations:
            cancel_path_observations(request.observations)
        return
    if request.observations is None:
        marks = observe_paths(self._main_window.viewer, request.paths)
        request = replace(request, observations=marks)
    # Keep names reserved through the OS call, any confirmation and the retry.
    if not hasattr(self, "_trash_keys"):
        self._trash_keys = set()
    self._trash_keys.update(_delete_key(p) for p in request.paths)
    self._pending_trash.append(request)
    self._pump_trash_queue()


def _report_progress(self, worker, done: int, total: int) -> None:
    if not _closing(self) and worker in self._trash_workers:
        self._on_trash_progress(done, total)


def _pump_trash_queue(self) -> None:
    """Start one worker for everything queued, if none is running.

    Asks that arrive while a worker is in flight wait and go over in the
    next batch. A grouped shell call costs the same ~0.27 s as a
    single-file one, so a burst of Delete presses collapses into one
    round-trip instead of one thread — and none of it on the GUI thread.
    """
    if (_closing(self) or self._trash_workers or not self._pending_trash
            or getattr(self, "_trash_deferred", False)):
        return
    from Imervue.system.trash_ops import FileDeleteWorker

    batch, self._pending_trash = self._pending_trash, []
    paths = [path for request in batch for path in request.paths]
    self._trash_guard = _batch_guard(batch)
    worker = None
    try:
        worker = FileDeleteWorker(paths, parent=self, guard=self._trash_guard)
        self._trash_workers.add(worker)
        start_delete_worker(
            worker, paths, partial(self._on_trash_finished, worker, batch),
            progress=partial(_report_progress, self, worker),
        )
    except (OSError, RuntimeError):
        if worker is not None:
            if worker not in self._trash_workers:
                raise  # a synchronous completion callback already took ownership
            self._trash_workers.discard(worker)
        logger.exception("Could not start the file tree trash worker")
        # A startup failure is not an OS refusal. Never offer permanent deletion.
        _settle_trash_batch(self, batch, [], paths, [])


def _on_trash_finished(
    self, worker, batch: list[_TrashRequest], done: list[str], failed: list[str]
) -> None:
    if _closing(self) or worker not in self._trash_workers:
        return
    # Keep the queue paused while the question's nested event loop accepts
    # more commands. Transfer ownership only if a retry really starts.
    owner = worker

    def removed(gone: list[str]) -> None:
        nonlocal owner
        if _closing(self) or owner is None:
            return
        self._trash_workers.discard(owner)
        owner = None
        _settle_trash_batch(self, batch, done, failed, gone)

    try:
        permanent = offer_permanent_delete_async(self, failed, removed, guard=self._trash_guard)
    except (OSError, RuntimeError):
        if owner is None:
            raise  # a synchronous callback already settled the batch
        logger.exception("Could not complete the file tree deletion question")
        removed([])
        return
    if permanent is not None and owner is not None and not _closing(self):
        self._trash_workers.discard(owner)
        owner = permanent
        self._trash_workers.add(owner)


def _settle_trash_batch(self, batch: list[_TrashRequest], done: list[str],
                        failed: list[str], removed: list[str]) -> None:
    """Report each request's landed paths, warn about the rest, start the next batch."""
    if _closing(self):
        return
    guard, self._trash_guard = self._trash_guard, None
    protected = guard.protected
    landed = (set(done) | set(removed)).difference(protected)
    for request in batch:
        if request.observations:
            cancel_path_observations(request.observations)
    self._trash_keys.difference_update(_delete_key(p) for r in batch for p in r.paths)
    if protected:
        deletion_notice.notify_protected(self._main_window, protected)
        if _closing(self):
            return
    for request in batch:
        request.on_done([p for p in request.paths if p in landed])
        if _closing(self):
            return
    still_there = [path for path in failed if path not in landed and path not in protected]
    if still_there:
        lang = language_wrapper.language_word_dict
        toast(
            self,
            "warning",
            lambda: lang.get(
                "tree_delete_failed_count",
                "Couldn't delete {count} item(s)",
            ).format(count=len(still_there)),
        )
    self._pump_trash_queue()


def shutdown(self) -> None:
    """Stop accepting commands, join owned disk work and drain the remaining requests."""
    if _closing(self):
        return
    self._trash_closing = True
    try:
        self._tree_state.save()
        if self._recursive_search is not None:
            self._recursive_search.shutdown()
    finally:
        # A synchronous adapter can mutate the registry from inside wait().
        for worker in tuple(self._trash_workers):
            with contextlib.suppress(RuntimeError):
                join_without_delivery(worker)
        self._trash_workers.clear()
        if hasattr(self, "_trash_keys"):
            self._trash_keys.clear()
        guard = getattr(self, "_trash_guard", None)
        self._trash_guard = None
        protected = set(guard.protected) if guard is not None else set()
        protected.update(self._flush_pending_trash() or ())
        if protected:
            deletion_notice.notify_protected(self._main_window, protected, closing=True)


def _flush_pending_trash(self) -> set[str]:
    """Trash whatever is still queued inline — we are shutting down.

    The joined worker no longer pumps the queue. Only requests waiting
    behind it still need to reach the OS.
    """
    batch, self._pending_trash = self._pending_trash, []
    if not batch:
        return set()
    from Imervue.system.trash_ops import trash_batch

    guard = _batch_guard(batch)
    trash_batch([path for request in batch for path in request.paths], guard=guard)
    return guard.protected
