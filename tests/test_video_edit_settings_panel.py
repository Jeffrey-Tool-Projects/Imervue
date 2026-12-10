"""Qt tests for the Video Edit output settings form (``video_edit.settings_panel``)."""
from __future__ import annotations

import pytest

from Imervue.video_edit.project import VideoExportSettings
from Imervue.video_edit.settings_panel import VideoSettingsPanel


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
