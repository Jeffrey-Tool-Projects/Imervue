"""``GPUImageView.paintGL`` gives up quietly on a torn-down GL context only.

A queued paint can arrive after the context is gone; ``glClear`` then raises
``GLError`` and the frame is abandoned with native painting closed. Any other
error propagates. A paint that arrives inside a paint waits for its own turn.
Driven unbound with a fake painter, so no GL widget is built.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from OpenGL.error import GLError

from Imervue.gpu_image_view import gpu_image_view as mod
from Imervue.gpu_image_view.gpu_image_view import GPUImageView


class _Painter:
    log: list[str] = []

    def __init__(self, _widget):
        pass

    def beginNativePainting(self):  # noqa: N802 - mirrors Qt's camelCase API
        self.log.append("begin")

    def endNativePainting(self):  # noqa: N802 - mirrors Qt's camelCase API
        self.log.append("end")


class _LiveContext:
    @staticmethod
    def currentContext():  # noqa: N802 - mirrors Qt's camelCase API
        return object()


@pytest.fixture
def painter(monkeypatch):
    _Painter.log = []
    monkeypatch.setattr(mod, "QPainter", _Painter)
    monkeypatch.setattr("PySide6.QtGui.QOpenGLContext", _LiveContext)
    monkeypatch.setattr(mod, "glClearColor", lambda *_rgba: None)
    return _Painter


def _raise(exc):
    def _fail(*_args):
        raise exc
    return _fail


def _view(**state):
    """A stand-in with the state ``paintGL`` reads and the real frame method."""
    view = SimpleNamespace(_in_paint_gl=False, **state)
    view._paint_frame = lambda: GPUImageView._paint_frame(view)
    return view


def test_torn_down_context_abandons_the_frame(painter, monkeypatch):
    monkeypatch.setattr(mod, "glClear", _raise(GLError(1282, None)))
    GPUImageView.paintGL(_view())
    assert painter.log == ["begin", "end"]


def test_unexpected_clear_error_propagates(painter, monkeypatch):
    monkeypatch.setattr(mod, "glClear", _raise(TypeError("bad mask")))
    with pytest.raises(TypeError):
        GPUImageView.paintGL(_view())


def test_the_guard_is_released_after_a_failed_frame(painter, monkeypatch):
    monkeypatch.setattr(mod, "glClear", _raise(TypeError("bad mask")))
    view = _view()
    with pytest.raises(TypeError):
        GPUImageView.paintGL(view)
    assert view._in_paint_gl is False


def test_a_paint_inside_a_paint_is_put_off(painter, monkeypatch):
    """Qt's GL painters share one engine: the inner one would end the outer one's."""
    later = []
    monkeypatch.setattr(mod, "call_later", lambda _ms, _owner, fn: later.append(fn))
    frames = []
    view = SimpleNamespace(_in_paint_gl=False, update=lambda: frames.append("repaint"))

    def frame():
        frames.append("start")
        GPUImageView.paintGL(view)      # what a progress bar's repaint() used to do
        frames.append("end")

    view._paint_frame = frame
    GPUImageView.paintGL(view)
    assert frames == ["start", "end"]

    for fn in later:
        fn()
    assert frames == ["start", "end", "repaint"]
    assert view._in_paint_gl is False
