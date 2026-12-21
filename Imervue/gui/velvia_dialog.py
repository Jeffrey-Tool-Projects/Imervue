"""Velvia dialog — luminance-weighted saturation boost, apply and save a copy.

Pure math in :mod:`Imervue.image.velvia`; this is the Qt shell (strength /
shadow-protection sliders, shared background worker).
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
from Imervue.image.velvia import apply_velvia
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_SCALE = 100.0
_STRENGTH_MAX = 400
_STRENGTH_DEFAULT = 100
_PROTECTION_DEFAULT = 50


def _two_dp(value: int) -> str:
    return f"{value / _SCALE:.2f}"


class VelviaDialog(WorkerHostMixin, QDialog):
    """Strength / shadow-protection sliders that boost saturation and save a copy."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("velvia_title", "Velvia"))
        self.setMinimumWidth(360)

        self._strength, _, strength_row = labeled_slider(
            0, _STRENGTH_MAX, _STRENGTH_DEFAULT, _two_dp)
        self._protection, _, protection_row = labeled_slider(
            0, 100, _PROTECTION_DEFAULT, _two_dp)
        form = QFormLayout()
        form.addRow(lang.get("velvia_strength", "Strength:"), strength_row)
        form.addRow(lang.get("velvia_protection", "Shadow protection:"), protection_row)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "velvia")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        strength = self._strength.value() / _SCALE
        protection = self._protection.value() / _SCALE
        return lambda arr: apply_velvia(arr, strength, protection)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "velvia")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "velvia"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(self._viewer, ok, message, "velvia_failed", "Velvia failed")
        if ok:
            self.accept()


def open_velvia(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, VelviaDialog)
