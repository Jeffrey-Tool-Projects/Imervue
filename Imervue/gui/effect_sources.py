"""Apply an effect to this photo or to every selected one.

The effect dialogs worked on the photo they were opened on, so trying Velvia
on a shoot meant opening the dialog once per photo. With several thumbnails
selected, :class:`SourceChoice` adds **Apply to: This photo / The N selected
photos**, and :class:`EffectBatchWorker` runs the same transform over each
selected photo, saving a copy beside each (with its own metadata). A photo
that fails is reported and the rest go on.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.job_state import JobState

logger = logging.getLogger("Imervue.effect_sources")


def selected_photos(viewer) -> list[str]:
    """The thumbnails selected in *viewer*, when there are two or more; else ``[]``."""
    chosen = getattr(viewer, "selected_tiles", None) or ()
    paths = sorted(str(p) for p in chosen)
    return paths if len(paths) > 1 else []


def batch_summary(saved: int, failed: int) -> str:
    """The toast after a batch: how many copies were saved, and how many photos failed."""
    lang = language_wrapper.language_word_dict
    text = lang.get("effect_batch_saved", "Saved {count} copies").format(count=saved)
    if failed:
        text += " · " + lang.get("effect_batch_failed", "{count} failed").format(count=failed)
    return text


class SourceChoice:
    """``Apply to: [This photo | The N selected photos]``, shown only with a selection."""

    def __init__(self, viewer, path: str):
        self._path = path
        self._selection = selected_photos(viewer)
        self.row: QHBoxLayout | None = None
        self.combo: QComboBox | None = None
        if not self._selection:
            return
        lang = language_wrapper.language_word_dict
        self.combo = QComboBox()
        self.combo.setProperty("remember", False)   # this run's photos, not a setting
        self.combo.addItem(lang.get("effect_source_this", "This photo"), "one")
        self.combo.addItem(lang.get("effect_source_selection", "The {count} selected photos")
                           .format(count=len(self._selection)), "selection")
        self.row = QHBoxLayout()
        self.row.addWidget(QLabel(lang.get("effect_source_label", "Apply to:")))
        self.row.addWidget(self.combo, 1)

    def paths(self) -> list[str]:
        """The photos the effect should run on."""
        if self.combo is not None and self.combo.currentData() == "selection":
            return list(self._selection)
        return [self._path]

    def is_batch(self) -> bool:
        return len(self.paths()) > 1


class EffectBatchWorker(QThread):
    """Run one ``RGBA -> RGBA`` transform over several photos, a copy beside each."""

    done = Signal(bool, str)          # every photo saved, summary text

    def __init__(self, paths: list[str], transform: Callable[[np.ndarray], np.ndarray],
                 suffix: str):
        super().__init__()
        self._paths = list(paths)
        self._transform = transform
        self._suffix = suffix
        self.job_state = JobState(self._paths)
        self.saved: list[str] = []
        self.failed: list[str] = []

    def run(self) -> None:
        try:
            for index, path in enumerate(self._paths):
                if self.isInterruptionRequested() or self.job_state.cancelled:
                    self.job_state.request_cancel()
                    break
                self._one(path)
                self.job_state.progress(index + 1, len(self._paths))
        finally:
            self.job_state.finish()
            self.done.emit(not self.failed, batch_summary(len(self.saved), len(self.failed)))

    def _one(self, path: str) -> None:
        from Imervue.gui._apply_save import load_rgba, output_path, save_rgba
        try:
            result = self._transform(load_rgba(path))
            out = output_path(path, self._suffix)
            save_rgba(result, out, metadata_from=path)
        except Exception as exc:  # noqa: BLE001 - one photo's failure must not stop the rest
            logger.exception("Effect failed on %s", path)
            self.failed.append(path)
            self.job_state.record(path, error=str(exc) or type(exc).__name__)
            return
        self.saved.append(out)
        self.job_state.record(path, output=out)


def finish_batch(dialog, ok: bool, message: str) -> None:
    """A batch ended: retire its worker, toast the summary, close the dialog when all saved."""
    from Imervue.gui._apply_save import finalize_worker, show_toast
    finalize_worker(dialog)
    show_toast(getattr(dialog, "_viewer", None), message, error=not ok)
    if ok:
        dialog.accept()
