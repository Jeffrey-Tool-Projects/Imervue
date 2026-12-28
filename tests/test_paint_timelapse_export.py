"""Writing a recorded time-lapse with the real ffmpeg, and what happens when it cannot."""
from __future__ import annotations

import os

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import Qt

from Imervue.image.video_frames import FrameReader
from Imervue.paint import timelapse_export as te
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import TimelapseSettings, estimated_bytes
from Imervue.video_edit.file_state import file_state
from Imervue.video_edit.workers import CANCELLED, NO_FFMPEG, TARGET_CHANGED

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


def test_estimate_tracks_the_cost_of_holding_a_gif_frame(qapp, store, folder):
    output = folder / "drawing.gif"
    estimates, sizes = [], []
    for hold in (0, 30):
        settings = TimelapseSettings(fmt="gif", fps=10, length_s=1, hold_s=hold)
        assert _run(store, output, settings)[1] == [(True, str(output))]
        with Image.open(output) as gif:
            assert gif.n_frames == settings.frames
        estimates.append(estimated_bytes(store, settings))
        sizes.append(output.stat().st_size)
    assert sizes[1] > sizes[0]
    assert estimates[1] - estimates[0] == pytest.approx(sizes[1] - sizes[0], rel=0.25)


def test_cancelling_leaves_nothing(qapp, store, folder):
    worker = te.TimelapseExportWorker(store, str(folder / "drawing.mp4"), _SHORT)
    done: list = []
    worker.done.connect(lambda *args: done.append(args), Qt.ConnectionType.DirectConnection)
    worker.job_state.request_cancel()                     # what Background Jobs does
    worker.run()
    assert done == [(False, CANCELLED)] and list(folder.iterdir()) == []


def test_a_new_destination_during_export_preserves_the_recording_for_retry(qapp, store, folder):
    output = folder / "drawing.mp4"
    worker = te.TimelapseExportWorker(store, str(output), _SHORT)
    done = []
    worker.done.connect(lambda *args: done.append(args), Qt.ConnectionType.DirectConnection)
    worker.progress.connect(lambda percent: output.write_bytes(b"other") if percent == 100 else None)
    worker.run()
    assert output.read_bytes() == b"other" and list(folder.iterdir()) == [output]
    assert done == [(False, TARGET_CHANGED)] and worker.job_state.snapshot().status == "failed"
    retry = folder / "retry.mp4"
    assert _run(store, retry)[1] == [(True, str(retry))]
    assert retry.stat().st_size > 0


def test_checking_a_confirmed_destination_again_can_fail_and_releases_the_recording(
        qapp, store, folder, monkeypatch):
    target = folder / "drawing.mp4"
    target.write_bytes(b"original")
    worker = te.TimelapseExportWorker(store, str(target), _SHORT, expected=file_state(target))
    stat = os.stat

    def locked(path, **kwargs):
        if path == str(target):
            raise PermissionError("locked")
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", locked)
    monkeypatch.setattr(worker, "_encode", lambda _partial: pytest.fail("target inaccessible"))
    store.retire()
    worker.run()
    assert worker.job_state.snapshot().status == "failed"
    assert not store.folder.exists() and target.read_bytes() == b"original"


@pytest.mark.parametrize("fmt", ["mp4", "gif"])
def test_cancel_during_replay_stops_before_the_next_patch(qapp, store, folder, monkeypatch, fmt):
    target = folder / f"old.{fmt}"
    target.write_bytes(b"original")
    settings = TimelapseSettings(fmt=fmt, length_s=1, fps=2, hold_s=0)
    worker = te.TimelapseExportWorker(store, str(target), settings)
    done, decoded = [], []
    worker.done.connect(lambda *args: done.append(args), Qt.ConnectionType.DirectConnection)
    lay = store._lay

    def cancel_after_two(log, change, canvas):
        result = lay(log, change, canvas)
        decoded.append(change)
        if len(decoded) == 2:
            worker.job_state.request_cancel()
        return result

    monkeypatch.setattr(store, "_lay", cancel_after_two)
    worker.run()
    assert done == [(False, CANCELLED)]
    assert len(decoded) == 2
    assert list(folder.iterdir()) == [target] and target.read_bytes() == b"original"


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


# --- room on the disk ---------------------------------------------------------------

@pytest.fixture
def growing(qapp, store, folder, monkeypatch):
    """An export whose file has 1000 bytes so far, and what it said about the room."""
    monkeypatch.setattr(te, "_LOOK_EVERY_S", 0.0)
    worker = te.TimelapseExportWorker(store, str(folder / "drawing.mp4"), _SHORT)
    partial = folder / "drawing.part"
    partial.write_bytes(bytes(1000))
    said: list = []
    worker.low_space.connect(lambda *sizes: said.append(sizes), Qt.ConnectionType.DirectConnection)
    return worker, str(partial), said


def _free(monkeypatch, value) -> None:
    monkeypatch.setattr(te, "free_bytes", lambda _folder: value)


@pytest.mark.parametrize("free", [None, 3000, 10**12])
def test_enough_room_says_nothing(growing, monkeypatch, free):
    worker, partial, said = growing
    _free(monkeypatch, free)
    assert worker._room_for_rest(partial, 0.25) is True and said == []


def test_a_disk_too_small_for_the_rest_is_told_once(growing, monkeypatch):
    worker, partial, said = growing
    monkeypatch.setattr(te, "_HOPELESS_BYTES", 100)
    _free(monkeypatch, 2999)
    assert worker._room_for_rest(partial, 0.25) and worker._room_for_rest(partial, 0.25)
    assert said == [(3000, 2999)]


def test_a_disk_all_but_full_ends_the_export(growing, monkeypatch):
    worker, partial, said = growing
    _free(monkeypatch, 2999)                      # less than the last reserve as well
    assert worker._room_for_rest(partial, 0.25) is False and len(said) == 1


def test_the_first_moments_and_a_missing_file_tell_nothing(growing, monkeypatch, folder):
    worker, partial, said = growing
    _free(monkeypatch, 0)
    assert worker._room_for_rest(partial, 0.01) is True
    assert worker._room_for_rest(str(folder / "none.part"), 0.5) is True and said == []


def test_the_disk_is_looked_at_now_and_then(growing, monkeypatch):
    worker, partial, _said = growing
    monkeypatch.setattr(te, "_LOOK_EVERY_S", 60.0)
    looks: list = []
    monkeypatch.setattr(te, "free_bytes", lambda place: looks.append(place))
    for _frame in range(5):
        worker._room_for_rest(partial, 0.5)
    assert len(looks) == 1


def test_an_export_without_room_leaves_nothing_behind(qapp, store, folder, monkeypatch):
    monkeypatch.setattr(te.TimelapseExportWorker, "_room_for_rest", lambda *_args: False)
    _worker, done = _run(store, folder / "drawing.mp4")
    assert done == [(False, te.DISK_FULL)] and list(folder.iterdir()) == []


@pytest.mark.parametrize(("error", "message"), [
    ("av_interleaved_write_frame(): No space left on device", te.DISK_FULL),
    ("Invalid argument", "Invalid argument")])
def test_a_write_that_found_no_room_is_named(qapp, store, folder, monkeypatch, error, message):
    monkeypatch.setattr(te.TimelapseExportWorker, "_run_ffmpeg", lambda *_args, **_options: error)
    assert _run(store, folder / "drawing.mp4")[1] == [(False, message)]
