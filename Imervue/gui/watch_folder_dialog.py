"""Watched-folder automation dialog.

Pick a folder and a develop preset; while watching, every new image dropped
into the folder gets that preset assigned (non-destructively, through the
recipe store) — a hands-off ingest pipeline. The detection / dispatch logic
lives in :mod:`Imervue.system.watch_folder`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Imervue.gpu_image_view.actions.recipe_commands import notify_recipe_changes
from Imervue.gui.dialog_rows import folder_picker_row
from Imervue.gui.live_language import UserNameComboBox
from Imervue.image.develop_presets import DevelopPresetStore, write_preset
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeChanges, recipe_store
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.watch_folder import WatchFolderService, has_active_writer
from Imervue.user_settings.user_setting_dict import user_setting_dict

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

logger = logging.getLogger("Imervue.gui.watch_folder_dialog")
_WRITER_CHECK_MS = 500


class _PendingReason(Enum):
    PRESET_MISSING = auto()
    WRITING = auto()
    SAVE_FAILED = auto()
    SCAN_FAILED = auto()


@dataclass
class _PendingBatch:
    recipe: Recipe | None
    paths: set[str]
    completed: frozenset[str]
    reason: _PendingReason


def _ready_photos(paths: list[str]) -> tuple[list[str], set[str]]:
    ready, writing = [], set()
    for path in paths:
        try:
            if has_active_writer(path):
                writing.add(path)
            elif Path(path).stat().st_size:
                ready.append(path)
        except OSError as exc:
            logger.debug("Waiting for watched photo %s: %s", path, exc)
    return ready, writing


class WatchFolderDialog(QDialog):
    """Start/stop watching a folder and auto-apply a develop preset."""

    def __init__(self, viewer: GPUImageView, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._preset_store = DevelopPresetStore(user_setting_dict)
        self._service = WatchFolderService(parent=self)
        self._service.arrived.connect(self._process)
        self._service.scan_status_changed.connect(self._on_scan_status_changed)
        self._writer_timer = QTimer(self)
        self._writer_timer.setSingleShot(True)
        self._writer_timer.setInterval(_WRITER_CHECK_MS)
        self._writer_timer.timeout.connect(self._check_writers)
        self._pending: _PendingBatch | None = None
        self._count = 0
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("watch_folder_title", "Watched Folder"))
        self.setMinimumWidth(460)
        self._build_ui(lang)
        self._preset_combo.currentIndexChanged.connect(self._update_status)
        self._update_status()

    def _build_ui(self, lang: dict) -> None:
        folder_row, self._folder_edit = folder_picker_row(
            lang.get("duplicate_source", "Source folder:"), self._browse)
        self._recursive = QCheckBox(lang.get("duplicate_recursive", "Include subfolders"))
        self._scope = [folder_row.itemAt(i).widget() for i in range(folder_row.count())]
        self._scope.append(self._recursive)

        self._preset_combo = UserNameComboBox()
        self._preset_combo.addItems(self._preset_store.names())

        self._toggle = QPushButton(lang.get("watch_folder_start", "Start Watching"))
        self._toggle.clicked.connect(self._toggle_watching)
        self._status = QLabel("")
        self._status.setTextFormat(Qt.TextFormat.PlainText)
        self._status.setWordWrap(True)
        self._status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._retry = QPushButton(lang.get("image_issues_retry", "Retry"))
        self._retry.clicked.connect(self._retry_pending)
        self._retry.hide()

        layout = QVBoxLayout(self)
        layout.addLayout(folder_row)
        layout.addWidget(self._recursive)
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel(lang.get("watch_folder_preset", "Apply preset:")))
        preset_row.addWidget(self._preset_combo, 1)
        layout.addLayout(preset_row)
        layout.addWidget(self._toggle)
        layout.addWidget(self._status)
        layout.addWidget(self._retry)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self)
        if folder:
            self._folder_edit.setText(folder)

    def _selected_preset(self) -> Recipe | None:
        name = self._preset_combo.currentText()
        return self._preset_store.get(name) if name.strip() else None

    def _refresh_choices(self) -> None:
        name = self._preset_combo.currentText()
        names = self._preset_store.names()
        with QSignalBlocker(self._preset_combo):
            self._preset_combo.clear()
            self._preset_combo.addItems(names)
            self._preset_combo.setCurrentIndex(names.index(name) if name in names else -1)
            self._preset_combo.refresh_name_tip()

    def _toggle_watching(self) -> None:
        if self._service.root:
            self._stop()
            return
        if self._selected_preset() is None:
            self._refresh_choices()
            self._update_status()
            return
        root = self._folder_edit.text().strip()
        if self._service.start(root, recursive=self._recursive.isChecked()):
            self._update_status()
        else:
            self._status.setText(language_wrapper.language_word_dict.get(
                "watch_folder_unavailable", "Could not watch this folder."))

    def _stop(self) -> None:
        self._writer_timer.stop()
        self._service.stop()
        self._pending = None
        self._count = 0
        self._update_status()

    def _process(self, paths: list[str]) -> None:
        if self._pending is not None:
            self._pending.paths.update(paths)
            self._update_status()
            return
        recipe = self._selected_preset()
        if recipe is None:
            self._pending = _PendingBatch(
                None, set(paths), frozenset(), _PendingReason.PRESET_MISSING)
            self._refresh_choices()
            self._update_status()
            return
        self._apply(recipe, paths)

    def _retry_pending(self) -> None:
        pending = self._pending
        current = self._service.recheck()
        if current is None or pending is None or self._pending is not pending:
            return
        pending.paths.intersection_update(current)
        if not pending.paths:
            self._pending = None
            self._update_status()
            return
        recipe = pending.recipe if pending.recipe is not None else self._selected_preset()
        if recipe is None:
            self._refresh_choices()
            self._update_status()
            return
        self._apply(recipe, sorted(pending.paths), pending.completed)

    def _on_scan_status_changed(self) -> None:
        pending = self._pending
        if self._service.scan_failed and pending and pending.reason is _PendingReason.WRITING:
            self._writer_timer.stop()
            pending.reason = _PendingReason.SCAN_FAILED
        self._update_status()

    def _check_writers(self) -> None:
        pending = self._pending
        if pending is None or pending.reason is not _PendingReason.WRITING:
            return
        self._writer_timer.stop()
        try:
            if all(has_active_writer(path) for path in pending.paths):
                self._writer_timer.start()
                return
        except OSError as exc:
            logger.debug("Cannot check a watched photo for an active writer: %s", exc)
            pending.reason = _PendingReason.SAVE_FAILED
            self._update_status()
            return
        self._retry_pending()

    def _apply(
        self, recipe: Recipe, paths: list[str], completed: frozenset[str] = frozenset(),
    ) -> None:
        ready, writing = _ready_photos(paths)
        changes = RecipeChanges()
        if ready:
            try:
                changes = write_preset(recipe, ready, recipe_store, completed_identities=completed)
            except (OSError, ValueError, RuntimeError):
                logger.exception("Could not apply a preset to watched photos")
        waiting = set(paths).difference(changes.paths, changes.already_applied)
        self._pending = None
        if waiting:
            reason = _PendingReason.WRITING if waiting == writing else _PendingReason.SAVE_FAILED
            self._pending = _PendingBatch(recipe, waiting, completed | changes.identities, reason)
            if reason is _PendingReason.WRITING:
                self._writer_timer.start()
        self._count += len(changes.paths)
        self._update_status()
        if changes.paths:
            notify_recipe_changes(self._viewer, changes)

    def _update_status(self) -> None:
        lang = language_wrapper.language_word_dict
        root = self._service.root
        for control in self._scope:
            control.setEnabled(not root)
        pending = self._pending
        missing = pending is not None and pending.reason is _PendingReason.PRESET_MISSING
        self._preset_combo.setEnabled(pending is None or missing)
        manual = pending is not None and pending.reason is not _PendingReason.WRITING
        self._retry.setVisible(manual or self._service.scan_failed)
        self._status.setToolTip(root)
        if not root:
            self._toggle.setText(lang.get("watch_folder_start", "Start Watching"))
            ready = self._selected_preset() is not None
            self._toggle.setEnabled(ready)
            self._status.setText("" if ready else lang.get(
                "watch_folder_preset_required",
                "Save a preset in Develop Presets or select a valid preset before starting."))
            return
        self._toggle.setEnabled(True)
        self._toggle.setText(lang.get("watch_folder_stop", "Stop Watching"))
        path = self._status.fontMetrics().elidedText(
            root, Qt.TextElideMode.ElideMiddle, self.minimumWidth() - 60)
        status = lang.get("watch_folder_watching", "Watching {path} — {n} processed").format(
            path=path, n=self._count)
        if self._service.scan_failed:
            status += "\n" + lang.get("watch_folder_unavailable", "Could not watch this folder.")
        if pending is not None:
            waiting = f"{lang.get('jobs_pending', 'Pending')} {len(pending.paths)}"
            if pending.reason is _PendingReason.SAVE_FAILED:
                waiting = f"{lang.get('annotation_save_failed', 'Save failed')} — {waiting}"
            elif missing:
                waiting += "\n" + lang.get(
                    "watch_folder_preset_missing", "Select a valid preset and click Retry.")
            status += f"\n{waiting}"
        self._status.setText(status)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.LanguageChange and self._service.root:
            self._update_status()

    def done(self, result: int) -> None:
        """Stop importing on every dialog exit, including Escape."""
        self._stop()
        super().done(result)


def open_watch_folder(viewer: GPUImageView) -> None:
    WatchFolderDialog(viewer).exec()
