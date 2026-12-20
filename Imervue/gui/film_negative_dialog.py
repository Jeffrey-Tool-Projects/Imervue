"""Film-negative dialog — invert a scanned negative, apply and save a copy.

Pure math in :mod:`Imervue.image.film_negative` (the film base is auto-estimated
from the scan); this is the Qt shell (a single output-gamma slider).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QFormLayout, QVBoxLayout, QWidget

from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.gui.effect_sources import EffectBatchWorker, SourceChoice, finish_batch
from Imervue.gui.live_preview import LivePreview
from Imervue.gui._apply_save import (
    chosen_output,
    output_row,
    finalize_worker,
    EffectWorker,
    apply_save_buttons,
    current_image_path,
    labeled_slider,
    notify_saved,
)
from Imervue.image.film_negative import apply_film_negative
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_GAMMA_SCALE = 100.0
_GAMMA_MIN = 10
_GAMMA_MAX = 600
_GAMMA_DEFAULT = 100


def _two_dp(value: int) -> str:
    return f"{value / _GAMMA_SCALE:.2f}"


class FilmNegativeDialog(WorkerHostMixin, QDialog):
    """A gamma slider that inverts the negative scan and saves the positive."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("film_negative_title", "Film Negative"))
        self.setMinimumWidth(360)

        self._gamma, _, gamma_row = labeled_slider(
            _GAMMA_MIN, _GAMMA_MAX, _GAMMA_DEFAULT, _two_dp)
        form = QFormLayout()
        form.addRow(lang.get("film_negative_gamma", "Gamma:"), gamma_row)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "positive")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        gamma = self._gamma.value() / _GAMMA_SCALE
        return lambda arr: apply_film_negative(arr, None, gamma)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "positive")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "positive"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(
            self._viewer, ok, message, "film_negative_failed", "Film negative failed")
        if ok:
            self.accept()


def open_film_negative(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, FilmNegativeDialog)
