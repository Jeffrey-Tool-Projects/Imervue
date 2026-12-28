"""Keep the File menu's soft deletes pending through both disk operations."""
from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial
from itertools import chain

from PySide6.QtCore import QThread, Qt

from Imervue.gpu_image_view.actions.delete import pending_delete_actions, pending_deletion_list
from Imervue.gpu_image_view.actions.delete_observation import guard_for
from Imervue.gpu_image_view.actions.restore import rebase_after_purge, restore_images, take_photos
from Imervue.gui.deletion_notice import notify_protected

logger = logging.getLogger("Imervue.pending_commit")


def commit_busy(window) -> bool:
    """Check every action, including a purge that detached its last pending path."""
    stack = getattr(getattr(window, "viewer", None), "undo_stack", None) or ()
    return (getattr(window, "_pending_commit_worker", None) is not None
            or any(a.get("committing") or a.get("purging_paths") for a in stack))


def _deliver(worker) -> None:
    callback, worker.commit_callback = worker.commit_callback, None
    if callback is None:
        return
    try:
        callback(*worker.commit_result)
    finally:
        worker.deleteLater()


def _record(worker, done: list[str], failed: list[str]) -> None:
    # This runs in the worker. Shutdown can read the result after wait() even
    # when the event loop can no longer deliver the queued finished signal.
    worker.commit_result = done, failed
    if not isinstance(worker, QThread) or not worker.isRunning():
        # Synchronous adapters run inline and have no thread exit notification.
        _deliver(worker)


def start_delete_worker(worker, paths: list[str], callback: Callable, *,
                        progress: Callable | None = None) -> None:
    """Store the result immediately and notify the GUI once the worker exits."""
    worker.commit_result = ([], list(paths))
    worker.commit_callback = callback
    try:
        record = partial(_record, worker)
        if isinstance(worker, QThread):
            worker.finished_with.connect(record, Qt.ConnectionType.DirectConnection)
            worker.finished.connect(partial(_deliver, worker), Qt.ConnectionType.QueuedConnection)
            if progress is not None:
                worker.progress.connect(progress, Qt.ConnectionType.QueuedConnection)
        else:
            # Inline and deferred adapters only supply connect(callback).
            worker.finished_with.connect(record)
            if progress is not None:
                worker.progress.connect(progress)
        worker.start()
    except (OSError, RuntimeError):
        if worker.commit_callback is not None:
            worker.commit_callback = None
            worker.deleteLater()
        raise


def join_without_delivery(worker) -> None:
    """Disarm a queued result and join the worker when its UI is shutting down."""
    owned = getattr(worker, "commit_callback", None) is not None
    if owned:
        worker.commit_callback = None
    wait = getattr(worker, "wait", None)
    running = getattr(worker, "isRunning", None)
    if callable(wait) and (isinstance(worker, QThread) or not callable(running) or running()):
        wait()
    if owned:
        worker.deleteLater()


def _snapshot(action: dict) -> dict:
    return {"deleted_paths": list(action["deleted_paths"]),
            "indices": list(action.get("indices", ())),
            "folder_positions": dict(action.get("folder_positions", {}))}


