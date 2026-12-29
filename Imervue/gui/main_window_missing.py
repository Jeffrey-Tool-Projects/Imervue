"""Missing-file handling of the main window.

When library entries point at files that no longer exist: the batch menu that
auto-matches them by name, removes them, or relocates a whole root folder,
and the migration of per-path data (ratings, tags, labels, titles,
bookmarks, library notes and cull flags) to the new paths.
``ImervueMainWindow`` mixes these methods in.
"""
from __future__ import annotations

import logging
import os
import sqlite3
from bisect import bisect_left
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QItemSelection, QItemSelectionModel, QModelIndex
from PySide6.QtWidgets import QMenu
from shiboken6 import isValid

from Imervue.gpu_image_view.actions.delete import pending_deleted_paths
from Imervue.gpu_image_view.tile_loader_results import image_is_current
from Imervue.gui.image_issue_panel import IssueSource
from Imervue.gui.image_view_removal import discard_view_paths, remove_from_view
from Imervue.image.browser_state import auto_match_same_name, relocate_root
from Imervue.image.browser_state_repair import confirmed_missing, confirmed_relinks, relink_paths
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.file_transfer import relink_saved_data

logger = logging.getLogger("Imervue.missing")


def _active_zoom_error(viewer) -> str | None:
    """A full decode can fail with the same photo's preview still on screen."""
    error = getattr(viewer, "_deep_zoom_error", None)
    if (not error or getattr(viewer, "tile_grid_mode", False)
            or getattr(viewer, "_deep_zoom_loading", None)):
        return None
    target = getattr(viewer, "_deep_zoom_path", None)
    if target:
        return error[0] if target == error[0] else None
    return error[0] if getattr(viewer, "deep_zoom", None) is None else None


def _relink_rows(viewer, mapping: dict[str, str], retry: str | None) -> None:
    before = viewer.model.images
    base = getattr(viewer, "_unfiltered_images", None) or before
    viewer._unfiltered_images, _ = relink_paths(base, mapping)
    visible, removed = relink_paths(before, mapping)
    if retry:
        if retry not in viewer._unfiltered_images:
            viewer._unfiltered_images.append(retry)
        if retry not in visible:
            visible.append(retry)
    for attr in ("current_index", "focused_tile_index"):
        row = getattr(viewer, attr, -1)
        if 0 <= row < len(before):
            shift = bisect_left(removed, row)
            if shift < len(removed) and removed[shift] == row:
                setattr(viewer, attr, visible.index(mapping[before[row]]))
            else:
                setattr(viewer, attr, row - shift)
    if retry:
        current = getattr(viewer, "current_index", -1)
        if not 0 <= current < len(visible) or visible[current] != retry:
            viewer.current_index = visible.index(retry)
    viewer.model.set_images(visible)
    selected = getattr(viewer, "selected_tiles", set())
    moved = selected.intersection(mapping)
    selected.difference_update(moved)
    selected.update(mapping[old] for old in moved)
    anchor = getattr(viewer, "_selection_anchor", None)
    if anchor in mapping:
        viewer._selection_anchor = mapping[anchor]


def _matching_rows(model, paths):
    """Use occurrence order for repeated paths, as the table does when syncing rows."""
    seen = Counter()
    for row in range(model.rowCount()):
        path = model.path_at(row)
        if path in paths:
            yield row, path, seen[path]
            seen[path] += 1


