"""Tests for the video start / stop wiring in ``gpu_image_view.view_resources``.

The mixin methods are called on a stand-in object so no GL view is built.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gpu_image_view.view_resources import ViewResourcesMixin


class _FakePlayer:
    """Records what the viewer asked of the video overlay."""

    def __init__(self, path=None):
        self.path = path
        self.calls: list[tuple] = []

    @property
    def is_active(self):
        return self.path is not None

    def open(self, path, *, autoplay=True):
        self.path = path
        self.calls.append(("open", path, autoplay))

    def stop(self):
        self.path = None
        self.calls.append(("stop",))

    def pause(self):
        self.calls.append(("pause",))


class _View(SimpleNamespace):
    _init_video = ViewResourcesMixin._init_video
    _stop_video = ViewResourcesMixin._stop_video
    _pause_video = ViewResourcesMixin._pause_video
    _video_is_stale = ViewResourcesMixin._video_is_stale
    _stop_stale_video = ViewResourcesMixin._stop_stale_video

    def isVisible(self):   # noqa: N802 - mirrors QWidget
        return self.visible


def _view(player=None, *, visible=True, shown=None, grid=False,
          deep_zoom=None, loading=None):
    return _View(_video_player=player, visible=visible, _deep_zoom_path=shown,
                 tile_grid_mode=grid, deep_zoom=deep_zoom, _deep_zoom_loading=loading)


def test_class_default_is_no_player():
    assert ViewResourcesMixin._video_player is None


def test_init_video_ignores_stills():
    player = _FakePlayer()
    view = _view(player)
    view._init_video("photo.jpg")
    assert player.calls == []


@pytest.mark.parametrize(("visible", "autoplay"), [(True, True), (False, False)])
def test_init_video_plays_only_when_on_screen(visible, autoplay):
    player = _FakePlayer()
    view = _view(player, visible=visible)
    view._init_video("clip.MP4")
    assert player.calls == [("open", "clip.MP4", autoplay)]


def test_init_video_builds_the_overlay_once(qapp, monkeypatch):
    from Imervue.gpu_image_view import video_player
    built = []

    class _Overlay(_FakePlayer):
        def __init__(self, parent, *, on_double_click):
            super().__init__()
            built.append((parent, on_double_click))

    monkeypatch.setattr(video_player, "VideoPlayerOverlay", _Overlay)
    view = _view(None)
    view._init_video("a.mp4")
    view._init_video("b.mp4")
    assert len(built) == 1 and built[0][0] is view
    assert callable(built[0][1])
    assert view._video_player.path == "b.mp4"


def test_stop_video_only_stops_an_active_player():
    idle = _FakePlayer()
    _view(idle)._stop_video()
    assert idle.calls == []
    playing = _FakePlayer("a.mp4")
    _view(playing)._stop_video()
    assert playing.calls == [("stop",)]
    _view(None)._stop_video()   # no player yet: nothing to do


def test_pause_video():
    player = _FakePlayer("a.mp4")
    _view(player)._pause_video()
    assert player.calls == [("pause",)]
    _view(None)._pause_video()


def test_stale_video_is_stopped_after_the_last_delete():
    player = _FakePlayer("a.mp4")
    view = _view(player, shown="a.mp4", grid=True)
    assert view._video_is_stale() is True
    view._stop_stale_video()
    assert player.calls == [("stop",)]


def test_current_video_is_kept():
    player = _FakePlayer("a.mp4")
    view = _view(player, shown="a.mp4", deep_zoom=object())
    assert view._video_is_stale() is False
    view._stop_stale_video()
    assert player.calls == []


def test_no_player_is_never_stale():
    assert _view(None, grid=True)._video_is_stale() is False
    assert _view(_FakePlayer(), grid=True)._video_is_stale() is False


class _AnimView(SimpleNamespace):
    _init_animation = ViewResourcesMixin._init_animation
    _stop_animation = ViewResourcesMixin._stop_animation


class _FakeAnimationPlayer:
    """Stands in for ``AnimationPlayer``; records which paths were loaded."""

    loaded: list[str] = []

    def __init__(self, _view, path):
        self.path = path

    def load(self):
        _FakeAnimationPlayer.loaded.append(self.path)
        return False


@pytest.fixture
def fake_animation_player(monkeypatch):
    from Imervue.gpu_image_view.actions import animation_player
    _FakeAnimationPlayer.loaded = []
    monkeypatch.setattr(animation_player, "AnimationPlayer", _FakeAnimationPlayer)
    return _FakeAnimationPlayer


@pytest.mark.parametrize("path", ["clip.mp4", "CLIP.MKV", "a.webm"])
def test_init_animation_skips_videos(fake_animation_player, path):
    view = _AnimView(_animation=None)
    view._init_animation(path)
    assert fake_animation_player.loaded == []
    assert view._animation is None


def test_init_animation_still_probes_images(fake_animation_player):
    view = _AnimView(_animation=None)
    view._init_animation("anim.gif")
    assert fake_animation_player.loaded == ["anim.gif"]
