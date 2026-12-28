"""Recycle Bin dialog for the soft-delete undo stack.

The viewer's ``undo_stack`` holds ``{"mode": "delete", ...}`` actions whose
files are kept on disk until ``commit_pending_deletions`` runs at app
shutdown. Until then a deletion is reversible. This dialog surfaces every
*pending* deletion so users can:

* See exactly what will go to the system Recycle Bin at shutdown.
* Restore selected items together in the current folder's browse order.
* Permanently delete individual items right now — the entry leaves the undo
  stack immediately and the disk work runs on a background worker in
  grouped batches (see :mod:`Imervue.system.trash_ops`).

Design notes:

* Each row keeps the original action and the path displayed to the user.
  A stale selection refreshes the list before any files are affected.
* Removing paths keeps ``deleted_paths`` and ``indices`` aligned and marks
  empty actions restored so shutdown skips them.
* The list view is read-only; users act on the toolbar / context-menu
  buttons, not by editing rows.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from Imervue.gpu_image_view.actions.delete import pending_deletion_list
from Imervue.gpu_image_view.actions.delete_observation import cancel_observations, guard_for
from Imervue.gpu_image_view.actions.restore import (
    RestorePhoto, rebase_after_purge, reload_thumbnail, restore_images, take_photos,
)
from Imervue.gui.confirmed_purge import ConfirmedPurgeMixin
from Imervue.gui.deletion_notice import notify_protected
from Imervue.gui.dialog_rows import confirm_paths
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

logger = logging.getLogger("Imervue.recycle_bin")


# ---------------------------------------------------------------------------
# Pure helpers — no Qt, no I/O. Tested directly.
# ---------------------------------------------------------------------------


# Soft-delete action modes the Recycle Bin surfaces. ``delete`` is an image
# removed from the viewer list (kept on disk, restored back into the list);
# ``delete_external`` is a folder / non-list file deleted from the file tree
# (kept on disk, hidden from the tree, sent to the OS trash only at shutdown).
_PENDING_MODES = ("delete", "delete_external")


def list_pending_entries(undo_stack: list[dict]) -> list[dict]:
    """Flatten an undo-stack into one entry per pending deletion.

    Each entry exposes the indices we need to mutate the original action
    in-place: ``action_idx`` is the index into ``undo_stack``, ``path_idx``
    is the position inside that action's ``deleted_paths`` list. ``kind`` is
    ``"image"`` for viewer-list deletions or ``"external"`` for folder / file
    tree deletions, so restore can pick the right recovery.
    """
    entries: list[dict] = []
    for action_idx, action in enumerate(undo_stack):
        mode = action.get("mode")
        if mode not in _PENDING_MODES or action.get("restored"):
            continue
        kind = "external" if mode == "delete_external" else "image"
        paths = action.get("deleted_paths", [])
        indices = action.get("indices", [])
        for path_idx, path in enumerate(paths):
            entries.append({
                "action_idx": action_idx,
                "path_idx": path_idx,
                "path": path,
                "kind": kind,
                "original_index": indices[path_idx] if path_idx < len(indices) else 0,
            })
    return entries


def pending_external_paths(undo_stack: list[dict]) -> set[str]:
    """Return the folder / file-tree paths still pending soft-deletion.

    These are kept on disk but hidden from the file tree until the user
    restores them or the app commits the deletions at shutdown.
    """
    out: set[str] = set()
    for action in undo_stack:
        if action.get("mode") == "delete_external":
            if not action.get("restored"):
                out.update(action.get("deleted_paths", []))
            out.update(action.get("purging_paths", ()))
    return out


def remove_path_from_action(action: dict, path_idx: int) -> tuple[str, int] | None:
    """Pop the ``path_idx``-th deletion from ``action``.

    Returns ``(path, original_index)`` so the caller can restore it, or
    ``None`` if the index is out of range. Marks the action ``restored``
    when its last path is removed so the commit hook skips it.
    """
    paths = action.get("deleted_paths", [])
    indices = action.get("indices", [])
    if path_idx < 0 or path_idx >= len(paths):
        return None
    path = paths.pop(path_idx)
    original_index = indices.pop(path_idx) if path_idx < len(indices) else 0
    if not paths:
        action["restored"] = True
    return path, original_index


# ---------------------------------------------------------------------------
# Dialog
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, eq=False)
class _PendingRow:
    """Qt copies plain dicts in item data. Keep the original action by identity."""

    action: dict
    action_idx: int
    path_idx: int
    path: str
    kind: str
    original_index: int

    def is_current(self, stack: list[dict]) -> bool:
        """Check the displayed path against its original slot in the live action."""
        if not 0 <= self.action_idx < len(stack) or stack[self.action_idx] is not self.action:
            return False
        mode = "delete_external" if self.kind == "external" else "delete"
        if (self.action.get("mode") != mode or self.action.get("restored")
                or self.action.get("committing")):
            return False
        paths = self.action.get("deleted_paths", [])
        if not 0 <= self.path_idx < len(paths) or paths[self.path_idx] != self.path:
            return False
        indices = self.action.get("indices", [])
        index = indices[self.path_idx] if self.path_idx < len(indices) else 0
        return index == self.original_index


def _observations_for(action: dict, paths: list[str]) -> dict:
    sources = action.get("observations")
    if not isinstance(sources, Mapping):
        return {}
    return {path: sources[path] for path in paths if path in sources}


def _release_restored(rows: list[_PendingRow], stack: list[dict]) -> None:
    changed = {row.action_idx: row.action for row in rows if "observations" in row.action}
    complete = [action for action in changed.values() if not action["deleted_paths"]]
    cancel_observations(complete, stack)
    for action in changed.values():
        if action["deleted_paths"]:
            action["observations"] = _observations_for(action, action["deleted_paths"])
        else:
            del action["observations"]


def _detach_photos(rows: list[_PendingRow]) -> list[RestorePhoto]:
    """Detach selected paths in one pass per action, preserving unselected indices."""
    result = []
    for _, group in groupby(reversed(rows), key=lambda row: row.action_idx):
        selected = list(group)
        action = selected[0].action
        result.extend(take_photos(action, (row.path_idx for row in selected)))
        removed = {row.path_idx for row in selected}
        for key in ("deleted_paths", "indices"):
            if key in action:
                action[key][:] = [item for i, item in enumerate(action[key]) if i not in removed]
        if not action["deleted_paths"]:
            action["restored"] = True
    return result


def _without_rows(original: dict, omitted: set[int]) -> dict:
    paths = [path for i, path in enumerate(original["deleted_paths"]) if i not in omitted]
    rows = {"deleted_paths": paths, "restored": not paths}
    if "indices" in original:
        rows["indices"] = [index for i, index in enumerate(original["indices"]) if i not in omitted]
    if "folder_positions" in original:
        positions = original["folder_positions"]
        rows["folder_positions"] = {path: positions[path] for path in paths if path in positions}
    if "observations" in original:
        rows["observations"] = _observations_for(original, paths)
    return rows


@dataclass(slots=True)
class _PurgeAction:
    """Retain the exact confirmed rows until the worker reports which ones failed."""

    action: dict
    action_idx: int
    original: dict
    selected: set[int]
    paths: tuple[str, ...]

    @classmethod
    def detach(cls, rows: list[_PendingRow]) -> _PurgeAction:
        action = rows[0].action
        original = action.copy()
        for key in ("deleted_paths", "indices", "folder_positions"):
            if key in action:
                original[key] = action[key].copy()
        if "observations" in action:
            original["observations"] = _observations_for(action, original["deleted_paths"])
        selected = {row.path_idx for row in rows}
        paths = tuple(row.path for row in rows)
        action.update(_without_rows(original, selected))
        action["purging_paths"] = paths
        return cls(action, rows[0].action_idx, original, selected, paths)

    def settle(self, stack: list[dict], live: set[int], failed: set[str]) -> dict | None:
        """Return the surviving action whose folder ranks still predate this operation."""
        action = self.action
        owns = action.get("purging_paths") is self.paths
        if owns:
            del action["purging_paths"]
        original = self.original
        paths = original["deleted_paths"]
        retry = {i for i in self.selected if paths[i] in failed}
        expected = _without_rows(original, self.selected)
        if (owns and id(action) in live and action.get("mode") == original["mode"]
                and not action.get("committing")
                and all(action.get(key) == value for key, value in expected.items())):
            if retry:
                action.update(_without_rows(original, self.selected - retry))
            return action
        if not retry:
            return None
        # Another undo or commit replaced the action. Never modify its replacement.
        recovery = _without_rows(original, set(range(len(paths))) - retry)
        recovery["mode"] = original["mode"]
        if "undo_index" in original:
            recovery["undo_index"] = original["undo_index"]
        stack.insert(self.action_idx, recovery)
        return recovery


class RecycleBinDialog(ConfirmedPurgeMixin, QDialog):
    """Lists pending soft-deletions with per-item restore / purge."""

    def __init__(self, viewer: GPUImageView, parent=None):
        super().__init__(parent)
        self._viewer = viewer
        self._worker = None
        self._purge: list[_PurgeAction] | None = None
        self._purge_peers: list[dict] = []
        self._confirming = False
        self._reviewing = False
        self._close_after_review: int | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("recycle_bin_title", "Recycle Bin"))
        self.setModal(True)
        self.resize(680, 420)

        layout = QVBoxLayout(self)
        self._tree = self._build_tree()
        layout.addWidget(self._tree)
        layout.addLayout(self._build_buttons())

        self.refresh()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def _build_tree(self) -> QTreeWidget:
        lang = language_wrapper.language_word_dict
        tree = QTreeWidget()
        tree.setColumnCount(2)
        tree.setHeaderLabels([
            lang.get("recycle_bin_col_name", "Name"),
            lang.get("recycle_bin_col_path", "Path"),
        ])
        tree.setRootIsDecorated(False)
        tree.setUniformRowHeights(True)
        tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        tree.setSortingEnabled(True)
        header = tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        return tree

    def _build_buttons(self) -> QHBoxLayout:
        lang = language_wrapper.language_word_dict
        row = QHBoxLayout()

        self._restore_button = QPushButton(lang.get("recycle_bin_restore", "Restore"))
        self._restore_button.clicked.connect(self._restore_selected)
        row.addWidget(self._restore_button)

        self._purge_button = QPushButton(lang.get("recycle_bin_purge", "Delete Forever"))
        self._purge_button.clicked.connect(self._purge_selected)
        row.addWidget(self._purge_button)

        row.addStretch(1)

        btn_close = QPushButton(lang.get("close", "Close"))
        btn_close.clicked.connect(self.accept)
        row.addWidget(btn_close)
        return row

    # ------------------------------------------------------------------
    # Refresh / population
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        self._tree.clear()
        stack = self._viewer.undo_stack.copy()
        for entry in list_pending_entries(stack):
            row = _PendingRow(action=stack[entry["action_idx"]], **entry)
            item = QTreeWidgetItem([Path(row.path).name if row.path else "", row.path])
            item.setData(0, Qt.ItemDataRole.UserRole, row)
            self._tree.addTopLevelItem(item)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _selected_entries(self) -> list[_PendingRow]:
        """Validate the whole selection and pop higher indices first to avoid shifts."""
        rows = [item.data(0, Qt.ItemDataRole.UserRole) for item in self._tree.selectedItems()]
        if any(not row.is_current(self._viewer.undo_stack) for row in rows):
            self.refresh()
            return []
        return sorted(rows, key=lambda row: (row.action_idx, row.path_idx), reverse=True)

    def _actions_blocked(self) -> bool:
        return (self._confirming or self._purge is not None or self._busy()
                or any(action.get("purging_paths") for action in self._viewer.undo_stack))

    def done(self, result: int) -> None:
        """Defer retirement while disabling this bin would disable the review's Close button."""
        if self._reviewing:
            if self._close_after_review is None:
                self._close_after_review = result
            return
        super().done(result)

    def _restore_selected(self) -> None:
        if self._actions_blocked():
            return
        entries = self._selected_entries()
        if not entries:
            return
        external = [entry for entry in entries if entry.kind == "external"]
        if external:
            for entry in external:
                self._detach_entry(entry)
            _release_restored(external, self._viewer.undo_stack)
            self._restore_external()
        photos = [entry for entry in entries if entry.kind == "image"]
        if photos and all(row.is_current(self._viewer.undo_stack) for row in photos):
            detached = _detach_photos(photos)
            _release_restored(photos, self._viewer.undo_stack)
            restore_images(self._viewer, detached, reload=self._reload_thumbnail)
        self.refresh()

    def _restore_external(self) -> None:
        """Un-hide restored folders / files by re-syncing the file tree."""
        tree = getattr(self._main_window(), "tree", None)
        refresh = getattr(tree, "refresh_pending_hidden", None)
        if callable(refresh):
            refresh()

    def _reload_thumbnail(self, path: str) -> None:
        reload_thumbnail(self._viewer, path)

    def _purge_selected(self) -> None:
        """Detach the selected entries, then delete them on a worker thread.

        The undo stack and the list are updated immediately so the dialog
        stays live; the disk work is batched and backgrounded because one
        ``send2trash`` shell call costs ~0.27 s, which froze the dialog for
        minutes when purging a few hundred entries one at a time.
        """
        if self._actions_blocked():
            return
        entries = self._selected_entries()
        if not entries or any(not row.path or not row.path.strip() for row in entries):
            return
        external = dict.fromkeys(row.path for row in entries if row.kind == "external")
        trash_paths = list(external)
        unlink_paths = list(dict.fromkeys(row.path for row in entries if row.path not in external))
        visible = self.isVisible()
        self._confirming = True
        try:
            confirmed = self._confirm_purge(unlink_paths + trash_paths)
        finally:
            self._confirming = False
        if not confirmed or (visible and not self.isVisible()) or self._actions_blocked():
            return
        if self._selected_entries() != entries:
            return
        self._purge = [_PurgeAction.detach(list(group))
                       for _, group in groupby(entries, key=lambda row: row.action_idx)]
        self._purge_peers = [
            action for action in self._viewer.undo_stack
            if action.get("folder_positions") and not action.get("purging_paths")
        ]
        try:
            self._purge_in_background(unlink_paths, trash_paths)
        except (OSError, RuntimeError):
            logger.exception("Cannot start the Recycle Bin purge")
            self._settle_purge(unlink_paths + trash_paths)
        if self._purge is not None:
            self._restore_button.setEnabled(False)
            self._purge_button.setEnabled(False)
            self.refresh()

    def _confirm_purge(self, paths: list[str]) -> bool:
        lang = language_wrapper.language_word_dict
        title = lang.get("recycle_bin_purge", "Delete Forever")
        message = lang.get(
            "recycle_bin_purge_confirm",
            "Permanently delete {count} item(s)? This cannot be undone.",
        ).format(count=len(paths))
        return confirm_paths(self, title, message, paths, title)

    def _detach_entry(self, entry: _PendingRow) -> tuple[str, int] | None:
        """Restoring a previous row can trigger callbacks that change the stack."""
        if not entry.is_current(self._viewer.undo_stack):
            return None
        return remove_path_from_action(entry.action, entry.path_idx)

    def _purge_in_background(self, unlink_paths: list[str],
                             trash_paths: list[str]) -> None:
        """Run the actual deletions on a worker so the dialog stays responsive."""
        if not unlink_paths and not trash_paths:
            return
        from Imervue.system.trash_ops import FilePurgeWorker
        guard = guard_for(group.original for group in self._purge)
        worker = FilePurgeWorker(unlink_paths, trash_paths, parent=self, guard=guard)
        worker.progress.connect(self._on_purge_progress)
        worker.finished_with.connect(self._on_purge_finished)
        self._worker = worker
        worker.start()

    def _main_window(self):
        return getattr(self._viewer, "main_window", None)

    @Slot(int, int)
    def _on_purge_progress(self, done: int, total: int) -> None:
        if self._purge is None or self.sender() is not self._worker:
            return
        window = self._main_window()
        if hasattr(window, "show_progress"):
            window.show_progress(done, total)

    @Slot(list, list)
    def _on_purge_finished(self, _removed: list, failed: list) -> None:
        if self._purge is None or self.sender() is not self._worker:
            return
        self._settle_purge(failed)

    def _settle_purge(self, failed: list[str]) -> None:
        actions, self._purge = self._purge, None
        try:
            viewer = self._viewer
            stack = viewer.undo_stack
            guard = getattr(self._worker, "guard", None)
            protected = guard.protected if guard is not None else set()
            targets = {path for group in actions for path in group.paths}
            failures = targets.intersection(failed).difference(protected)
            retained = failures | targets.intersection(protected)
            gone = targets - retained
            live = {id(action) for action in stack}
            survivors = [a for a in self._purge_peers if id(a) in live and not a.get("committing")]
            self._purge_peers.clear()
            retry = retained.difference(pending_deletion_list(stack))
            for group in reversed(actions):
                remaining = group.settle(stack, live, retry)
                if remaining is not None:
                    survivors.append(remaining)
            # A stack rebuild can copy this batch's marker onto a replacement action.
            markers = {id(group.paths) for group in actions}
            for action in stack:
                if id(action.get("purging_paths")) in markers:
                    del action["purging_paths"]
            removed = {p: i for group in actions
                       for p, i in group.original.get("folder_positions", {}).items() if p in gone}
            rebase_after_purge(survivors, removed)
            full = getattr(viewer, "_unfiltered_images", None)
            if full and not gone.isdisjoint(full):
                viewer._unfiltered_images = [path for path in full if path not in gone]
            if any(group.original["mode"] == "delete_external" for group in actions):
                self._restore_external()
            self.refresh()
            if failures:
                self._warn_failed(len(failures))
            if protected:
                self._reviewing = self.isVisible()
                notify_protected(self._main_window(), protected,
                                 modal_parent=self if self._reviewing else None)
        finally:
            self._reviewing = False
            if self._close_after_review is not None:
                result, self._close_after_review = self._close_after_review, None
                super().done(result)
            self._restore_button.setEnabled(True)
            self._purge_button.setEnabled(True)
            self._finish_confirmed_purge(close=False)

    def _warn_failed(self, count: int) -> None:
        toast = getattr(self._main_window(), "toast", None)
        if toast is not None:
            lang = language_wrapper.language_word_dict
            toast.warning(
                lang.get(
                    "recycle_bin_purge_failed",
                    "Couldn't delete {count} item(s)",
                ).format(count=count),
            )
        logger.warning("Recycle Bin purge failed on %d path(s)", count)


def open_recycle_bin_dialog(viewer: GPUImageView, parent=None) -> None:
    dlg = RecycleBinDialog(viewer, parent=parent)
    dlg.exec()
