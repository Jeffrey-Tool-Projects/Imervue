"""Writing a recorded time-lapse with the real ffmpeg, and what happens when it cannot."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import Qt

from Imervue.image.video_frames import FrameReader
from Imervue.paint import timelapse_export as te
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import TimelapseSettings
from Imervue.video_edit.workers import CANCELLED, NO_FFMPEG

_SIZE = (64, 48)
_SHORT = TimelapseSettings(length_s=1, hold_s=0.5, fps=24, side=0)


@pytest.fixture
def store(tmp_path):
    recording = TimelapseStore(str(tmp_path))
    recording.append(np.full((48, 64, 4), 255, dtype=np.uint8), (0, 0), _SIZE)
    for step in range(8):
        recording.append(np.full((48, 8, 4), (0, 0, 200, 255), dtype=np.uint8), (step * 8, 0),
                         _SIZE, length=8)
    return recording


@pytest.fixture
def folder(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    return out


def _first_and_last(path: str, count: int) -> tuple[np.ndarray, np.ndarray]:
    if path.endswith(".gif"):
        with Image.open(path) as animation:
            first = np.asarray(animation.convert("RGB"))
            animation.seek(animation.n_frames - 1)
            return first, np.asarray(animation.convert("RGB"))
    with FrameReader(path) as reader:
        return reader.frame(0), reader.frame(count - 1)


def _run(store, output, settings=_SHORT):
    worker = te.TimelapseExportWorker(store, str(output), settings)
    done: list = []
    worker.done.connect(lambda *args: done.append(args), Qt.ConnectionType.DirectConnection)
    worker.run()
    return worker, done


@pytest.mark.parametrize(("fmt", "fps"), [("mp4", 24), ("webm", 24), ("gif", 10)])
def test_the_video_can_be_played_and_ends_with_the_picture(qapp, store, folder, fmt, fps):
    output = folder / f"drawing.{fmt}"
    settings = TimelapseSettings(fmt=fmt, fps=fps, length_s=1, hold_s=0.5, side=0)
    worker, done = _run(store, output, settings)
    assert done == [(True, str(output))]
    assert [path.name for path in folder.iterdir()] == [output.name]
    first, last = _first_and_last(str(output), settings.frames)
    assert first.shape[:2] == (48, 64)
    assert first[..., 0].mean() > 200 and last[..., 0].mean() < 30      # white, then blue
    assert worker.job_state.snapshot().status == "succeeded"


def test_a_place_that_cannot_be_written_is_reported(qapp, store, tmp_path):
    _worker, done = _run(store, tmp_path / "missing" / "drawing.mp4")
    ok, message = done[0]
    assert ok is False and message
    assert store.folder.exists()                          # it can be exported elsewhere


def test_cancelling_leaves_nothing(qapp, store, folder):
    worker = te.TimelapseExportWorker(store, str(folder / "drawing.mp4"), _SHORT)
    done: list = []
    worker.done.connect(lambda *args: done.append(args), Qt.ConnectionType.DirectConnection)
    worker.job_state.request_cancel()                     # what Background Jobs does
    worker.run()
    assert done == [(False, CANCELLED)] and list(folder.iterdir()) == []


def test_without_ffmpeg(qapp, store, folder, monkeypatch):
    monkeypatch.setattr(te, "find_ffmpeg", lambda: None)
    assert _run(store, folder / "drawing.mp4")[1] == [(False, NO_FFMPEG)]


def test_a_recording_that_cannot_be_read_is_no_success(qapp, store, folder):
    (store.folder / "changes.bin").unlink()
    _worker, done = _run(store, folder / "drawing.mp4")
    assert done[0][0] is False and list(folder.iterdir()) == []


def test_a_recording_dropped_during_the_export_goes_afterwards(qapp, store, folder):
    worker = te.TimelapseExportWorker(store, str(folder / "drawing.mp4"), _SHORT)
    store.retire()
    assert store.folder.exists() and worker.reads(store)
    worker.run()
    assert (folder / "drawing.mp4").exists() and not store.folder.exists()
