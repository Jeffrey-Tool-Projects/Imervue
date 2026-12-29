"""Saving a frame beside a video without replacing other files."""
from __future__ import annotations

import errno
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QImage

from Imervue.video_edit import snapshot

_TAIL = "_frame_01-01-234.png"
_MS = 61_234


@pytest.fixture
def frame():
    image = QImage(8, 6, QImage.Format.Format_RGB32)
    image.fill(0xDEADBE)
    return image


def _units(value):
    return len(str(value).encode("utf-16-le")) // 2


@pytest.mark.parametrize("extra", [0, 1, 10])
def test_windows_path_keeps_every_whole_character_that_fits(tmp_path, monkeypatch, extra):
    monkeypatch.setattr(snapshot, "_WINDOWS", True)
    room = 259 - _units(tmp_path / _TAIL)
    stem = "山" * (room - 2) + "🎥" + "x" * extra
    source = tmp_path / (stem + ".mp4")
    path = snapshot.snapshot_path(source, _MS)
    assert _units(path) == 259
    assert path.name == stem[:room - 1] + _TAIL
    numbered = snapshot.snapshot_path(source, _MS, 11)
    assert numbered.name == stem[:room - 3] + "_frame_01-01-234_11.png"


@pytest.mark.parametrize("serial", [0, 1, 10])
def test_posix_component_budget_keeps_unicode_and_numbered_tail(monkeypatch, serial):
    monkeypatch.setattr(snapshot, "_WINDOWS", False)
    stem = "🎥山" * 36
    path = snapshot.snapshot_path(Path(stem + ".mp4"), _MS, serial)
    tail = _TAIL if not serial else f"_frame_01-01-234_{serial}.png"
    prefix = path.name.removesuffix(tail)
    assert path.name.endswith(tail) and stem.startswith(prefix)
    assert len(os.fsencode(path.name)) <= 255
    assert len(os.fsencode(stem[:len(prefix) + 1] + tail)) > 255


def test_no_room_for_timestamp_does_not_create_a_file(monkeypatch, tmp_path, frame):
    monkeypatch.setattr(snapshot, "_WINDOWS", True)
    room = 259 - _units(tmp_path / _TAIL)
    source = tmp_path / ("Y" * room) / "a.mp4"  # The extra separator makes it one unit too long.
    with pytest.raises(OSError) as caught:
        snapshot.save_snapshot(frame, source, _MS)
    assert caught.value.errno == errno.ENAMETOOLONG
    assert caught.value.filename.endswith(_TAIL)
    assert not list(tmp_path.iterdir())


def test_real_png_shortens_a_long_stem_again_on_collision(tmp_path, frame):
    room = 258 - _units(tmp_path / ".mp4") if os.name == "nt" else 251
    stem = "🎥" * (room // (2 if os.name == "nt" else 4))
    source = tmp_path / (stem + ".mp4")
    source.write_bytes(b"video")
    first = snapshot.save_snapshot(frame, source, _MS)
    second = snapshot.save_snapshot(frame, source, _MS)
    assert first.name.endswith(_TAIL) and second.name.endswith("_frame_01-01-234_1.png")
    for path in (first, second):
        assert _units(path) <= 259 if os.name == "nt" else len(os.fsencode(path.name)) <= 255
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert QImage(str(path)) == frame
    assert source.read_bytes() == b"video"
    assert set(tmp_path.iterdir()) == {source, first, second}


def test_windows_rename_relinquishes_the_temporary_name(tmp_path, frame, monkeypatch):
    monkeypatch.setattr(snapshot, "_WINDOWS", True)
    rename = os.rename
    released = []

    def reuse_name(staged, target):
        rename(staged, target)
        staged.write_bytes(b"new owner")
        released.append(staged)

    monkeypatch.setattr(os, "rename", reuse_name)
    result = snapshot.save_snapshot(frame, tmp_path / "clip.mp4", _MS)
    assert QImage(str(result)) == frame
    assert released[0].read_bytes() == b"new owner"


@pytest.mark.parametrize("links", [True, False])
def test_posix_publish_keeps_occupied_files_and_directories(tmp_path, frame, monkeypatch, links):
    monkeypatch.setattr(snapshot, "_WINDOWS", False)
    source = tmp_path / "clip.mp4"
    folder = snapshot.snapshot_path(source, _MS)
    folder.mkdir()
    occupied = snapshot.snapshot_path(source, _MS, 1)
    occupied.write_bytes(b"another frame")

    def unsupported(*_):
        raise OSError(errno.ENOTSUP, "links unavailable")

    if not links:
        monkeypatch.setattr(os, "link", unsupported)
    result = snapshot.save_snapshot(frame, source, _MS)
    assert result == tmp_path / "clip_frame_01-01-234_2.png"
    assert folder.is_dir() and occupied.read_bytes() == b"another frame"
    assert QImage(str(result)) == frame
    assert set(tmp_path.iterdir()) == {folder, occupied, result}


@pytest.mark.parametrize("code", [errno.ENOSPC, errno.EACCES, errno.EEXIST])
def test_failed_publish_cleans_up_and_limits_retries(tmp_path, frame, monkeypatch, code):
    monkeypatch.setattr(snapshot, "_WINDOWS", False)
    monkeypatch.setattr(snapshot, "_MAX_ATTEMPTS", 3)
    tried = []

    def fail(staged, target):
        tried.append(target)
        assert staged.is_file()
        raise OSError(code, "cannot publish")

    monkeypatch.setattr(os, "link", fail)
    with pytest.raises(OSError) as caught:
        snapshot.save_snapshot(frame, tmp_path / "test.mp4", _MS)
    assert caught.value.errno == code
    assert caught.value.filename == str(tried[-1])
    assert len(tried) == (3 if code == errno.EEXIST else 1)
    assert not list(tmp_path.iterdir())


def test_encoder_claiming_success_without_output_is_rejected(tmp_path):
    with pytest.raises(OSError) as caught:
        snapshot.save_snapshot(SimpleNamespace(save=lambda *_: True), tmp_path / "a.mp4", _MS)
    assert caught.value.filename.endswith(_TAIL)
    assert not list(tmp_path.iterdir())
