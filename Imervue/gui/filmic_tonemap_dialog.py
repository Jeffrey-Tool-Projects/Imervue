"""Filmic tone-map dialog — highlight rolloff, apply and save a copy.

Pure math in :mod:`Imervue.image.filmic_tonemap`; this is the Qt shell (exposure
/ white-point / contrast / saturation sliders + a curve selector).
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
from Imervue.image.filmic_tonemap import HABLE, REINHARD, apply_filmic_tonemap
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_SCALE = 100.0
_EXPOSURE_RANGE = 600
_WHITE_DEFAULT = 400
_CONTRAST_MIN = 10
_CONTRAST_DEFAULT = 100
_SATURATION_DEFAULT = 100
_MODES = (REINHARD, HABLE)


def _two_dp(value: int) -> str:
    return f"{value / _SCALE:.2f}"


class FilmicTonemapDialog(WorkerHostMixin, QDialog):
    """Exposure / white / contrast / saturation sliders that tone-map and save."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("filmic_title", "Filmic Tone Map"))
        self.setMinimumWidth(360)

        self._exposure, _, exposure_row = labeled_slider(
            -_EXPOSURE_RANGE, _EXPOSURE_RANGE, 0, _two_dp)
        self._white, _, white_row = labeled_slider(10, 6400, _WHITE_DEFAULT, _two_dp)
        self._contrast, _, contrast_row = labeled_slider(
            _CONTRAST_MIN, 400, _CONTRAST_DEFAULT, _two_dp)
        self._saturation, _, saturation_row = labeled_slider(
            0, 400, _SATURATION_DEFAULT, _two_dp)
        self._mode = QComboBox()
        self._mode.addItems(_MODES)

        form = QFormLayout()
        form.addRow(lang.get("filmic_exposure", "Exposure (stops):"), exposure_row)
        form.addRow(lang.get("filmic_white", "White point:"), white_row)
        form.addRow(lang.get("filmic_contrast", "Contrast:"), contrast_row)
        form.addRow(lang.get("filmic_saturation", "Saturation:"), saturation_row)
        form.addRow(lang.get("filmic_mode", "Curve:"), self._mode)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "filmic")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        exposure = self._exposure.value() / _SCALE
        white = self._white.value() / _SCALE
        contrast = self._contrast.value() / _SCALE
        saturation = self._saturation.value() / _SCALE
        mode = self._mode.currentText()
        return lambda arr: apply_filmic_tonemap(
            arr, exposure, white, contrast, saturation, mode)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "filmic")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "filmic"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(self._viewer, ok, message, "filmic_failed", "Tone map failed")
        if ok:
            self.accept()


def open_filmic_tonemap(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, FilmicTonemapDialog)
