"""Clone stamp dialog — shift-click source, click destination on a preview."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image
from PySide6.QtCore import QRectF, Qt, QThread, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QProgressBar,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from Imervue.gui._apply_save import copy_suffix, finish_save, load_rgba, output_path, save_rgba
from Imervue.gui.dialog_rows import image_save_filter, folder_picker_row, save_path_into
from Imervue.gui.zoom_canvas import ZoomCanvas
from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.image.clone_stamp import CloneStamp, apply_clone_stamp
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

logger = logging.getLogger("Imervue.clone_stamp_dialog")

_PREVIEW_MAX = 2048  # longest side of the preview the canvas zooms into
_SLIDER_STEPS = 100


class _StampCanvas(ZoomCanvas):
    """Shift+click sets the source, a click adds a stamp; zoom and pan like :class:`ZoomCanvas`."""

    stamp_added = Signal(object)

    def __init__(self, pixmap: QPixmap, image_size: tuple[int, int], parent: QWidget):
        super().__init__(pixmap, image_size, parent)
        self._source: tuple[int, int] | None = None
        self._stamps: list[CloneStamp] = []
        self._radius = 20

    def set_radius(self, value: int) -> None:
        self._radius = max(1, int(value))
        self.update()

    def stamps(self) -> list[CloneStamp]:
        return list(self._stamps)

    def image_press(self, x: int, y: int, event: QMouseEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._source = (x, y)
        elif event.button() == Qt.MouseButton.RightButton and self._stamps:
            self._stamps.pop()
        elif self._source is not None:
            sx, sy = self._source
            stamp = CloneStamp(sx=sx, sy=sy, dx=x, dy=y, radius=self._radius, feather=0.5)
            self._stamps.append(stamp)
            self.stamp_added.emit(stamp)
        self.update()

    def paint_overlay(self, painter: QPainter) -> None:
        if self._source is not None:
            painter.setPen(QPen(Qt.GlobalColor.cyan, 2))
            self._ring(painter, *self._source, self._radius)
        painter.setPen(QPen(Qt.GlobalColor.red, 2))
        for stamp in self._stamps:
            self._ring(painter, stamp.dx, stamp.dy, stamp.radius)

    def _ring(self, painter: QPainter, x: float, y: float, radius: float) -> None:
        centre = self.view_point(x, y)
        r = self.view_length(radius)
        painter.drawEllipse(QRectF(centre.x() - r, centre.y() - r, 2 * r, 2 * r))


class _StampWorker(QThread):
    done = Signal(bool, str)

    def __init__(self, src: str, out: str, stamps: list[CloneStamp]):
        super().__init__()
        self._src = src
        self._out = out
        self._stamps = stamps

    def run(self):
        try:
            arr = load_rgba(self._src)
            result = apply_clone_stamp(arr, self._stamps)
            save_rgba(result, self._out, metadata_from=self._src)
            self.done.emit(True, self._out)
        except Exception as exc:  # a worker must always report
            logger.exception("Clone stamp failed: %s", exc)
            self.done.emit(False, str(exc))


class CloneStampDialog(WorkerHostMixin, QDialog):
    def __init__(self, viewer: GPUImageView, path: str):
        super().__init__(viewer)
        self._viewer = viewer
        self._path = path
        self._worker: _StampWorker | None = None
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("stamp_title", "Clone Stamp"))

        img = Image.fromarray(load_rgba(path))
        iw, ih = img.size
        scale = min(1.0, _PREVIEW_MAX / max(iw, ih))
        preview = img.resize((int(iw * scale), int(ih * scale)))
        arr = np.asarray(preview).copy()
        qimg = QImage(arr.data, arr.shape[1], arr.shape[0],
                      arr.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()
        self._canvas = _StampCanvas(QPixmap.fromImage(qimg), (iw, ih), self)

        self._radius = QSlider(Qt.Orientation.Horizontal)
        self._radius.setRange(2, 100)
        self._radius.setValue(20)
        self._radius.valueChanged.connect(self._canvas.set_radius)

        form = QFormLayout()
        form.addRow(lang.get("stamp_radius", "Radius (px):"), self._radius)

        hint = QLabel(lang.get(
            "stamp_hint",
            "Shift+click to set source • click to stamp • right-click to undo",
        ))
        hint.setWordWrap(True)

        out_row, self._out_edit = folder_picker_row(
            lang.get("stamp_output", "Output:"), self._pick_out,
            browse_text=lang.get("export_browse", "Browse..."))
        self._out_edit.setText(self._default_output_path())

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setVisible(False)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        )
        self._run_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._run_btn.setText(lang.get("stamp_run", "Apply"))
        buttons.accepted.connect(self._run)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self._canvas, 1)
        layout.addWidget(hint)
        layout.addLayout(form)
        layout.addLayout(out_row)
        layout.addWidget(self._progress)
        layout.addWidget(buttons)

    def _default_output_path(self) -> str:
        p = Path(self._path)
        return output_path(str(p), "clone", copy_suffix(str(p)))

    def _pick_out(self) -> None:
        lang = language_wrapper.language_word_dict
        save_path_into(
            self, self._out_edit, lang.get("stamp_output", "Output"), image_save_filter())

    def _run(self) -> None:
        out = self._out_edit.text().strip()
        if not out:
            return
        stamps = self._canvas.stamps()
        if not stamps:
            return
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        self._run_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._worker = _StampWorker(self._path, out, stamps)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok: bool, info: str) -> None:
        finish_save(self, ok, info, "stamp_failed", "Clone stamp failed")


def open_clone_stamp(viewer: GPUImageView) -> None:
    path = getattr(viewer, "current_image_path", None) if viewer else None
    if not path:
        return
    CloneStampDialog(viewer, str(path)).exec()
