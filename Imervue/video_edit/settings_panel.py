"""The Video Edit tab's output settings: format, speed, geometry, quality and sound.

The panel remembers the user's choices across formats and emits ``changed``
with the settings for preview and export on every edit.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    QWidget,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.project import (
    FORMAT_GIF,
    FORMAT_M4A,
    FORMAT_MP4,
    FORMAT_WEBM,
    FRAME_RATES,
    HEIGHTS,
    MAX_FADE_S,
    MAX_VOLUME_PERCENT,
    QUALITIES,
    ROTATIONS,
    SPEEDS,
    VideoExportSettings,
)

_FADE_STEP_S = 0.5


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def data_combo(items: list[tuple[str, object]]) -> QComboBox:
    """A combo box of ``(text, data)`` entries."""
    combo = QComboBox()
    for text, data in items:
        combo.addItem(text, data)
    return combo


def select_data(combo: QComboBox, data: object) -> None:
    """Choose the entry holding ``data``, or the first one when none does."""
    index = combo.findData(data)
    combo.setCurrentIndex(max(0, index))


def effective_settings(preferences: VideoExportSettings) -> VideoExportSettings:
    """Keep the audio track for M4A even when video exports remove sound."""
    if preferences.fmt == FORMAT_M4A and preferences.mute:
        return preferences.with_changes(mute=False)
    return preferences


class VideoSettingsPanel(QWidget):
    """Form of the export settings; ``changed`` carries the new settings."""

    changed = Signal(object)

    def __init__(self, settings: VideoExportSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        original = _tr("video_edit_original", "Original")
        self._format = data_combo([
            (_tr("video_edit_format_mp4", "MP4 (H.264)"), FORMAT_MP4),
            (_tr("video_edit_format_webm", "WebM (VP9)"), FORMAT_WEBM),
            (_tr("video_edit_format_gif", "GIF"), FORMAT_GIF),
            (_tr("video_edit_format_m4a", "Audio only (M4A)"), FORMAT_M4A),
        ])
        self._speed = data_combo([(f"{s:g}x", s) for s in SPEEDS])
        self._rotation = data_combo([(f"{r}°", r) for r in ROTATIONS])
        self._flip_h = QCheckBox(_tr("video_edit_flip_h", "Flip horizontally"))
        self._flip_v = QCheckBox(_tr("video_edit_flip_v", "Flip vertically"))
        self._height = data_combo([(original if h == 0 else f"{h}p", h) for h in HEIGHTS])
        self._fps = data_combo([(original if f == 0 else f"{f} fps", f) for f in FRAME_RATES])
        self._quality = data_combo([
            (_tr(f"video_edit_quality_{q}", q.capitalize()), q) for q in QUALITIES])
        self._mute = QCheckBox(_tr("video_edit_mute", "Remove sound"))
        self._volume = QSpinBox()
        self._volume.setRange(0, MAX_VOLUME_PERCENT)
        self._volume.setSuffix(" %")
        self._fade_in = self._fade_box()
        self._fade_out = self._fade_box()
        self._build_form()
        self.set_settings(settings)
        for combo in (self._format, self._speed, self._rotation, self._height,
                      self._fps, self._quality):
            combo.currentIndexChanged.connect(self._emit)
        for check in (self._flip_h, self._flip_v, self._mute):
            check.toggled.connect(self._emit)
        for box in (self._volume, self._fade_in, self._fade_out):
            box.valueChanged.connect(self._emit)

    @staticmethod
    def _fade_box() -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(0.0, MAX_FADE_S)
        box.setSingleStep(_FADE_STEP_S)
        box.setDecimals(1)
        box.setSuffix(" s")
        return box

    def _build_form(self) -> None:
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        rows = (
            ("video_edit_format", "Format:", self._format),
            ("video_edit_speed", "Speed:", self._speed),
            ("video_edit_rotate", "Rotate:", self._rotation),
            ("", "", self._flip_h),
            ("", "", self._flip_v),
            ("video_edit_resolution", "Resolution:", self._height),
            ("video_edit_frame_rate", "Frame rate:", self._fps),
            ("video_edit_quality", "Quality:", self._quality),
            ("", "", self._mute),
            ("video_edit_volume", "Volume:", self._volume),
            ("video_edit_fade_in", "Fade in:", self._fade_in),
            ("video_edit_fade_out", "Fade out:", self._fade_out),
        )
        for key, fallback, widget in rows:
            form.addRow(_tr(key, fallback) if key else "", widget)

    def preferences(self) -> VideoExportSettings:
        """All choices to save, including the video mute checkbox hidden for M4A."""
        return VideoExportSettings.from_dict({
            "fmt": self._format.currentData(),
            "speed": self._speed.currentData(),
            "rotation": self._rotation.currentData(),
            "flip_h": self._flip_h.isChecked(),
            "flip_v": self._flip_v.isChecked(),
            "height": self._height.currentData(),
            "fps": self._fps.currentData(),
            "quality": self._quality.currentData(),
            "mute": self._mute.isChecked(),
            "volume": self._volume.value(),
            "fade_in_s": self._fade_in.value(),
            "fade_out_s": self._fade_out.value(),
        })

    def settings(self) -> VideoExportSettings:
        """The settings for preview and export in the selected format."""
        return effective_settings(self.preferences())

    def set_settings(self, settings: VideoExportSettings) -> None:
        """Show ``settings`` without emitting ``changed``."""
        widgets = (self._format, self._speed, self._rotation, self._height, self._fps,
                   self._quality, self._flip_h, self._flip_v, self._mute, self._volume,
                   self._fade_in, self._fade_out)
        for widget in widgets:
            widget.blockSignals(True)
        try:
            select_data(self._format, settings.fmt)
            select_data(self._speed, settings.speed)
            select_data(self._rotation, settings.rotation)
            select_data(self._height, settings.height)
            select_data(self._fps, settings.fps)
            select_data(self._quality, settings.quality)
            self._flip_h.setChecked(settings.flip_h)
            self._flip_v.setChecked(settings.flip_v)
            self._mute.setChecked(settings.mute)
            self._volume.setValue(settings.volume)
            self._fade_in.setValue(settings.fade_in_s)
            self._fade_out.setValue(settings.fade_out_s)
        finally:
            for widget in widgets:
                widget.blockSignals(False)
        self._sync_enabled(effective_settings(settings))

    def _sync_enabled(self, settings: VideoExportSettings) -> None:
        """Grey out what the format ignores: the picture for audio-only, the sound for GIF."""
        picture = settings.has_video
        for widget in (self._rotation, self._flip_h, self._flip_v, self._height, self._fps):
            widget.setEnabled(picture)
        sound = settings.fmt != FORMAT_GIF
        self.layout().setRowVisible(self._mute, picture)
        self._mute.setEnabled(sound and picture)
        self._volume.setEnabled(sound and not settings.mute)
        self._quality.setEnabled(settings.fmt != FORMAT_GIF)

    def _emit(self, *_args) -> None:
        settings = self.settings()
        self._sync_enabled(settings)
        self.changed.emit(settings)