class PendingCommit:
    """Own the original actions until the bin and any permanent delete have reported."""

    def __init__(self, window, offer: Callable):
        self.window = window
        self.viewer = window.viewer
        self.offer = offer
        self.actions = pending_delete_actions(self.viewer.undo_stack)
        self.guard = guard_for(self.actions)
        self.paths = pending_deletion_list(self.actions)
        self.photos = [_snapshot(a) for a in self.actions if a["mode"] == "delete"]
        self.external = any(a["mode"] == "delete_external" for a in self.actions)
        self.marker = object()
        self.refused: set[str] | None = None
        self.permanent = None
        self.settled = False
        self.closing = False

    def start(self):
        """Dispatch one batch, leaving Undo available if the worker cannot start."""
        from Imervue.system.trash_ops import FileDeleteWorker

        if not self.paths:
            return None
        try:
            if self.guard is None:
                worker = FileDeleteWorker(self.paths, parent=self.window)
            else:
                worker = FileDeleteWorker(self.paths, parent=self.window, guard=self.guard)
            for action in self.actions:
                action["committing"] = self.marker
            self._own(worker)
            start_delete_worker(worker, self.paths, self._trashed)
        except (OSError, RuntimeError):
            logger.exception("Cannot start the pending deletion commit")
            self._release()
            return None
        return worker

    def _own(self, worker) -> None:
        previous = getattr(self.window, "_pending_commit_worker", None)
        if getattr(previous, "pending_commit", None) is self:
            previous.pending_commit = None
        self.window._pending_commit_worker = worker
        worker.pending_commit = self

    def _release(self) -> None:
        # A stack rebuild may have copied this batch's marker onto a new action.
        for action in chain(self.actions, self.viewer.undo_stack):
            if action.get("committing") is self.marker:
                del action["committing"]
        worker = getattr(self.window, "_pending_commit_worker", None)
        if getattr(worker, "pending_commit", None) is self:
            worker.pending_commit = None
            self.window._pending_commit_worker = None

    def _trashed(self, done: list[str], failed: list[str]) -> None:
        self.refused = set(self.paths).intersection(failed).difference(done)
        if self.guard is not None:
            self.refused.difference_update(self.guard.protected)
        paths = [path for path in self.paths if path in self.refused]
        logger.info("Sent %d pending deletion(s) to the Recycle Bin", len(done))
        try:
            if self.guard is None:
                self.permanent = self.offer(self.window, paths, self._settle)
            else:
                self.permanent = self.offer(self.window, paths, self._settle, guard=self.guard)
        except (OSError, RuntimeError):
            logger.exception("Cannot complete the permanent deletion request")
            self._settle([])
            return
        # Keeping the files calls back inline, as can a synchronous worker.
        if not self.settled and self.permanent is not None:
            self._own(self.permanent)

    def finish(self) -> None:
        """Join the current stage and any accepted follow-up during window shutdown."""
        self.closing = True
        if self.refused is None:
            worker = self.window._pending_commit_worker
            worker.wait()
            _deliver(worker)
        if self.settled:
            return
        if self.permanent is not None:
            self.permanent.wait()
            if hasattr(self.permanent, "commit_callback"):
                _deliver(self.permanent)
            else:
                # An alternate offer may expose just a result and a wait method.
                self._settle(getattr(self.permanent, "commit_result", ([], []))[0])
        else:
            # A close delivered from the question's nested loop keeps the files.
            self._settle([])

    def _settle(self, removed: list[str]) -> None:
        if self.settled:
            return
        self.settled = True
        kept = self.refused.difference(removed)
        if self.permanent is not None and hasattr(self.permanent, "commit_result"):
            # A path that disappeared during the question is absent from both
            # worker lists. Only an explicit failure is still on disk.
            kept.intersection_update(self.permanent.commit_result[1])
        if self.guard is not None:
            kept.update(self.guard.protected.intersection(self.paths))
        gone = set(self.paths).difference(kept)
        try:
            stack = self.viewer.undo_stack
            owned = {id(a) for a in self.actions if a.get("committing") is self.marker}
            stack[:] = [a for a in stack if id(a) not in owned]
            # Both later deletes and kept photos still count the discarded
            # slots. A rescan may already have excluded all pending paths.
            gaps = {p: i for a in self.photos for p, i in a["folder_positions"].items()
                    if p in gone}
            rebase_after_purge(chain(stack, self.photos), gaps)
            full = getattr(self.viewer, "_unfiltered_images", None)
            if full and not gone.isdisjoint(full):
                self.viewer._unfiltered_images = [p for p in full if p not in gone]
            if self._view_active():
                self._refresh(kept)
        finally:
            self._release()
        if self.guard is not None and (self.closing or self._view_active()):
            notify_protected(self.window, self.guard.protected, closing=self.closing)

    def _view_active(self) -> bool:
        return not self.closing and getattr(self.window, "viewer", None) is self.viewer

    def _refresh(self, kept: set[str]) -> None:
        if self.external:
            refresh = getattr(getattr(self.window, "tree", None), "refresh_pending_hidden", None)
            if callable(refresh):
                refresh()
        # Updating the tree can deliver a nested close or viewer replacement.
        if not kept or not self._view_active() or not hasattr(self.viewer, "model"):
            return
        rows = []
        for action in self.photos:
            selected = (i for i, path in enumerate(action["deleted_paths"]) if path in kept)
            rows.extend(take_photos(action, selected))
        restore_images(self.viewer, rows)
