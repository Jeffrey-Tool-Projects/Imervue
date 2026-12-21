"""Defringe dialog — desaturate edge fringes, apply and save a copy.

Pure math in :mod:`Imervue.image.defringe`; this is the Qt shell (amount /
edge-threshold sliders + a hue selector, shared background worker).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QVBoxLayout,
    QWidget,
)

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
from Imervue.image.defringe import ALL, GREEN, PURPLE, apply_defringe
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_SCALE = 100.0
_AMOUNT_DEFAULT = 100
_THRESHOLD_MIN = 1
_THRESHOLD_DEFAULT = 10
_HUES = (PURPLE, GREEN, ALL)


def _two_dp(value: int) -> str:
    return f"{value / _SCALE:.2f}"


class DefringeDialog(WorkerHostMixin, QDialog):
    """Amount / edge-threshold sliders + hue selector that defringe and save a copy."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("defringe_title", "Defringe"))
        self.setMinimumWidth(360)

        self._amount, _, amount_row = labeled_slider(0, 100, _AMOUNT_DEFAULT, _two_dp)
        self._threshold, _, threshold_row = labeled_slider(
            _THRESHOLD_MIN, 100, _THRESHOLD_DEFAULT, _two_dp)
        self._hue = QComboBox()
        self._hue.addItems(_HUES)

        form = QFormLayout()
        form.addRow(lang.get("defringe_amount", "Amount:"), amount_row)
        form.addRow(lang.get("defringe_threshold", "Edge threshold:"), threshold_row)
        form.addRow(lang.get("defringe_hue", "Fringe hue:"), self._hue)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "defringe")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        amount = self._amount.value() / _SCALE
        threshold = self._threshold.value() / _SCALE
        hue = self._hue.currentText()
        return lambda arr: apply_defringe(arr, amount, threshold, hue)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "defringe")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "defringe"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(self._viewer, ok, message, "defringe_failed", "Defringe failed")
        if ok:
            self.accept()


def open_defringe(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, DefringeDialog)
