"""In-viewer video playback: a QtMultimedia player drawn over the deep-zoom view.

When the viewer opens a video, :class:`VideoPlayerOverlay` covers the GL view,
plays the file with sound through ``QMediaPlayer`` and paints each decoded
frame letterboxed, with a control bar (play / pause, seek bar, time, mute,
volume, speed, loop) along the bottom. Until the first frame arrives, or when
the file cannot be played, it paints nothing over the poster frame the viewer
already shows, apart from the error text.

The overlay and its controls never take keyboard focus, so the viewer keeps
its keys: arrows still change file, and the animation keys (Space, comma,
period, brackets) are routed here by the key dispatcher. All arithmetic lives
in :mod:`Imervue.gpu_image_view.video_playback`.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoFrame, QVideoSink
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSlider,
    QStyle,
    QToolButton,
    QWidget,
)

from Imervue.gpu_image_view.video_playback import (
    NORMAL_RATE,
    SETTINGS_KEY,
    VideoPlayerPrefs,
    clamp_position,
    clamp_volume,
    letterbox_rect,
    position_text,
    seek_target,
    step_rate,
    volume_after_wheel,
)
from Imervue.gui.tool_icons import tool_icon
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict

logger = logging.getLogger("Imervue.video_player")

_VOLUME_SLIDER_MAX = 100
_VOLUME_SLIDER_WIDTH = 90
_BAR_MARGIN = 6
_BAR_STYLE = (
    "QWidget#videoControlBar { background: rgba(0, 0, 0, 170); }"
    "QLabel, QToolButton { color: white; }"
)
_BAR_ICON = "#ffffff"      # the bar is dark in every theme; the style's own icons are black
_ERROR_TEXT_RGBA = (255, 255, 255, 235)
_ERROR_BACK_RGBA = (0, 0, 0, 170)
_ERROR_PAD = 10
# Shown when Qt finds no multimedia backend plugin (a build that left out
# ``qt-plugins/multimedia``); the player's own text is just "Not available".
_NO_BACKEND_DETAIL = "no video playback backend (Qt Multimedia plugin missing)"


def _tr(key: str, fallback: str) -> str:
    """Look up a translation, falling back to the English text."""
    return language_wrapper.language_word_dict.get(key, fallback)


class _SeekSlider(QSlider):
    """Horizontal slider that jumps to the clicked spot instead of paging."""

    def mousePressEvent(self, event) -> None:
        """Move the handle under the cursor before the normal drag starts."""
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > self.minimum():
            value = QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), int(event.position().x()), self.width())
            self.setValue(value)
            self.sliderMoved.emit(value)
        super().mousePressEvent(event)


def _no_focus(widget: QWidget) -> QWidget:
    """Keep ``widget`` out of the focus chain so the viewer keeps its keys."""
    widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return widget


class VideoPlayerOverlay(QWidget):
    """Video player covering its parent view; see the module docstring."""

    # The playhead and the length in ms, as the media player reports them;
    # the Video Edit tab follows them.
    position_changed = Signal(int)
    duration_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None, *,
                 on_double_click: Callable[[], None] | None = None,
                 remember_preferences: bool = True, show_time: bool = True) -> None:
        super().__init__(parent)
        _no_focus(self)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._on_double_click = on_double_click
        self._path: str | None = None
        self._pending_seek: int | None = None
        self._frame: QImage | None = None
        self._error: str | None = None
        self._dragging = False
        self._remember_preferences = remember_preferences
        self._prefs = VideoPlayerPrefs.from_dict(user_setting_dict.get(SETTINGS_KEY))

        self._audio = QAudioOutput(self)
        self._sink = QVideoSink(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoSink(self._sink)
        self._build_controls()
        self._time_label.setVisible(show_time)
        self._connect_player()
        self._apply_prefs()
        if parent is not None:
            parent.installEventFilter(self)
            self.setGeometry(parent.rect())
        self.hide()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build_controls(self) -> None:
        """Build the bottom control bar."""
        bar = QWidget(self)
        bar.setObjectName("videoControlBar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bar.setStyleSheet(_BAR_STYLE)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(_BAR_MARGIN, _BAR_MARGIN, _BAR_MARGIN, _BAR_MARGIN)
        self._play_button = _no_focus(QToolButton(bar))
        self._play_button.setIcon(tool_icon("play", colour=_BAR_ICON))
        self._play_button.clicked.connect(self.toggle_play)
        self._seek_slider = _no_focus(_SeekSlider(Qt.Orientation.Horizontal, bar))
        self._seek_slider.setToolTip(_tr("video_seek", "Seek"))
        self._seek_slider.sliderPressed.connect(self._on_seek_pressed)
        self._seek_slider.sliderReleased.connect(self._on_seek_released)
        self._seek_slider.sliderMoved.connect(self.seek)
        self._time_label = QLabel(position_text(0, 0), bar)
        self._mute_button = _no_focus(QToolButton(bar))
        self._mute_button.clicked.connect(self.toggle_mute)
        self._volume_slider = _no_focus(QSlider(Qt.Orientation.Horizontal, bar))
        self._volume_slider.setRange(0, _VOLUME_SLIDER_MAX)
        self._volume_slider.setFixedWidth(_VOLUME_SLIDER_WIDTH)
        self._volume_slider.setToolTip(_tr("video_volume", "Volume"))
        self._volume_slider.valueChanged.connect(
            lambda value: self.set_volume(value / _VOLUME_SLIDER_MAX))
        self._speed_button = _no_focus(QToolButton(bar))
        self._speed_button.setToolTip(_tr("video_speed", "Playback speed"))
        self._speed_button.clicked.connect(self._cycle_speed)
        self._loop_button = _no_focus(QToolButton(bar))
        self._loop_button.setIcon(tool_icon("loop", colour=_BAR_ICON))
        self._loop_button.setCheckable(True)
        self._loop_button.setToolTip(_tr("video_loop", "Loop"))
        self._loop_button.toggled.connect(self.set_loop)
        for widget in (self._play_button, self._seek_slider, self._time_label,
                       self._mute_button, self._volume_slider, self._speed_button,
                       self._loop_button):
            layout.addWidget(widget, 1 if widget is self._seek_slider else 0)
        self._bar = bar

    def _connect_player(self) -> None:
        """Wire the media player's signals to the overlay."""
        player = self._player
        player.durationChanged.connect(self._on_duration)
        player.seekableChanged.connect(self._try_seek)
        player.mediaStatusChanged.connect(self._try_seek)
        player.positionChanged.connect(self._on_position)
        player.playbackStateChanged.connect(self._on_state)
        player.playbackRateChanged.connect(self._show_rate)
        player.errorOccurred.connect(self._on_error)
        # The player's signals carry a 64-bit qint64, which a Signal(int) refuses
        # to be connected to directly; pass them on through a slot.
        player.positionChanged.connect(self._emit_position)
        player.durationChanged.connect(self._emit_duration)
        self._sink.videoFrameChanged.connect(self._on_frame)

    def _apply_prefs(self) -> None:
        """Push the saved volume, mute and loop into the player and controls."""
        prefs = self._prefs
        self._audio.setVolume(prefs.volume)
        self._audio.setMuted(prefs.muted)
        self._player.setLoops(
            QMediaPlayer.Loops.Infinite if prefs.loop else QMediaPlayer.Loops.Once)
        self._volume_slider.blockSignals(True)
        self._volume_slider.setValue(round(prefs.volume * _VOLUME_SLIDER_MAX))
        self._volume_slider.blockSignals(False)
        self._loop_button.blockSignals(True)
        self._loop_button.setChecked(prefs.loop)
        self._loop_button.blockSignals(False)
        self._show_mute()
        self._show_rate(self._player.playbackRate())

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @property
    def path(self) -> str | None:
        """The video being played, or None when stopped."""
        return self._path

    @property
    def is_active(self) -> bool:
        """True while a video is loaded into the player."""
        return self._path is not None

    @property
    def prefs(self) -> VideoPlayerPrefs:
        """The current volume / mute / loop preferences."""
        return self._prefs

    @property
    def playback_rate(self) -> float:
        """The current playback speed (1.0 is normal)."""
        return self._player.playbackRate()

    def open(self, path: str, *, autoplay: bool = True) -> None:
        """Load ``path`` and show the overlay; play it, or wait paused on its first frame."""
        self._pending_seek = None
        self._path = path
        self._frame = None
        self._error = None
        self._player.setPlaybackRate(NORMAL_RATE)
        self._player.setSource(QUrl.fromLocalFile(path))
        self._sync_geometry()
        self.show()
        self.raise_()
        if not self._player.isAvailable():
            # No multimedia backend plugin was found: the player emits no
            # error for this, so without the check the video would sit on
            # its poster frame and never play, with nothing said.
            self._report_error(_NO_BACKEND_DETAIL)
            return
        if autoplay:
            self._player.play()
        else:
            # Paused rather than stopped: the player then decodes the first
            # frame, and a seek shows the frame it lands on.
            self._player.pause()
        self.update()

    @property
    def is_playing(self) -> bool:
        """True while the video is playing (not paused or stopped)."""
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def position_ms(self) -> int:
        """The playhead in ms (0 when nothing is loaded)."""
        return int(self._player.position()) if self.is_active else 0

    def duration_ms(self) -> int:
        """The video's length in ms, or 0 while unknown."""
        return int(self._player.duration()) if self.is_active else 0

    def seek(self, ms: int) -> None:
        """Move to the latest requested time as soon as the active video is seekable."""
        if self.is_active:
            self._pending_seek = ms
            self._try_seek()

    def _try_seek(self) -> None:
        # Qt can deliver the duration before the seekable flag and LoadedMedia.
        if self._pending_seek is None or not self._player.isSeekable() \
                or self._player.mediaStatus() == QMediaPlayer.MediaStatus.LoadingMedia \
                or self._player.duration() <= 0:
            return
        ms, self._pending_seek = self._pending_seek, None
        self._player_set_position(clamp_position(ms, self._player.duration()))

    def current_frame(self) -> QImage | None:
        """The frame on screen, or None before the first one arrives."""
        return self._frame

    def stop(self) -> None:
        """Stop playback, release the file and hide the overlay."""
        self._pending_seek = None
        self._player.stop()
        # An empty source closes the file, so it can be deleted or renamed.
        self._player.setSource(QUrl())
        self._path = None
        self._frame = None
        self._error = None
        self.hide()

    def pause(self) -> None:
        """Pause playback (no-op when nothing is playing)."""
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()

    def toggle_play(self) -> None:
        """Play when paused or stopped, pause when playing."""
        if not self.is_active:
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def seek_by(self, delta_ms: int) -> None:
        """Jump ``delta_ms`` forward (positive) or back (negative)."""
        if self.is_active:
            current = self._pending_seek if self._pending_seek is not None else self.position_ms()
            self.seek(seek_target(current, delta_ms, self.duration_ms()))

    def step_speed(self, steps: int) -> float:
        """Move the playback speed ``steps`` places along the offered rates; return it."""
        rate = step_rate(self._player.playbackRate(), steps)
        self._player.setPlaybackRate(rate)
        return rate

    def set_volume(self, volume: float) -> None:
        """Set and remember the volume (0.0 to 1.0); a change unmutes."""
        volume = clamp_volume(volume)
        self._audio.setVolume(volume)
        self._audio.setMuted(False)
        self._store(VideoPlayerPrefs(volume, False, self._prefs.loop))
        self._volume_slider.blockSignals(True)
        self._volume_slider.setValue(round(volume * _VOLUME_SLIDER_MAX))
        self._volume_slider.blockSignals(False)
        self._show_mute()

    def toggle_mute(self) -> None:
        """Mute or unmute, and remember it."""
        muted = not self._prefs.muted
        self._audio.setMuted(muted)
        self._store(VideoPlayerPrefs(self._prefs.volume, muted, self._prefs.loop))
        self._show_mute()

    def set_loop(self, loop: bool) -> None:
        """Repeat the video forever (True) or play it once, and remember it."""
        self._player.setLoops(
            QMediaPlayer.Loops.Infinite if loop else QMediaPlayer.Loops.Once)
        self._store(VideoPlayerPrefs(self._prefs.volume, self._prefs.muted, bool(loop)))
        if self._loop_button.isChecked() != bool(loop):
            self._loop_button.blockSignals(True)
            self._loop_button.setChecked(bool(loop))
            self._loop_button.blockSignals(False)

    def shutdown(self) -> None:
        """Stop and release the player; called when the viewer goes away."""
        self.stop()
        parent = self.parentWidget()
        if parent is not None:
            parent.removeEventFilter(self)

    # ------------------------------------------------------------------
    # Player feedback
    # ------------------------------------------------------------------
    def _store(self, prefs: VideoPlayerPrefs) -> None:
        self._prefs = prefs
        if self._remember_preferences:
            user_setting_dict[SETTINGS_KEY] = prefs.to_dict()
            schedule_save()

    def _emit_position(self, position_ms: int) -> None:
        self.position_changed.emit(int(position_ms))

    def _emit_duration(self, duration_ms: int) -> None:
        self.duration_changed.emit(int(duration_ms))

    def _player_set_position(self, ms: int) -> None:
        self._player.setPosition(int(ms))
        self._time_label.setText(position_text(ms, self._player.duration()))

    def _on_seek_pressed(self) -> None:
        self._dragging = True

    def _on_seek_released(self) -> None:
        self._dragging = False
        self.seek(self._seek_slider.value())

    def _on_duration(self, duration_ms: int) -> None:
        self._seek_slider.setRange(0, max(0, int(duration_ms)))
        self._time_label.setText(position_text(self._player.position(), duration_ms))
        self._try_seek()

    def _on_position(self, position_ms: int) -> None:
        if not self._dragging:
            self._seek_slider.blockSignals(True)
            self._seek_slider.setValue(int(position_ms))
            self._seek_slider.blockSignals(False)
        self._time_label.setText(position_text(position_ms, self._player.duration()))

    def _on_state(self, state: QMediaPlayer.PlaybackState) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self._play_button.setIcon(
            tool_icon("pause" if playing else "play", colour=_BAR_ICON))
        self._play_button.setToolTip(
            _tr("video_pause", "Pause") if playing else _tr("video_play", "Play"))

    def _show_mute(self) -> None:
        muted = self._prefs.muted
        self._mute_button.setIcon(
            tool_icon("volume_off" if muted else "volume", colour=_BAR_ICON))
        self._mute_button.setToolTip(
            _tr("video_unmute", "Unmute") if muted else _tr("video_mute", "Mute"))

    def _show_rate(self, rate: float) -> None:
        self._speed_button.setText(f"{rate:g}x")

    def _cycle_speed(self) -> None:
        """The speed button steps up, and wraps from the fastest back to normal."""
        current = self._player.playbackRate()
        rate = step_rate(current, 1)
        self._player.setPlaybackRate(NORMAL_RATE if rate == current else rate)

    def _on_error(self, _error: QMediaPlayer.Error, message: str) -> None:
        if not self.is_active:
            return
        self._report_error(message)

    def _report_error(self, message: str) -> None:
        """Log ``message`` and show it over the poster frame in place of the video."""
        logger.warning("Video playback failed for %s: %s", self._path, message)
        self._error = _tr("video_error", "Can't play this video: {error}").format(
            error=message or "?")
        self._frame = None
        self.update()

    def _on_frame(self, frame: QVideoFrame) -> None:
        if not self.is_active or not frame.isValid():
            return
        image = frame.toImage()
        if image.isNull():
            return
        self._frame = image
        self.update(self._video_rect())

    # ------------------------------------------------------------------
    # Geometry, painting, input
    # ------------------------------------------------------------------
    def _video_rect(self) -> QRect:
        """The area above the control bar that frames are fitted into."""
        return QRect(0, 0, self.width(), max(0, self.height() - self._bar.height()))

    def _sync_geometry(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        hint = self._bar.sizeHint().height()
        self._bar.setGeometry(0, self.height() - hint, self.width(), hint)

    def resizeEvent(self, event) -> None:
        """Keep the control bar pinned to the bottom edge."""
        super().resizeEvent(event)
        hint = self._bar.sizeHint().height()
        self._bar.setGeometry(0, self.height() - hint, self.width(), hint)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Follow the parent view's size."""
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.setGeometry(watched.rect())
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:
        """Draw the current frame letterboxed, or the error text over the poster."""
        painter = QPainter(self)
        try:
            area = self._video_rect()
            if self._frame is not None:
                painter.fillRect(area, Qt.GlobalColor.black)
                x, y, w, h = letterbox_rect(
                    (self._frame.width(), self._frame.height()),
                    (area.width(), area.height()))
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                painter.drawImage(QRect(x, y, w, h), self._frame)
            elif self._error:
                self._paint_error(painter, area)
        finally:
            painter.end()

    def _paint_error(self, painter: QPainter, area: QRect) -> None:
        metrics = painter.fontMetrics()
        text_rect = metrics.boundingRect(
            area.adjusted(_ERROR_PAD, 0, -_ERROR_PAD, 0),
            Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter, self._error)
        box = text_rect.adjusted(-_ERROR_PAD, -_ERROR_PAD, _ERROR_PAD, _ERROR_PAD)
        box.moveCenter(area.center())
        painter.fillRect(box, QColor(*_ERROR_BACK_RGBA))
        painter.setPen(QColor(*_ERROR_TEXT_RGBA))
        painter.drawText(box, Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter,
                         self._error)

    def mousePressEvent(self, event) -> None:
        """A left click on the picture plays or pauses."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_play()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        """A double click toggles full screen (the two clicks cancel out on play)."""
        if event.button() == Qt.MouseButton.LeftButton and self._on_double_click:
            self._on_double_click()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event) -> None:
        """The wheel changes the volume."""
        self.set_volume(volume_after_wheel(self._prefs.volume, event.angleDelta().y()))
        event.accept()
