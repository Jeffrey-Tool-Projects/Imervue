"""
Culling dialog — filter by pick/reject/unflagged state and bulk-delete rejects.

flag-based cull flow: user marks images P (pick) or Shift+X (reject), then
opens this dialog to isolate one group or trash all rejects in a single step.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QRadioButton,
    QButtonGroup, QComboBox, QMessageBox,
)

from Imervue.gpu_image_view.actions.delete import pending_deleted_paths
from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.gui._apply_save import finalize_worker
from Imervue.library import image_index
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.gui.dialog_rows import confirm_paths
from Imervue.system.trash_ops import FilePurgeWorker
from Imervue.library.cull_plans import (
    METHOD_BLURRY, METHOD_LOW_QUALITY, METHOD_SIMILAR, plan_auto_cull,
)

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow

logger = logging.getLogger("Imervue.culling_dialog")

_FILTER_VALUES = ("all", "pick", "reject", "unflagged")
_LISTED_FAILURES = 5  # file names a failed-delete warning spells out


class _AutoCullWorker(QThread):
    """Plan an auto-cull (``library/cull_plans``) off the GUI thread; report picks/rejects."""

    done = Signal(list, list)

    def __init__(self, paths: list[str], method: str = METHOD_SIMILAR):
        super().__init__()
        self._paths = paths
        self._method = method

    def run(self) -> None:
        try:
            picks, rejects = plan_auto_cull(self._method, self._paths)
        except Exception as exc:  # a worker must always report
            logger.exception("Auto-cull failed: %s", exc)
            picks, rejects = [], []
        self.done.emit(picks, rejects)


class CullingDialog(WorkerHostMixin, QDialog):
    def __init__(self, ui: ImervueMainWindow, *, paths: list[str] | None = None):
        super().__init__(ui)
        self._ui = ui
        self._worker: _AutoCullWorker | FilePurgeWorker | None = None
        self._purge_targets: list[str] | None = None
        self._purge_joined = False
        # The photos auto-cull works on: the selection it was opened for, else the folder.
        self._scope = list(paths) if paths else None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("culling_title", "Culling"))
        self.resize(420, 260)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            lang.get("culling_explain",
                     "Filter the current folder by cull state, or permanently "
                     "delete all rejected images to disk.")
        ))

        layout.addWidget(QLabel(lang.get("culling_filter_by", "Show:")))
        self._group = QButtonGroup(self)
        radio_row = QHBoxLayout()
        labels = {
            "all": lang.get("culling_show_all", "All"),
            "pick": lang.get("culling_show_pick", "Picks only"),
            "reject": lang.get("culling_show_reject", "Rejects only"),
            "unflagged": lang.get("culling_show_unflagged", "Unflagged only"),
        }
        self._radios: dict[str, QRadioButton] = {}
        for value in _FILTER_VALUES:
            r = QRadioButton(labels[value])
            self._group.addButton(r)
            radio_row.addWidget(r)
            self._radios[value] = r
        self._radios["all"].setChecked(True)
        layout.addLayout(radio_row)

        self._apply_btn = QPushButton(lang.get("culling_apply_filter", "Apply filter"))
        self._apply_btn.clicked.connect(self._apply_filter)
        layout.addWidget(self._apply_btn)

        layout.addSpacing(12)
        layout.addWidget(QLabel(lang.get("culling_auto_label", "Auto-cull:")))
        self._method = QComboBox()
        for method, key, fallback in (
                (METHOD_SIMILAR, "culling_auto_pick", "Pick sharpest per similar group"),
                (METHOD_BLURRY, "batch_auto_cull", "Auto-cull Blurry"),
                (METHOD_LOW_QUALITY, "batch_quality_cull", "Auto-cull Low Quality")):
            self._method.addItem(lang.get(key, fallback), method)
        layout.addWidget(self._method)
        self._auto_btn = QPushButton(lang.get("culling_auto_run", "Run Auto-cull"))
        self._auto_btn.clicked.connect(self._auto_cull)
        layout.addWidget(self._auto_btn)
        if self._scope is not None:
            layout.addWidget(QLabel(lang.get(
                "culling_auto_scope", "On the {n} selected photo(s)").format(n=len(self._scope))))

        layout.addSpacing(12)
        layout.addWidget(QLabel(
            lang.get("culling_delete_label", "Danger zone:")
        ))
        self._delete_btn = QPushButton(lang.get("culling_delete_rejects", "Delete all rejects"))
        self._delete_btn.clicked.connect(self._delete_rejects)
        layout.addWidget(self._delete_btn)

        close_btn = QPushButton(lang.get("common_close", "Close"))
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def _selected_state(self) -> str:
        for value, radio in self._radios.items():
            if radio.isChecked():
                return value
        return "all"

    def _folder_paths(self) -> list[str]:
        viewer = self._ui.viewer
        full = getattr(viewer, "_unfiltered_images", None)
        return viewer.model.images if full is None else full

    def _eligible_paths(self, paths: list[str]) -> list[str]:
        """A soft delete stays in the full folder for Undo but is outside every cull action."""
        pending = pending_deleted_paths(getattr(self._ui.viewer, "undo_stack", []))
        return [path for path in paths if path not in pending]

    def _apply_filter(self) -> None:
        if isinstance(self._worker, FilePurgeWorker) or getattr(self, "_worker_retiring", False):
            return
        state = self._selected_state()
        viewer = self._ui.viewer
        base = self._folder_paths()
        eligible = self._eligible_paths(base)
        filtered = eligible if state == "all" else image_index.filter_by_cull(eligible, state)
        if not filtered:
            if hasattr(self._ui, "toast"):
                self._ui.toast.info(
                    language_wrapper.language_word_dict.get(
                        "culling_no_match", "No images in that cull state"
                    )
                )
            return
        viewer._unfiltered_images = list(base)
        viewer.clear_tile_grid()
        viewer.load_tile_grid_async(filtered)
        self.accept()

    def _toast(self, key: str, fallback: str, **fmt) -> None:  # pragma: no cover
        toast = getattr(self._ui, "toast", None)
        if toast is None:
            return
        text = language_wrapper.language_word_dict.get(key, fallback)
        toast.info(text.format(**fmt) if fmt else text)

    def select_method(self, method: str) -> None:
        """Preselect an auto-cull method (the right-click entries open the dialog this way)."""
        index = self._method.findData(method)
        if index >= 0:
            self._method.setCurrentIndex(index)

    def _busy(self) -> bool:
        return self._worker is not None or getattr(self, "_worker_retiring", False)

    def _auto_cull(self) -> None:
        if self._busy():
            return
        scope = self._scope if self._scope is not None else self._folder_paths()
        base = self._eligible_paths(scope)
        if not base:
            self._toast("culling_no_images", "No images to cull")
            return
        self._auto_btn.setEnabled(False)
        self._method.setEnabled(False)
        self._worker = _AutoCullWorker(base, str(self._method.currentData()))
        self._worker.done.connect(self._auto_cull_finished)
        self._worker.start()

    @Slot(list, list)
    def _auto_cull_finished(self, picks: list[str], rejects: list[str]) -> None:
        # A completed worker's signal can still be queued when the dialog is cancelled.
        if self._worker is not None and self.sender() is self._worker:
            self._on_auto_cull_done(picks, rejects)

    def _on_auto_cull_done(self, picks: list, rejects: list) -> None:
        finalize_worker(self)
        self._auto_btn.setEnabled(True)
        self._method.setEnabled(True)
        # Only unflagged photos: a pick or reject made by hand stays as it is.
        picks = image_index.flag_unflagged(self._eligible_paths(picks), image_index.CULL_PICK)
        rejects = image_index.flag_unflagged(self._eligible_paths(rejects), image_index.CULL_REJECT)
        self._ui.viewer.update()
        method = self._method.currentData()
        if method == METHOD_SIMILAR and (picks or rejects):
            self._toast("culling_auto_done", "Picked {p}, rejected {r}",
                        p=len(picks), r=len(rejects))
        elif method == METHOD_SIMILAR:
            self._toast("culling_auto_none", "No similar groups found")
        elif method == METHOD_BLURRY:
            self._toast(*(("batch_auto_cull_done", "Flagged {n} blurry photo(s) as reject")
                          if rejects else ("batch_auto_cull_none", "No blurry photos found")),
                        n=len(rejects))
        else:
            self._toast(*(("batch_quality_cull_done",
                           "Flagged {n} low-quality photo(s) as reject")
                          if rejects else ("batch_quality_cull_none", "No images to cull")),
                        n=len(rejects))

    def _delete_rejects(self) -> None:
        if self._busy():
            return
        base = self._eligible_paths(self._folder_paths())
        rejects = image_index.filter_by_cull(base, "reject")
        if not rejects:
            QMessageBox.information(
                self, "",
                language_wrapper.language_word_dict.get(
                    "culling_no_rejects", "No rejected images to delete"
                )
            )
            return
        lang = language_wrapper.language_word_dict
        if not confirm_paths(
                self, lang.get("culling_delete_rejects", "Delete all rejects"),
                lang.get("culling_confirm_delete",
                         "Permanently delete {n} rejected image(s) from disk?").format(
                             n=len(rejects)) + "\n" + lang.get(
                    "culling_confirm_delete_hint",
                    "They skip the Recycle Bin and can't be restored."),
                rejects, lang.get("culling_delete_confirm_button", "Delete permanently")):
            return
        # The confirmation runs a nested event loop. A photo may now be awaiting Undo.
        rejects = self._eligible_paths(rejects)
        if rejects:
            self._start_reject_delete(rejects)

    def _start_reject_delete(self, rejects: list[str]) -> None:
        """Delete the rejects on a worker; the dialog closes when it lands.

        Removing a few hundred files plus one index write each is seconds of
        blocking I/O, so it runs off the GUI thread and the index rows are
        cleared in a single transaction when it finishes.
        """
        if self._busy():
            return
        worker = FilePurgeWorker(rejects, parent=self)
        worker.progress.connect(self._on_delete_progress)
        worker.finished_with.connect(self._purge_finished)
        self._worker = worker
        self._purge_targets = list(rejects)
        self._set_cull_controls_enabled(False)
        worker.start()

    def _set_cull_controls_enabled(self, enabled: bool) -> None:
        for control in (self._apply_btn, self._delete_btn, self._auto_btn, self._method,
                        *self._radios.values()):
            control.setEnabled(enabled)

    def _stop_worker(self) -> bool:
        """A confirmed purge cannot be cancelled. Keep its queued result on close."""
        if not isinstance(self._worker, FilePurgeWorker):
            return super()._stop_worker()
        if not getattr(self, "_worker_retiring", False):
            self._retire_workers([self._worker], cancel=False)
        return True

    def _worker_retired(self) -> None:
        # A nested event loop can deliver the join while a toast or view update is running.
        if isinstance(self._worker, FilePurgeWorker):
            self._purge_joined = True
            return
        super()._worker_retired()

    @Slot(list, list)
    def _purge_finished(self, _removed: list[str], failed: list[str]) -> None:
        if self._purge_targets is None or self.sender() is not self._worker:
            return
        targets, self._purge_targets = self._purge_targets, None
        try:
            self._on_rejects_deleted(targets, failed)
        finally:
            self._finish_purge()

    def _finish_purge(self) -> None:
        self._set_cull_controls_enabled(True)
        if not getattr(self, "_worker_retiring", False):
            finalize_worker(self)
            self.accept()
            return
        # An earlier close already arranged the background join and recorded the result.
        self._worker = None
        if self._purge_joined:
            self._purge_joined = False
            super()._worker_retired()

    def _on_delete_progress(self, done: int, total: int) -> None:
        if hasattr(self._ui, "show_progress"):
            self._ui.show_progress(done, total)

    def _on_rejects_deleted(self, rejects: list[str], failed: list[str]) -> None:
        """Drop everything that is no longer on disk from the grid and index.

        A path the worker couldn't remove is still there, so it keeps both
        its tile and its reject flag; anything else counts as gone, whether
        this run unlinked it or it had already vanished.
        """
        still_there = set(failed)
        gone = [path for path in rejects if path not in still_there]
        with image_index.write_batch():
            for path in gone:
                image_index.set_cull_state(path, "unflagged")
        toast = getattr(self._ui, "toast", None)
        if toast is not None:
            lang = language_wrapper.language_word_dict
            toast.success(lang.get("culling_deleted_toast", "Deleted {n} reject(s)").format(
                n=len(gone)))
            if failed:
                # Say which ones: they keep their reject flag and their tile.
                names = ", ".join(Path(path).name for path in failed[:_LISTED_FAILURES])
                if len(failed) > _LISTED_FAILURES:
                    names += ", …"
                toast.warning(lang.get(
                    "culling_delete_failed",
                    "Couldn't delete {n} file(s); they stay rejected: {names}").format(
                        n=len(failed), names=names))
        if gone:
            self._remove_from_current_view(set(gone))

    def _remove_from_current_view(self, gone: set[str]) -> None:
        """Prune the live lists independently. The folder or filter may have changed."""
        viewer = self._ui.viewer
        full = getattr(viewer, "_unfiltered_images", None)
        if full is not None and not gone.isdisjoint(full):
            viewer._unfiltered_images = [path for path in full if path not in gone]

        visible = viewer.model.images
        if gone.isdisjoint(visible):
            return
        remaining = [path for path in visible if path not in gone]
        current = viewer._current_path()
        old_index = viewer.current_index
        if viewer.tile_grid_mode:
            from Imervue.gpu_image_view.tile_loader import sync_tile_grid_incremental
            sync_tile_grid_incremental(viewer, remaining)
            viewer.current_index = (remaining.index(current) if current in remaining
                                    else max(0, min(old_index, len(remaining) - 1)))
            return

        target = viewer._deep_zoom_loading or viewer._deep_zoom_path or current
        self._ui._reconcile_deep_zoom_onto_list(remaining, target, old_index)


def open_culling(ui: ImervueMainWindow, *, paths: list[str] | None = None,
                 method: str | None = None) -> None:
    """Open Culling; with *method*, auto-cull *paths* (or the folder) right away."""
    dialog = CullingDialog(ui, paths=paths)
    if method is not None:
        dialog.select_method(method)
        dialog._auto_cull()   # noqa: SLF001 - the menu entry asked for this run
    dialog.exec()
