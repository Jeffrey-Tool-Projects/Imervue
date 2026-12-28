"""Qt tests for the Video Edit output settings form (``video_edit.settings_panel``)."""
from __future__ import annotations

import pytest

from Imervue.video_edit.project import MAX_VOLUME_PERCENT, VideoExportSettings
from Imervue.video_edit.settings_panel import VideoSettingsPanel, select_data


@pytest.fixture
def panel(qapp):
    widget = VideoSettingsPanel(VideoExportSettings(), None)
    yield widget
    widget.deleteLater()


def test_shows_and_reads_back_every_setting(panel):
    settings = VideoExportSettings(fmt="webm", speed=1.5, rotation=270, flip_h=True,
                                   flip_v=True, height=480, fps=24, quality="low",
                                   mute=False, volume=120, fade_in_s=1.5, fade_out_s=0.5)
    changes = []
    panel.changed.connect(changes.append)
    panel.set_settings(settings)
    assert changes == []          # showing settings is not an edit
    assert panel.settings() == settings


def test_an_edit_emits_the_new_settings(panel):
    changes = []
    panel.changed.connect(changes.append)
    panel._speed.setCurrentIndex(panel._speed.findData(2.0))   # noqa: SLF001
    panel._mute.setChecked(True)                              # noqa: SLF001
    assert changes[-1] == VideoExportSettings(speed=2.0, mute=True)


@pytest.mark.parametrize(("fmt", "picture", "mute", "volume", "quality"), [
    ("mp4", True, True, True, True),
    ("gif", True, False, False, False),
    ("m4a", False, False, True, True),
])
def test_controls_the_format_ignores_are_disabled(panel, fmt, picture, mute, volume, quality):
    panel.set_settings(VideoExportSettings(fmt=fmt))
    assert panel._rotation.isEnabled() is picture       # noqa: SLF001
    assert panel._height.isEnabled() is picture         # noqa: SLF001
    assert panel._mute.isEnabled() is mute              # noqa: SLF001
    assert panel._volume.isEnabled() is volume          # noqa: SLF001
    assert panel._quality.isEnabled() is quality        # noqa: SLF001


def test_muting_disables_the_volume(panel):
    panel._mute.setChecked(True)                        # noqa: SLF001
    assert not panel._volume.isEnabled()                # noqa: SLF001


@pytest.mark.parametrize(("fmt", "mute", "volume"), [
    ("mp4", True, 0),
    ("webm", True, MAX_VOLUME_PERCENT),
    ("mp4", False, 100),
])
def test_audio_only_keeps_the_video_mute_choice_through_format_changes(panel, fmt, mute, volume):
    video = VideoExportSettings(fmt=fmt, mute=mute, volume=volume)
    panel.set_settings(video)
    changes = []
    panel.changed.connect(changes.append)

    select_data(panel._format, "m4a")
    audio = VideoExportSettings(fmt="m4a", volume=volume)
    assert changes == [audio]
    assert panel.settings() == audio
    assert panel._mute.isHidden() and not panel._mute.isEnabled()
    assert panel._volume.isEnabled()

    select_data(panel._format, "gif")
    assert not panel.settings().keeps_audio(True)
    assert not panel._volume.isEnabled()
    select_data(panel._format, fmt)
    assert changes == [audio, video.with_changes(fmt="gif"), video]
    assert not panel._mute.isHidden() and panel._mute.isChecked() is mute
    assert panel._volume.isEnabled() is not mute


def test_loading_muted_m4a_preferences_is_silent_and_leaves_volume_editable(panel):
    saved = VideoExportSettings(fmt="m4a", mute=True, volume=80)
    changes = []
    panel.changed.connect(changes.append)
    panel.set_settings(saved)
    assert changes == []
    assert panel._volume.isEnabled()
    assert panel.settings() == VideoExportSettings(fmt="m4a", volume=80)
    assert panel.preferences() == saved

    panel._volume.setValue(0)
    assert changes == [VideoExportSettings(fmt="m4a", volume=0)]
    assert panel.preferences() == saved.with_changes(volume=0)

    select_data(panel._format, "webm")
    assert panel._mute.isChecked() and not panel._mute.isHidden()
    assert panel.settings() == VideoExportSettings(fmt="webm", mute=True, volume=0)


def test_reopening_m4a_settings_exports_sound_and_preserves_video_mute(
        qapp, sample_video_clip, tmp_path, monkeypatch, pump_until):
    from Imervue.video_edit import workspace as vw
    from Imervue.video_edit.project import SETTINGS_KEY

    saved = VideoExportSettings(fmt="m4a", mute=True, volume=75, fade_in_s=0.25)
    monkeypatch.setitem(vw.user_setting_dict, SETTINGS_KEY, saved.to_dict())
    saves = []
    monkeypatch.setattr(vw, "schedule_save", lambda: saves.append(1))
    editor = vw.VideoEditWorkspace()
    editor._player._audio.setMuted(True)
    try:
        editor.load(sample_video_clip)
        assert pump_until(lambda: editor.probe is not None, timeout=30)
        assert not saves
        assert editor._settings == saved.with_changes(mute=False)
        panel = editor._settings_panel
        assert panel._mute.isChecked() and panel._volume.isEnabled()
        audio = str(tmp_path / "sound.m4a")
        assert editor.export_to(audio), editor._status.text()
        assert pump_until(lambda: not editor.export_running, timeout=60)
        assert editor._last_output == audio
        select_data(panel._format, "mp4")
        assert editor._settings.mute
        video = str(tmp_path / "muted.mp4")
        assert editor.export_to(video)
        assert pump_until(lambda: not editor.export_running, timeout=60)
        assert editor._last_output == video
        editor.load(audio)
        assert pump_until(lambda: editor.probe is not None, timeout=30)
        assert editor.probe.has_audio and not editor.probe.has_video
        editor.load(video)
        assert pump_until(lambda: editor.probe is not None, timeout=30)
        assert editor.probe.has_video and not editor.probe.has_audio
    finally:
        editor.shutdown()
        editor.deleteLater()
