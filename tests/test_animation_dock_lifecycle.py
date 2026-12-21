"""The animation dock must stop playback when hidden.

The playback QTimer kept ticking after the dock was closed / the tab switched
away, advancing the timeline and mutating the canvas in the background.
"""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtGui import QHideEvent

from Imervue.paint.animation_dock import AnimationDock


def test_stop_playback_stops_the_timer():
    stopped: list = []
    ended: list = []
    fake = SimpleNamespace(
        _is_playing=True,
        _timer=SimpleNamespace(stop=lambda: stopped.append(True)),
        _play_btn=SimpleNamespace(setText=lambda _t: None),
        playback_stopped=SimpleNamespace(emit=lambda: ended.append(True)),
    )
    AnimationDock.stop_playback(fake)
    assert stopped == [True]
    assert fake._is_playing is False
    assert ended == [True]                       # the canvas preview is taken down


def test_stop_playback_is_a_noop_when_not_playing():
    stopped: list = []
    fake = SimpleNamespace(
        _is_playing=False,
        _timer=SimpleNamespace(stop=lambda: stopped.append(True)),
    )
    AnimationDock.stop_playback(fake)
    assert stopped == []


def test_hide_event_stops_playback(qapp):
    dock = AnimationDock()
    try:
        dock._is_playing = True
        dock._timer.start(1000)
        assert dock._timer.isActive()
        dock.hideEvent(QHideEvent())
        assert dock.is_playing() is False
        assert not dock._timer.isActive()
    finally:
        dock.deleteLater()


def test_playback_previews_frames_without_selecting_them(qapp):
    import numpy as np

    from Imervue.paint.animation_timeline import AnimationTimeline
    timeline = AnimationTimeline()
    for value in (10, 20):
        timeline.add_frame(np.full((4, 4, 4), value, dtype=np.uint8))
    dock = AnimationDock(timeline)
    previews, selected, stops = [], [], []
    dock.playback_frame.connect(previews.append)
    dock.frame_selected.connect(selected.append)
    dock.playback_stopped.connect(lambda: stops.append(True))
    try:
        dock.start_playback()
        dock._on_tick()  # noqa: SLF001
        assert previews and selected == []
        dock.stop_playback()
        assert stops == [True]
    finally:
        dock.deleteLater()
