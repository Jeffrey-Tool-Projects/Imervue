"""Qt tests for the in-viewer video overlay (``gpu_image_view.video_player``).

The overlay is a plain ``QWidget`` (no GL), so it runs headless. Frames are
fed straight into its video sink; one integration test plays a generated clip
through the real media backend.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QWheelEvent
from PySide6.QtMultimedia import QMediaPlayer, QVideoFrame
from PySide6.QtWidgets import QWidget

from Imervue.gpu_image_view import video_player as vp
from Imervue.gpu_image_view.video_playback import SETTINGS_KEY, VideoPlayerPrefs
from Imervue.gpu_image_view.video_player import VideoPlayerOverlay
from Imervue.user_settings.user_setting_dict import user_setting_dict


@pytest.fixture(autouse=True)
def _no_disk_save(monkeypatch):
    """Count debounced saves instead of starting their timer threads."""
    saves = []
    monkeypatch.setattr(vp, "schedule_save", lambda: saves.append(1))
    user_setting_dict.pop(SETTINGS_KEY, None)
    return saves


@pytest.fixture
def overlay(qapp):
    widget = VideoPlayerOverlay(None)
    yield widget
    widget.stop()
    widget.deleteLater()


def _solid_frame(width: int, height: int, color=Qt.GlobalColor.red) -> QVideoFrame:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(color)
    return QVideoFrame(image)


def test_starts_hidden_and_idle(overlay):
    assert overlay.isHidden()
    assert overlay.is_active is False
    assert overlay.path is None
    assert overlay.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_controls_never_take_focus(overlay):
    for child in overlay.findChildren(QWidget):
        if child.objectName() == "videoControlBar":
            continue
        assert child.focusPolicy() == Qt.FocusPolicy.NoFocus, child


def test_prefs_load_from_settings(qapp):
    user_setting_dict[SETTINGS_KEY] = {"volume": 0.25, "muted": True, "loop": False}
    widget = VideoPlayerOverlay(None)
    try:
        assert widget.prefs == VideoPlayerPrefs(0.25, True, False)
        assert widget._audio.volume() == pytest.approx(0.25)      # noqa: SLF001
        assert widget._audio.isMuted() is True                     # noqa: SLF001
        assert widget._volume_slider.value() == 25                 # noqa: SLF001
        assert widget._loop_button.isChecked() is False            # noqa: SLF001
        assert widget._player.loops() == QMediaPlayer.Loops.Once   # noqa: SLF001
    finally:
        widget.deleteLater()


def test_temporary_player_respects_initial_preferences_but_keeps_changes_local(qapp, _no_disk_save):
    saved = {"volume": 0.25, "muted": True, "loop": False}
    user_setting_dict[SETTINGS_KEY] = saved.copy()
    widget = VideoPlayerOverlay(remember_preferences=False)
    try:
        assert widget.prefs == VideoPlayerPrefs(0.25, True, False)
        widget.set_volume(0.5)
        widget.set_loop(True)
        assert widget.prefs == VideoPlayerPrefs(0.5, False, True)
        assert user_setting_dict[SETTINGS_KEY] == saved and not _no_disk_save
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_open_shows_and_stop_releases(overlay, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"")
    overlay.open(str(clip), autoplay=False)
    assert overlay.is_active and overlay.path == str(clip)
    assert overlay.isVisible() or not overlay.isHidden()
    assert Path(overlay._player.source().toLocalFile()) == clip  # noqa: SLF001
    overlay.stop()
    assert overlay.is_active is False
    assert overlay.isHidden()
    assert overlay._player.source().isEmpty()                    # noqa: SLF001


def test_open_without_backend_reports_instead_of_playing(overlay, tmp_path, monkeypatch):
    # A build without qt-plugins/multimedia: Qt emits no error for it, so the
    # overlay has to ask, or the video sits on its poster frame in silence.
    player = overlay._player                                     # noqa: SLF001
    monkeypatch.setattr(player, "isAvailable", lambda: False)
    played = []
    monkeypatch.setattr(player, "play", lambda: played.append(1))
    overlay.open(str(tmp_path / "clip.mp4"))
    assert played == []
    assert overlay.is_active
    assert "Qt Multimedia plugin missing" in overlay._error      # noqa: SLF001
    assert overlay._frame is None                                # noqa: SLF001


def test_open_with_backend_shows_no_error(overlay, tmp_path):
    overlay.open(str(tmp_path / "clip.mp4"), autoplay=False)
    assert overlay._player.isAvailable()                         # noqa: SLF001
    assert overlay._error is None                                # noqa: SLF001


def test_open_resets_speed(overlay, tmp_path):
    overlay._player.setPlaybackRate(2.0)                         # noqa: SLF001
    overlay.open(str(tmp_path / "a.mp4"), autoplay=False)
    assert overlay.playback_rate == 1.0


def test_frames_are_ignored_while_idle(overlay):
    overlay._sink.videoFrameChanged.emit(_solid_frame(8, 8))     # noqa: SLF001
    assert overlay._frame is None                                # noqa: SLF001


def test_frame_is_kept_and_painted_letterboxed(overlay, tmp_path):
    overlay.resize(400, 300)
    overlay.open(str(tmp_path / "a.mp4"), autoplay=False)
    overlay._sink.videoFrameChanged.emit(_solid_frame(160, 90))  # noqa: SLF001
    assert overlay._frame is not None                            # noqa: SLF001
    grab = overlay.grab().toImage()
    bar_top = overlay._bar.geometry().top()                     # noqa: SLF001
    centre = grab.pixelColor(200, bar_top // 2)
    assert centre.red() > 200 and centre.green() < 50
    # Wide frame in a taller area: black bars above the picture.
    assert grab.pixelColor(200, 1) == QColor(Qt.GlobalColor.black)


def test_invalid_frame_is_ignored(overlay, tmp_path):
    overlay.open(str(tmp_path / "a.mp4"), autoplay=False)
    overlay._sink.videoFrameChanged.emit(QVideoFrame())          # noqa: SLF001
    assert overlay._frame is None                                # noqa: SLF001


def test_error_sets_message_and_drops_frame(overlay, tmp_path):
    overlay.resize(300, 200)
    overlay.open(str(tmp_path / "a.mp4"), autoplay=False)
    overlay._sink.videoFrameChanged.emit(_solid_frame(8, 8))     # noqa: SLF001
    overlay._on_error(QMediaPlayer.Error.FormatError, "bad codec")   # noqa: SLF001
    assert "bad codec" in overlay._error                         # noqa: SLF001
    assert overlay._frame is None                                # noqa: SLF001
    overlay.grab()   # paints the error box without raising


def test_error_while_idle_is_ignored(overlay):
    overlay._on_error(QMediaPlayer.Error.ResourceError, "gone")  # noqa: SLF001
    assert overlay._error is None                                # noqa: SLF001


def test_empty_error_message_still_reports(overlay, tmp_path):
    overlay.open(str(tmp_path / "a.mp4"), autoplay=False)
    overlay._on_error(QMediaPlayer.Error.ResourceError, "")      # noqa: SLF001
    assert overlay._error.endswith("?")                          # noqa: SLF001


def test_set_volume_clamps_unmutes_and_saves(overlay, _no_disk_save):
    overlay.toggle_mute()
    overlay.set_volume(1.7)
    assert overlay.prefs == VideoPlayerPrefs(1.0, False, True)
    assert overlay._audio.isMuted() is False                     # noqa: SLF001
    assert overlay._volume_slider.value() == 100                 # noqa: SLF001
    assert user_setting_dict[SETTINGS_KEY] == {"volume": 1.0, "muted": False, "loop": True}
    assert len(_no_disk_save) == 2


def test_volume_slider_drives_volume(overlay):
    overlay._volume_slider.setValue(40)                          # noqa: SLF001
    assert overlay.prefs.volume == pytest.approx(0.4)


def test_toggle_mute_round_trip(overlay):
    overlay.toggle_mute()
    assert overlay.prefs.muted is True
    assert overlay._audio.isMuted() is True                      # noqa: SLF001
    overlay.toggle_mute()
    assert overlay.prefs.muted is False


def test_set_loop_switches_loop_count_and_button(overlay):
    overlay.set_loop(False)
    assert overlay._player.loops() == QMediaPlayer.Loops.Once    # noqa: SLF001
    assert overlay._loop_button.isChecked() is False             # noqa: SLF001
    overlay._loop_button.setChecked(True)                        # noqa: SLF001
    assert overlay.prefs.loop is True
    assert overlay._player.loops() == QMediaPlayer.Loops.Infinite  # noqa: SLF001


def test_step_speed_and_label(overlay):
    assert overlay.step_speed(1) == 1.25
    assert overlay._speed_button.text() == "1.25x"               # noqa: SLF001
    assert overlay.step_speed(-2) == 0.75


def test_speed_button_wraps_back_to_normal(overlay):
    overlay._player.setPlaybackRate(4.0)                         # noqa: SLF001
    overlay._cycle_speed()                                       # noqa: SLF001
    assert overlay.playback_rate == 1.0
    overlay._cycle_speed()                                       # noqa: SLF001
    assert overlay.playback_rate == 1.25


def test_toggle_play_and_seek_do_nothing_while_idle(overlay):
    overlay.toggle_play()
    overlay.seek_by(5000)
    assert overlay._player.playbackState() == QMediaPlayer.PlaybackState.StoppedState  # noqa: SLF001


def test_wheel_changes_volume(overlay):
    overlay.set_volume(0.5)
    event = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    overlay.wheelEvent(event)
    assert overlay.prefs.volume == pytest.approx(0.55)


def test_double_click_calls_back(qapp):
    calls = []
    widget = VideoPlayerOverlay(None, on_double_click=lambda: calls.append(1))
    try:
        from PySide6.QtTest import QTest
        widget.resize(200, 200)
        QTest.mouseDClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(50, 50))
        assert calls == [1]
    finally:
        widget.deleteLater()


def test_follows_parent_size(qapp):
    parent = QWidget()
    try:
        parent.resize(320, 240)
        parent.show()   # a hidden widget defers its resize events
        widget = VideoPlayerOverlay(parent)
        assert widget.size() == parent.size()
        parent.resize(500, 300)
        assert widget.size() == parent.size()
        widget.open("unused.mp4", autoplay=False)
        bar = widget._bar                                        # noqa: SLF001
        assert bar.geometry().bottom() == widget.height() - 1
        assert bar.width() == widget.width()
        widget.shutdown()
        parent.resize(100, 100)
        assert widget.size().width() == 500   # no longer following
    finally:
        parent.deleteLater()


def _write_clip(path, frames=12):
    iio = pytest.importorskip("imageio").v2
    pytest.importorskip("imageio_ffmpeg")
    import numpy as np
    writer = iio.get_writer(str(path), fps=12, codec="libx264", macro_block_size=16)
    try:
        for i in range(frames):
            writer.append_data(np.full((64, 96, 3), 20 * i % 255, dtype=np.uint8))
    finally:
        writer.close()


def test_real_clip_plays_frames_and_releases_file(overlay, tmp_path, pump_until):
    clip = tmp_path / "clip.mp4"
    _write_clip(clip)
    overlay._audio.setMuted(True)                                # noqa: SLF001
    overlay.open(str(clip))
    assert pump_until(lambda: overlay._frame is not None, timeout=10.0)   # noqa: SLF001
    assert overlay._frame.width() == 96                          # noqa: SLF001
    assert pump_until(lambda: overlay._player.duration() > 0)    # noqa: SLF001
    assert overlay._seek_slider.maximum() == overlay._player.duration()  # noqa: SLF001
    overlay.stop()
    clip.unlink()   # the stopped player no longer holds the file open
    assert not clip.exists()


def test_idle_player_reports_nothing_and_ignores_seeks(overlay):
    assert overlay.position_ms() == 0 and overlay.duration_ms() == 0
    assert overlay.is_playing is False
    assert overlay.current_frame() is None
    overlay.seek(500)
    assert overlay._player.position() == 0                       # noqa: SLF001


def test_a_seek_immediately_after_open_lands_on_the_latest_request(overlay, sample_video_clip,
                                                                   pump_until):
    overlay._audio.setMuted(True)
    overlay.open(sample_video_clip, autoplay=False)
    overlay.seek(200)
    overlay.seek(1400)
    assert pump_until(lambda: overlay.current_frame() is not None and overlay.duration_ms() > 0)
    assert overlay.position_ms() == pytest.approx(1400, abs=50)
    assert not overlay.is_playing


def test_relative_seek_while_opening_starts_at_the_pending_request(
        overlay, sample_video_clip, pump_until):
    overlay.open(sample_video_clip, autoplay=False)
    overlay.seek(1500)
    overlay.seek_by(-250)
    assert pump_until(lambda: overlay.current_frame() is not None)
    assert overlay.position_ms() == pytest.approx(1250, abs=50)


@pytest.mark.parametrize("stop", [True, False])
def test_a_seek_does_not_leak_into_a_reopened_file(overlay, sample_video_clip, stop, pump_until):
    overlay._audio.setMuted(True)
    overlay.open(sample_video_clip, autoplay=False)
    overlay.seek(1400)
    if stop:
        overlay.stop()
    overlay.open(sample_video_clip, autoplay=False)
    assert pump_until(lambda: overlay.current_frame() is not None)
    assert overlay.position_ms() < 100


def test_position_and_duration_signals_carry_ints(overlay):
    positions, durations = [], []
    overlay.position_changed.connect(positions.append)
    overlay.duration_changed.connect(durations.append)
    overlay._emit_position(1234)                                 # noqa: SLF001
    overlay._emit_duration(5000)                                 # noqa: SLF001
    assert positions == [1234] and durations == [5000]
    assert all(type(v) is int for v in positions + durations)


def test_open_without_autoplay_waits_paused_on_a_frame(overlay, tmp_path, pump_until):
    clip = tmp_path / "clip.mp4"
    _write_clip(clip)
    overlay._audio.setMuted(True)                                # noqa: SLF001
    durations = []
    overlay.duration_changed.connect(durations.append)
    overlay.open(str(clip), autoplay=False)
    assert pump_until(lambda: overlay.current_frame() is not None, timeout=10.0)
    assert overlay.is_playing is False
    assert pump_until(lambda: overlay.duration_ms() > 0)
    assert durations and durations[-1] == overlay.duration_ms()
    overlay.seek(10 ** 9)                                         # clamped to the end
    assert overlay._player.position() <= overlay.duration_ms()   # noqa: SLF001
    overlay.seek(500)
    assert pump_until(lambda: overlay.position_ms() == 500)


def test_the_bars_icons_are_light_on_its_dark_ground(qapp):
    """Qt's own play and volume icons are black: on this bar nobody saw them."""
    widget = VideoPlayerOverlay()
    try:
        for button in (widget._play_button, widget._mute_button, widget._loop_button):   # noqa: SLF001
            image = button.icon().pixmap(24, 24).toImage()
            ink = [image.pixelColor(x, y) for x in range(24) for y in range(24)
                   if image.pixelColor(x, y).alpha() > 200]
            assert ink, "the button shows something"
            assert min(colour.lightness() for colour in ink) > 200
        play = widget._play_button.icon().pixmap(24, 24).toImage()      # noqa: SLF001
        widget._on_state(QMediaPlayer.PlaybackState.PlayingState)       # noqa: SLF001
        assert widget._play_button.icon().pixmap(24, 24).toImage() != play  # noqa: SLF001
    finally:
        widget.deleteLater()
