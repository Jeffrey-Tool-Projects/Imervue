"""File > Time-lapse > Export…: how long, how large and in which format the video is.

The length and the speed say the same thing in two ways, so changing one
changes the other: painting for 20 minutes shown in 30 seconds is 40 times
as fast. The pace says how that time is spent: evenly on every line, or on
each part as long as it took to paint.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint.timelapse_preview import TimelapsePreviewDialog
from Imervue.paint.timelapse_recorder import LONGEST_PAUSE_S
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import (
    FORMAT_GIF,
    FORMAT_MP4,
    FORMAT_WEBM,
    MAX_HOLD_S,
    MAX_LENGTH_S,
    MIN_LENGTH_S,
    PACE_EVEN,
    PACE_PAINTED,
    QUALITIES,
    SIDES,
    TimelapseSettings,
    default_length,
    estimated_bytes,
    output_size,
    rates_for,
)
from Imervue.system.disk_space import size_text
from Imervue.video_edit.settings_panel import data_combo, select_data

_MIN_PAINTING_S = 0.1


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def clock_text(seconds: float) -> str:
    """``m:ss``, or ``h:mm:ss`` from an hour on."""
    minutes, secs = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


class _SpeedBox(QDoubleSpinBox):
    """Keep short recordings editable even when stretched over many hours."""

    def __init__(self, painting_s: float) -> None:
        super().__init__()
        self.setDecimals(14)
        self.setRange(painting_s / MAX_LENGTH_S, painting_s / MIN_LENGTH_S)
        self.setStepType(self.StepType.AdaptiveDecimalStepType)
        self.setSuffix("×")

    def textFromValue(self, value: float) -> str:
        """Show small fractions without scientific notation or trailing zeroes."""
        decimals = max(1, 3 - math.floor(math.log10(value))) if value > 0 else 1
        locale = self.locale()
        text = locale.toString(value, "f", decimals).rstrip(locale.zeroDigit())
        return text + locale.zeroDigit() if text.endswith(locale.decimalPoint()) else text


class TimelapseDialog(QDialog):
    """Asks for the :class:`TimelapseSettings` of one export."""

    def __init__(self, store: TimelapseStore, settings: TimelapseSettings, parent=None) -> None:
        super().__init__(parent)
        self._store = store
        canvas, painting_s = store.canvas_size, store.seconds
        self._canvas = canvas
        self._chosen_rates = {rates_for(settings.fmt): settings.fps}
        self._painting_s = max(painting_s, _MIN_PAINTING_S)
        self.setWindowTitle(_tr("paint_timelapse_title", "Export Time-lapse"))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(_tr(
            "paint_timelapse_recorded",
            "Recorded: {time} of painting on a {width} × {height} px canvas").format(
                time=clock_text(painting_s), width=canvas[0], height=canvas[1])))
        self._build_fields()
        layout.addLayout(self._build_form())
        self._summary = QLabel()
        layout.addWidget(self._summary)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._preview = buttons.addButton(_tr("paint_timelapse_preview", "Preview…"),
                                          QDialogButtonBox.ButtonRole.ActionRole)
        self._preview.clicked.connect(self._show_preview)
        export = buttons.addButton(_tr("video_edit_export", "Export…"),
                                   QDialogButtonBox.ButtonRole.AcceptRole)
        export.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._show(settings)
        self._connect_fields()
        self._refresh_summary()

    # ---- building ------------------------------------------------------

    def _build_fields(self) -> None:
        self._format = data_combo([
            (_tr("video_edit_format_mp4", "MP4 (H.264)"), FORMAT_MP4),
            (_tr("video_edit_format_webm", "WebM (VP9)"), FORMAT_WEBM),
            (_tr("video_edit_format_gif", "GIF"), FORMAT_GIF),
        ])
        self._length = self._number(MIN_LENGTH_S, MAX_LENGTH_S, " s")
        self._speed = _SpeedBox(self._painting_s)
        self._pace = data_combo([
            (_tr("paint_timelapse_pace_even", "Even"), PACE_EVEN),
            (_tr("paint_timelapse_pace_painted", "As it was painted"), PACE_PAINTED),
        ])
        self._pace.setToolTip(_tr(
            "paint_timelapse_pace_tip",
            "Even: every line advances at the same pace.\n"
            "As it was painted: quick strokes stay quick and slow ones slow. At a speed of 1× "
            "the video runs as fast as you painted; longer pauses are cut to {seconds} seconds."
        ).format(seconds=f"{LONGEST_PAUSE_S:g}"))
        self._hold = self._number(0.0, MAX_HOLD_S, " s")
        self._hold.setToolTip(_tr("paint_timelapse_hold_tip",
                                  "How long the finished picture stays at the end."))
        original = _tr("paint_timelapse_canvas_size", "Canvas size")
        # Sides the canvas does not reach would all give the canvas size.
        sides = [side for side in SIDES if side < max(self._canvas)]
        self._side = data_combo([(f"{side} px" if side else original, side) for side in sides])
        self._side.setToolTip(_tr("paint_timelapse_side_tip",
                                  "The longer side of the video. It is never enlarged."))
        self._rate = data_combo([])
        self._quality = data_combo([
            (_tr(f"video_edit_quality_{name}", name.capitalize()), name) for name in QUALITIES])
        self._brush = QCheckBox(_tr("paint_timelapse_show_brush", "Show the brush"))
        self._brush.setToolTip(_tr("paint_timelapse_show_brush_tip",
                                   "Draw a ring where the brush is working."))

    @staticmethod
    def _number(low: float, high: float, suffix: str) -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(low, high)
        box.setDecimals(1)
        box.setSuffix(suffix)
        return box

    def _build_form(self) -> QFormLayout:
        form = QFormLayout()
        for key, fallback, widget in (
            ("video_edit_format", "Format:", self._format),
            ("paint_timelapse_pace", "Pace:", self._pace),
            ("paint_timelapse_length", "Drawing takes:", self._length),
            ("paint_timelapse_speed", "Speed:", self._speed),
            ("paint_timelapse_hold", "Finished picture:", self._hold),
            ("paint_timelapse_side", "Longer side:", self._side),
            ("video_edit_frame_rate", "Frame rate:", self._rate),
            ("video_edit_quality", "Quality:", self._quality),
        ):
            form.addRow(_tr(key, fallback), widget)
        form.addRow("", self._brush)
        return form

    def _connect_fields(self) -> None:
        self._format.currentIndexChanged.connect(self._on_format)
        self._length.valueChanged.connect(self._on_length)
        self._speed.valueChanged.connect(self._on_speed)
        self._hold.valueChanged.connect(self._refresh_summary)
        self._side.currentIndexChanged.connect(self._refresh_summary)
        self._rate.currentIndexChanged.connect(self._on_rate)
        self._quality.currentIndexChanged.connect(self._refresh_summary)

    # ---- values ----------------------------------------------------------

    def _show(self, settings: TimelapseSettings) -> None:
        select_data(self._format, settings.fmt)
        self._fill_rates()
        select_data(self._pace, settings.pace)
        length = default_length(self._painting_s)
        self._length.setValue(length)
        self._speed.setValue(self._painting_s / length)
        self._hold.setValue(settings.hold_s)
        select_data(self._side, settings.side)        # not offered: the canvas size, first
        select_data(self._quality, settings.quality)
        self._quality.setEnabled(settings.fmt != FORMAT_GIF)
        self._brush.setChecked(settings.show_brush)

    def _fill_rates(self) -> None:
        rates = rates_for(self._format.currentData())
        wanted = self._chosen_rates.get(rates)
        self._rate.clear()
        for rate in rates:
            self._rate.addItem(f"{rate} fps", rate)
        select_data(self._rate, wanted if wanted in rates else rates[1])

    def settings(self) -> TimelapseSettings:
        """What the fields say."""
        return TimelapseSettings(
            fmt=self._format.currentData(), length_s=self._length.value(),
            hold_s=self._hold.value(), fps=self._rate.currentData(),
            side=self._side.currentData(), quality=self._quality.currentData(),
            show_brush=self._brush.isChecked(), pace=self._pace.currentData(),
        )

    # ---- reactions -------------------------------------------------------

    def _show_preview(self) -> None:
        dialog = TimelapsePreviewDialog(self._store, self.settings(), self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _on_format(self, _index: int) -> None:
        with QSignalBlocker(self._rate):
            self._fill_rates()
        self._quality.setEnabled(self._format.currentData() != FORMAT_GIF)
        self._refresh_summary()

    def _on_rate(self, _index: int) -> None:
        self._chosen_rates[rates_for(self._format.currentData())] = self._rate.currentData()
        self._refresh_summary()

    def _on_length(self, seconds: float) -> None:
        self._set_quietly(self._speed, self._painting_s / seconds)
        self._refresh_summary()

    def _on_speed(self, speed: float) -> None:
        self._set_quietly(self._length, self._painting_s / speed)
        self._refresh_summary()

    @staticmethod
    def _set_quietly(box: QDoubleSpinBox, value: float) -> None:
        with QSignalBlocker(box):
            box.setValue(value)

    def _refresh_summary(self, *_args) -> None:
        settings = self.settings()
        width, height = output_size(self._canvas, settings.side)
        summary = _tr(
            "paint_timelapse_summary", "The video: {time}, {width} × {height} px").format(
                time=clock_text(settings.frames / settings.fps), width=width, height=height)
        summary += "\n" + _tr(
            "paint_timelapse_estimate", "{frames} frames · Estimated size {size}").format(
                frames=settings.frames, size=size_text(estimated_bytes(self._store, settings)))
        self._summary.setText(summary)
