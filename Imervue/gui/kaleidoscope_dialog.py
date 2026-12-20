"""Kaleidoscope dialog — mirror wedges, apply and save a copy.

Pure math in :mod:`Imervue.image.kaleidoscope`; this is the Qt shell (segment
count and a rotation slider, shared background worker).
"""
from __future__ import annotations

import math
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
from Imervue.image.kaleidoscope import kaleidoscope
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_SEGMENTS_MIN = 2
_SEGMENTS_MAX = 24
_SEGMENTS_DEFAULT = 6


class KaleidoscopeDialog(WorkerHostMixin, QDialog):
    """Segment-count and rotation sliders that kaleidoscope the image and save."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("kaleidoscope_title", "Kaleidoscope"))
        self.setMinimumWidth(360)

        self._segments, _, segments_row = labeled_slider(
            _SEGMENTS_MIN, _SEGMENTS_MAX, _SEGMENTS_DEFAULT)
        self._angle, _, angle_row = labeled_slider(0, 360, 0)

        form = QFormLayout()
        form.addRow(lang.get("kaleidoscope_segments", "Segments:"), segments_row)
        form.addRow(lang.get("kaleidoscope_angle", "Rotation (°):"), angle_row)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "kaleidoscope")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        segments = int(self._segments.value())
        angle_offset = math.radians(self._angle.value())
        return lambda arr: kaleidoscope(arr, segments, None, angle_offset)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "kaleidoscope")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "kaleidoscope"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(
            self._viewer, ok, message, "kaleidoscope_failed", "Kaleidoscope failed")
        if ok:
            self.accept()


def open_kaleidoscope(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, KaleidoscopeDialog)
