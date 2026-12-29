"""``DeepZoomLoadingMixin`` decisions that need no GL context."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin
from Imervue.gpu_image_view.shown_file_watch import ShownFileWatch

_LIMIT = 60 * 1024 * 1024


@pytest.mark.parametrize("name", ["a.nef", "b.CR2", "c.dng"])
def test_raw_files_decode_progressively(tmp_path, name):
    """This path imported a removed ``image_loader._RAW_EXTS`` and raised ImportError."""
    path = tmp_path / name
    path.write_bytes(b"\x00")
    assert DeepZoomLoadingMixin._should_progressive_decode(None, str(path)) is True


def test_small_ordinary_file_loads_in_one_pass(tmp_path):
    path = tmp_path / "a.png"
    path.write_bytes(b"\x00" * 16)
    assert DeepZoomLoadingMixin._should_progressive_decode(None, str(path)) is False


def test_large_file_decodes_progressively(tmp_path):
    path = tmp_path / "big.png"
    with path.open("wb") as fh:
        fh.truncate(60 * 1024 * 1024)
    assert DeepZoomLoadingMixin._should_progressive_decode(None, str(path)) is True


def test_missing_file_loads_in_one_pass(tmp_path):
    assert DeepZoomLoadingMixin._should_progressive_decode(None, str(tmp_path / "gone.png")) is False


@pytest.mark.parametrize(("name", "size", "progressive"), [
    ("photo.png", _LIMIT - 1, False), ("photo.png", _LIMIT, True),
    ("gone.png", None, False), ("raw.CR3", None, True),
])
def test_progressive_decode_reuses_the_watch_stat(
        qapp, tmp_path, monkeypatch, name, size, progressive):
    path = tmp_path / name
    if size is not None:
        with path.open("wb") as output:
            output.truncate(size)
    watch = ShownFileWatch(lambda _path: True, Mock())
    view = SimpleNamespace(_shown_file_watch=watch)
    try:
        watch.follow(str(path))
        with monkeypatch.context() as patch:
            patch.setattr(Path, "stat", lambda _p: pytest.fail("second GUI stat"))
            assert DeepZoomLoadingMixin._should_progressive_decode(view, str(path)) is progressive
        watch.follow(str(tmp_path / "other.png"))
        assert DeepZoomLoadingMixin._should_progressive_decode(view, str(path)) is progressive
    finally:
        watch.follow(None)
        watch.deleteLater()