class MainWindowMissingMixin:
    """Missing-file handling of the main window."""

    def _show_missing_batch_menu(self) -> None:
        if not hasattr(self, "missing_batch_button"):
            return
        lang = language_wrapper.language_word_dict
        menu = QMenu(self)
        try:
            scan_action = menu.addAction(
                lang.get("missing_batch_scan_same_name", "Auto-match same-name files"),
            )
            remove_action = menu.addAction(
                lang.get("missing_batch_remove", "Remove missing from view"),
            )
            relocate_action = menu.addAction(
                lang.get("missing_batch_relocate_root", "Relocate root folder..."),
            )
            chosen = menu.exec(self.missing_batch_button.mapToGlobal(
                self.missing_batch_button.rect().bottomLeft(),
            ))
        finally:
            if isValid(menu):
                menu.deleteLater()
        if chosen is None or not isValid(menu) or not isValid(chosen):
            return
        if chosen is scan_action:
            self._batch_auto_match_missing()
        elif chosen is remove_action:
            self._batch_remove_missing()
        elif chosen is relocate_action:
            self._batch_relocate_root()

    def _missing_candidates(self) -> list[str]:
        paths = list(getattr(self.viewer, "_unfiltered_images", None) or [])
        paths.extend(self.viewer.model.images)
        error = _active_zoom_error(self.viewer)
        if error and getattr(self.viewer, "deep_zoom", None) is None:
            paths.append(error)
        return list(confirmed_missing(paths))

    def _batch_auto_match_missing(self) -> None:
        folder = self._current_view_folder()
        mapping = auto_match_same_name(self._missing_candidates(), folder)
        self._apply_missing_replacements(mapping)

    def _batch_remove_missing(self) -> None:
        base = getattr(self.viewer, "_unfiltered_images", None) or self.viewer.model.images
        bar = getattr(self, "_filter_bar", None)
        if bar is not None:
            bar.missing_scan.cancel()
        missing = set(confirmed_missing(base))
        removed = remove_from_view(self, missing, getattr(self, "image_issue_panel", None))
        if bar is not None:
            # remove_from_view refreshes the filter row. We just checked every survivor.
            pending = pending_deleted_paths(getattr(self.viewer, "undo_stack", []))
            total = len(base) - removed
            if pending:
                total -= sum(path in pending for path in base)
            bar.missing_scan.reset(total)
        self._toast_missing_result("missing_batch_removed_done", removed)

    def _batch_relocate_root(self) -> None:
        missing = self._missing_candidates()
        if not missing:
            self._toast_missing_result("missing_batch_none", 0)
            return
        from PySide6.QtWidgets import QFileDialog
        lang = language_wrapper.language_word_dict
        new_root = QFileDialog.getExistingDirectory(
            self,
            lang.get("missing_batch_relocate_root", "Relocate root folder..."),
            str(Path(missing[0]).parent),
        )
        if not new_root or not isValid(self):
            return
        old_root = self._common_missing_root(missing)
        self._apply_missing_replacements(relocate_root(missing, old_root, new_root))

    @staticmethod
    def _common_missing_root(paths: list[str]) -> str:
        parents = [str(Path(path).parent) for path in paths]
        try:
            return os.path.commonpath(parents)
        except ValueError:
            return parents[0] if parents else ""

    def _apply_missing_replacements(self, mapping: dict[str, str], *,
                                    open_replacement_for: str | None = None) -> bool:
        """Apply live relinks and open the confirmed path for an explicit choice or zoom retry."""
        viewer = self.viewer
        if not mapping or getattr(viewer, "model", None) is None:
            self._toast_missing_result("missing_batch_none", 0)
            return False
        active = set(getattr(viewer, "_unfiltered_images", None) or [])
        active.update(viewer.model.images)
        error = _active_zoom_error(viewer)
        if error and getattr(viewer, "deep_zoom", None) is None:
            active.add(error)
        pending = pending_deleted_paths(getattr(viewer, "undo_stack", []))
        mapping = confirmed_relinks(mapping, active, pending)
        if not mapping:
            self._toast_missing_result("missing_batch_none", 0)
            return False

        # A relink can name a different photo. Only user data and selection follow.
        try:
            relink_saved_data(mapping)
        except sqlite3.Error:
            logger.warning("Could not relink photos in the library", exc_info=True)
            self.toast.error(language_wrapper.language_word_dict.get(
                "missing_relink_failed",
                "Could not update the library. Photo paths are unchanged. Try again.",
            ))
            return False
        retry = mapping.get(open_replacement_for or error)
        _relink_rows(viewer, mapping, retry)
        discard_view_paths(self, set(mapping))
        if len(mapping) == 1:
            self.clear_image_issue(next(iter(mapping)))
        elif (panel := getattr(self, "image_issue_panel", None)) is not None:
            panel.clear_issues(mapping)
        if retry:
            viewer._deep_zoom_error = None
        row = getattr(viewer, "current_index", -1)
        visible = viewer.model.images
        self._filter_after_relink(mapping, listed=active, keep_current=bool(retry))
        # Keep a repeated row unless filtering chose another photo (e.g. a newer load).
        current = getattr(viewer, "current_index", -1)
        if (current != row and 0 <= row < len(visible) and 0 <= current < len(visible)
                and visible[current] == visible[row] and visible == viewer.model.images):
            viewer.current_index = row
        if retry and image_is_current(viewer, retry):
            # A hidden destination returns at its folder position after filtering.
            if getattr(viewer, "focused_tile_index", -1) == row:
                viewer.focused_tile_index = viewer.current_index
            viewer.tile_grid_mode = False
            viewer.load_deep_zoom_image(retry)
        self._toast_missing_result("missing_batch_relinked_done", len(mapping))
        return True

    def _filter_after_relink(self, mapping: dict[str, str], *, listed: set[str],
                             keep_current: bool) -> None:
        """The table keeps surviving rows selected. Follow the replaced ones by path."""
        apply = (self._reapply_filter_preserving_current if keep_current
                 else self._apply_image_filter)
        table = getattr(self, "image_list_view", None)
        if table is None or getattr(self, "_browse_mode", None) != "list":
            apply()
            return
        selected = set()
        target = None
        cursor = table.currentIndex()
        column = cursor.column()
        selection = table.selectionModel()
        for row, path, occurrence in _matching_rows(table.model(), mapping):
            # Rediscovered files keep their own rows. All replaced copies follow the first.
            new = mapping[path]
            destination = (new, 0 if new in listed else occurrence)
            if selection.isRowSelected(row, QModelIndex()):
                selected.add(destination)
            if row == cursor.row():
                target = destination
        apply()
        if not selected and not target:
            return
        model = table.model()
        flags = QItemSelectionModel.SelectionFlag
        rows = QItemSelection()
        for row, path, occurrence in _matching_rows(model, set(mapping.values())):
            if (path, occurrence) in selected:
                index = model.index(row, 0)
                rows.select(index, index)
            if (path, occurrence) == target:
                selection.setCurrentIndex(model.index(row, column), flags.NoUpdate)
        if not rows.isEmpty():
            selection.select(rows, flags.Select | flags.Rows)

    def _toast_missing_result(self, key: str, count: int) -> None:
        if not hasattr(self, "toast"):
            return
        lang = language_wrapper.language_word_dict
        fallback = {
            "missing_batch_none": "No missing files matched",
            "missing_batch_removed_done": "Removed {n} missing file(s)",
            "missing_batch_relinked_done": "Relinked {n} missing file(s)",
        }.get(key, "{n}")
        msg = lang.get(key, fallback).format(n=count)
        if count:
            self.toast.success(msg)
        else:
            self.toast.info(msg)

    def clear_image_issue(self, path: str) -> None:
        """Forget all reports for a removed or relocated photo."""
        panel = getattr(self, "image_issue_panel", None)
        if panel is not None:
            panel.clear_issue(path)

    def _report_image_issue(self, path: str, message: str | None, source: IssueSource) -> None:
        panel = getattr(self, "image_issue_panel", None)
        if panel is None:
            return
        if hasattr(panel, "update_issue"):
            panel.update_issue(path, message, source=source)
        elif message is None:
            panel.clear_issue(path)
        else:
            panel.add_issue(path, message)

    def record_image_issue(self, path: str, message: str) -> None:
        """A full image failed, possibly while a preview is still on screen."""
        self._report_image_issue(path, message, IssueSource.FULL)

    def resolve_full_image_issue(self, path: str) -> None:
        """Resolve a full image while keeping any remaining thumbnail failure."""
        self._report_image_issue(path, None, IssueSource.FULL)

    def update_thumbnail_issue(self, path: str, message: str | None, *, offline: bool) -> None:
        """Report a thumbnail or offline change independently of the full image."""
        source = IssueSource.OFFLINE if offline else IssueSource.THUMBNAIL
        self._report_image_issue(path, message, source)
