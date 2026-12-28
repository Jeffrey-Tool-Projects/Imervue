"""Play a short sample of a Paint time-lapse before choosing an export path."""
from __future__ import annotations

import logging
import math
from bisect import bisect_left, bisect_right
from concurrent.futures import CancelledError

from PySide6.QtCore import QElapsedTimer, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QAbstractSlider,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from Imervue.gui.tool_icons import tool_icon
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import PreviewClip, TimelapseSettings, make_preview
from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.system.ui_scale import scaled_px
from Imervue.video_edit.project import format_time_ms

logger = logging.getLogger("Imervue.paint.timelapse")
_PLAY_SECONDS = 8


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


class _PreviewWorker(QThread):
    progress = Signal(int, int)

    def __init__(self, store: TimelapseStore, settings: TimelapseSettings, parent: QWidget) -> None:
        super().__init__(parent)
        self._store, self._settings = store, settings
        self.clip: PreviewClip | None = None
        store.acquire()

    def run(self) -> None:
        """Read the recording once and keep only the sampled images."""
        try:
            self.clip = make_preview(self._store, self._settings, progress=self.progress.emit,
                                     cancelled=self.isInterruptionRequested)
        except CancelledError:
            return
        except Exception:  # noqa: BLE001 - report decoder errors at the QThread boundary
            logger.exception("Could not preview the time-lapse")
        finally:
            self._store.release()


class TimelapsePreviewDialog(WorkerHostMixin, QDialog):
    """A seekable sample with the timecode of the full video."""

    def __init__(self, store: TimelapseStore, settings: TimelapseSettings,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._clip: PreviewClip | None = None
        self._shown: bytes | None = None
        self._speed = max(1, math.ceil(settings.frames / settings.fps / _PLAY_SECONDS))
        self._elapsed = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self.setWindowTitle(_tr("paint_timelapse_preview_title", "Time-lapse Preview"))
        self._build()
        self._worker = _PreviewWorker(store, settings, self)
        self._worker.progress.connect(self._progress)
        self._worker.finished.connect(self._loaded)
        self._worker.start()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        self._loading = _tr("live_preview_loading", "Preview…")
        self._image = QLabel(self._loading)
        self._image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image.setMinimumSize(scaled_px(420), scaled_px(260))
        self._image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout.addWidget(self._image, 1)
        self._seek = QSlider(Qt.Orientation.Horizontal)
        self._seek.setAccessibleName(_tr("video_seek", "Seek"))
        self._seek.setRange(0, self._settings.frames)
        self._seek.setEnabled(False)
        self._seek.sliderPressed.connect(self._pause)
        self._seek.actionTriggered.connect(self._seek_action)
        self._seek.valueChanged.connect(self._show_frame)
        layout.addWidget(self._seek)
        controls = QHBoxLayout()
        self._play = QPushButton()
        self._play.setEnabled(False)
        self._play.clicked.connect(self._toggle)
        self._pause()
        controls.addWidget(self._play)
        self._position = QLabel()
        controls.addStretch()
        controls.addWidget(self._position)
        layout.addLayout(controls)
        footer = QHBoxLayout()
        self._hint = QLabel(_tr("paint_timelapse_preview_rate",
                                "Sampled frames · {speed}× playback").format(speed=self._speed))
        footer.addWidget(self._hint)
        footer.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        footer.addWidget(buttons)
        layout.addLayout(footer)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self._toggle)

    def _progress(self, done: int, total: int) -> None:
        if self._worker is not None and self._clip is None:
            self._image.setText(f"{self._loading} {done} / {total}")

    def _loaded(self) -> None:
        if self._worker is None:
            return
        self._clip = self._worker.clip
        if self._clip is None:
            self._image.setText(_tr("live_preview_unavailable", "No preview"))
            self._hint.hide()
            return
        self._seek.setEnabled(True)
        self._seek.setPageStep(max(1, self._settings.frames // 10))
        self._play.setEnabled(True)
        self._show_frame(0)
        self._toggle()

    def _toggle(self) -> None:
        if self._clip is None:
            return
        self._seek.setFocus()
        if self._timer.isActive():
            self._pause()
            return
        if self._seek.value() == self._seek.maximum():
            self._seek.setValue(0)
        self._start = self._seek.value()
        self._elapsed.start()
        self._timer.start()
        self._play.setText(_tr("video_pause", "Pause"))
        self._play.setIcon(tool_icon("pause"))

    def _pause(self) -> None:
        self._timer.stop()
        self._play.setText(_tr("video_play", "Play"))
        self._play.setIcon(tool_icon("play"))

    def _tick(self) -> None:
        index = self._start + self._elapsed.elapsed() * self._settings.fps * self._speed // 1000
        self._seek.setValue(min(index, self._settings.frames))
        if index >= self._settings.frames:
            self._pause()

    def _seek_action(self, action: int) -> None:
        self._pause()
        positions = self._clip.positions
        current = self._seek.value()
        if action == QAbstractSlider.SliderAction.SliderSingleStepAdd.value:
            i = bisect_right(positions, current)
            target = positions[i] if i < len(positions) else self._seek.maximum()
            self._seek.setSliderPosition(target)
        elif action == QAbstractSlider.SliderAction.SliderSingleStepSub.value:
            self._seek.setSliderPosition(positions[max(0, bisect_left(positions, current) - 1)])

    def _show_frame(self, index: int) -> None:
        fps = self._settings.fps
        now = format_time_ms(round(index * 1000 / fps))
        total = format_time_ms(round(self._settings.frames * 1000 / fps))
        self._position.setText(f"{now} / {total}")
        data = self._clip.frame_at(index)
        if data is not self._shown:
            self._shown = data
            self._fit_image()

    def _fit_image(self) -> None:
        width, height = self._clip.size
        image = QImage(self._shown, width, height, width * 3, QImage.Format.Format_RGB888)
        self._image.setPixmap(QPixmap.fromImage(image.scaled(
            self._image.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        """Keep the picture centred at its original aspect ratio."""
        super().resizeEvent(event)
        if self._shown is not None:
            self._fit_image()

    def done(self, result: int) -> None:
        """Stop playback and let the worker host cancel any outstanding read."""
        self._timer.stop()
        super().done(result)
