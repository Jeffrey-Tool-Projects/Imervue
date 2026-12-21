"""Frosted-glass dialog — random local scatter, apply and save a copy.

Pure math in :mod:`Imervue.image.frosted_glass`; this is the Qt shell (a radius
slider and a seed spin box, shared background worker).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QSpinBox,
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
from Imervue.image.frosted_glass import frosted_glass
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

_RADIUS_MAX = 64
_RADIUS_DEFAULT = 4
_SEED_MAX = 9999


class FrostedGlassDialog(WorkerHostMixin, QDialog):
    """A radius slider + seed spin box that scatter pixels and save a copy."""

    def __init__(self, viewer: GPUImageView, path: str, parent: QWidget | None = None):
        super().__init__(viewer if isinstance(viewer, QWidget) else parent)
        self._viewer = viewer
        self._path = path
        self._worker: EffectWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("frosted_title", "Frosted Glass"))
        self.setMinimumWidth(360)

        self._radius, _, radius_row = labeled_slider(0, _RADIUS_MAX, _RADIUS_DEFAULT)
        self._seed = QSpinBox()
        self._seed.setRange(0, _SEED_MAX)

        form = QFormLayout()
        form.addRow(lang.get("frosted_radius", "Radius (px):"), radius_row)
        form.addRow(lang.get("frosted_seed", "Seed:"), self._seed)
        layout = QVBoxLayout(self)
        self._live = LivePreview(self._path, self._transform, self)
        layout.addWidget(self._live)
        layout.addLayout(form)
        self._sources = SourceChoice(self._viewer, self._path)
        if self._sources.row is not None:
            layout.addLayout(self._sources.row)
        out_row, self._out_edit = output_row(self, self._path, "frosted")
        layout.addLayout(out_row)
        layout.addLayout(apply_save_buttons(self.reject, self._commit, remember=self))
        self._live.watch(self)

    def _transform(self):
        """The effect with the dialog's current settings, as an RGBA -> RGBA function."""
        radius = int(self._radius.value())
        seed = int(self._seed.value())
        return lambda arr: frosted_glass(arr, radius, seed)

    def _commit(self) -> None:  # pragma: no cover - Qt UI
        if self._worker is not None:
            return
        if self._sources.is_batch():
            self._worker = EffectBatchWorker(
                self._sources.paths(), self._transform(), "frosted")
            self._worker.done.connect(lambda ok, text: finish_batch(self, ok, text))
            self._worker.start()
            return
        self._worker = EffectWorker(
            self._path,
            self._transform(),
            chosen_output(self._out_edit, self._path, "frosted"),
        )
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, message: str) -> None:  # pragma: no cover - Qt UI
        finalize_worker(self)
        notify_saved(self._viewer, ok, message, "frosted_failed", "Frosted glass failed")
        if ok:
            self.accept()


def open_frosted_glass(viewer: GPUImageView) -> None:
    path = current_image_path(viewer)
    if path:
        from Imervue.gui.modeless import show_tool_dialog
        show_tool_dialog(viewer, path, FrostedGlassDialog)
