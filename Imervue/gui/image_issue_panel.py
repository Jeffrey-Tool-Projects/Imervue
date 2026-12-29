"""Central image load issue panel."""
from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from enum import IntEnum, auto
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from Imervue.gpu_image_view.actions.delete import pending_deleted_paths
from Imervue.gpu_image_view.tile_loader_results import image_is_current
from Imervue.gui.file_filters import viewer_filter
from Imervue.gui.image_view_removal import remove_from_view
from Imervue.gui.main_window_browse import open_listed_image
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.file_manager import reveal_or_warn
from Imervue.system.qt_timers import call_later

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow


class IssueSource(IntEnum):
    """The first unresolved source supplies the row text and the Retry action."""

    FULL = auto()
    OFFLINE = auto()
    THUMBNAIL = auto()


class ImageIssuePanel(QWidget):
    """List of failed/offline images with recovery actions."""

    def __init__(self, ui: ImervueMainWindow):
        super().__init__(ui)
        self._ui = ui
        self._issues: dict[str, str] = {}
        self._reports: dict[str, dict[IssueSource, str]] = {}
        self._items: dict[str, QListWidgetItem] = {}
        self._sort_keys: list[str] = []
        self._pending_top: int | None = None
        lang = language_wrapper.language_word_dict

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(QLabel(lang.get(
            "image_issues_title",
            "Image load issues",
        )))

        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self._list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerItem)
        layout.addWidget(self._list, stretch=1)

        row = QHBoxLayout()
        actions = (
            ("image_issues_retry", "Retry", self.retry_selected),
            ("image_issues_reveal", "Reveal", self.reveal_selected),
            ("image_issues_remove", "Remove", self.remove_selected),
            ("missing_relocate", "Relocate Missing File...", self.relocate_selected),
        )
        for key, fallback, slot in actions:
            btn = QPushButton(lang.get(key, fallback))
            btn.clicked.connect(slot)
            row.addWidget(btn)
        layout.addLayout(row)

    def add_issue(self, path: str, message: str) -> None:
        """Show a standalone failure, using the thumbnail retry if one is available."""
        viewer = getattr(self._ui, "viewer", None)
        source = (IssueSource.THUMBNAIL if path in getattr(viewer, "tile_errors", {})
                  else IssueSource.OFFLINE)
        self.update_issue(path, message, source=source)

    def update_issue(self, path: str, message: str | None, *, source: IssueSource) -> None:
        """Keep each failure until its own recovery, even during a retry."""
        if not path:
            return
        if message is None:
            reports = self._reports.get(path)
            if not reports:
                return
            reports.pop(source, None)
            # Fresh pixels also prove availability. A file scan alone proves no decode.
            reports.pop(IssueSource.OFFLINE, None)
            if not reports:
                self.clear_issue(path)
                return
            message = reports[min(reports)]
            if message == self._issues[path]:
                return
        else:
            reports = self._reports.setdefault(path, {})
            message = message or "Load failed"
            reports[source] = message
            if source is not min(reports):
                return
        self._show_issue(path, message)

    def _show_issue(self, path: str, message: str) -> None:
        if self._issues.get(path) != message:
            self._issues[path] = message
            name = Path(path).name
            text = f"{name} - {message}"
            if path in self._items:
                self._items[path].setText(text)
            else:
                item = QListWidgetItem(text)
                item.setToolTip(path)
                item.setData(Qt.ItemDataRole.UserRole, path)
                self._items[path] = item
                key = name.lower()
                row = bisect_right(self._sort_keys, key)
                self._sort_keys.insert(row, key)
                self._shift_top(row, 1)
                self._list.insertItem(row, item)
        dock = getattr(self._ui, "_image_issue_dock", None)
        if dock is not None:
            dock.show()

    def clear_issue(self, path: str) -> None:
        self.clear_issues((path,))

    def clear_issues(self, paths: Iterable[str]) -> None:
        """Drop only resolved rows, in reverse order so the earlier rows stay valid."""
        resolved = {path for path in paths if path in self._items}
        if not resolved:
            return
        if self._list.currentIndex().data(Qt.ItemDataRole.UserRole) in resolved:
            # Otherwise Qt can make an unrelated neighbour the new action target.
            self._list.selectionModel().clearCurrentIndex()
        if len(resolved) == len(self._items):
            self._pending_top = None
            self._issues.clear()
            self._reports.clear()
            self._items.clear()
            self._sort_keys.clear()
            self._list.model().removeRows(0, len(resolved))
            return
        rows = sorted((self._list.row(self._items[path]), path) for path in resolved)
        while rows:
            start = stop = rows[-1][0] + 1
            while rows and rows[-1][0] == start - 1:
                start, path = rows.pop()
                del self._issues[path]
                del self._reports[path]
                del self._items[path]
            self._shift_top(start, start - stop)
            del self._sort_keys[start:stop]
            self._list.model().removeRows(start, stop - start)

    def _shift_top(self, row: int, delta: int) -> None:
        """Keep the same top item through a burst without forcing layout for every row."""
        if not self._list.isVisible():
            return
        top = self._pending_top
        if top is None:
            top = self._list.verticalScrollBar().value()
            if not top and not self._list.selectionModel().hasSelection():
                return
        if row > top or (row == top and delta < 0):
            return
        if self._pending_top is None:
            call_later(0, self, lambda: self._restore_top(top))
        self._pending_top = max(row, top + delta)

    def _restore_top(self, original: int) -> None:
        top, self._pending_top = self._pending_top, None
        if top is not None and self._list.verticalScrollBar().value() == original:
            index = self._list.model().index(top, 0)
            self._list.scrollTo(index, QListWidget.ScrollHint.PositionAtTop)

    def issue_count(self) -> int:
        return len(self._issues)

    def selected_paths(self) -> list[str]:
        """Return paths in display order even when Qt splits or reorders selection ranges."""
        selected = self._list.selectionModel().selectedIndexes()
        selected.sort(key=lambda index: index.row())
        return [index.data(Qt.ItemDataRole.UserRole) for index in selected]

    def retry_selected(self) -> None:
        """Only one full load can run, but each selected thumbnail can retry."""
        viewer = self._ui.viewer
        pending = pending_deleted_paths(getattr(viewer, "undo_stack", []))
        first: dict[IssueSource, str] = {}
        for path in self.selected_paths():
            source = min(self._reports.get(path, ()), default=None)
            if source is None or source in first or path in pending:
                continue
            if not image_is_current(viewer, path):
                continue
            if source is IssueSource.THUMBNAIL:
                from Imervue.gpu_image_view.tile_loader import _retry_thumbnail
                _retry_thumbnail(viewer, path, viewer._load_generation)
            else:
                first[source] = path
        target = first.get(IssueSource.FULL) or first.get(IssueSource.OFFLINE)
        if target:
            # Cached pixels from before a drive disconnected cannot prove it is back.
            prefetch = getattr(viewer, "_prefetch", None)
            if prefetch is not None and target in getattr(viewer, "offline_paths", ()):
                prefetch.discard_paths({target})
            open_listed_image(self._ui, target)

    def reveal_selected(self) -> None:
        paths = self.selected_paths()
        if not paths:
            return
        reveal_or_warn(paths[0])

    def remove_selected(self) -> None:
        remove_from_view(self._ui, set(self.selected_paths()), self)

    def relocate_selected(self) -> None:
        paths = self.selected_paths()
        if not paths:
            return
        old_path = paths[0]
        issue = self._issues[old_path]
        source = min(self._reports[old_path])
        item = self._items[old_path]

        def unchanged() -> bool:
            return (isValid(self) and self._items.get(old_path) is item
                    and min(self._reports[old_path], default=None) is source
                    and self._issues.get(old_path) == issue)

        lang = language_wrapper.language_word_dict
        new_path, _ = QFileDialog.getOpenFileName(
            self,
            lang.get("missing_relocate", "Relocate Missing File..."),
            str(Path(old_path).parent),
            viewer_filter(),
        )
        if not new_path or not unchanged() or not isValid(self._ui):
            return
        apply = getattr(self._ui, "_apply_missing_replacements", None)
        if apply is not None and apply({old_path: new_path}) and unchanged():
            self.clear_issue(old_path)
