"""The time-lapse recording on disk: what goes in comes back, and nothing is left behind."""
from __future__ import annotations

import os
import shutil
import time
from types import SimpleNamespace

import numpy as np
import pytest

from Imervue.paint import timelapse_store as ts
from Imervue.paint.timelapse_store import BrushMark, TimelapseStore

_SIZE = (40, 30)


def _canvas(value: int = 255, size: tuple[int, int] = _SIZE) -> np.ndarray:
    return np.full((size[1], size[0], 4), (value, value, value, 255), dtype=np.uint8)


def _patch(width: int, height: int, colour=(200, 0, 0, 255)) -> np.ndarray:
    return np.full((height, width, 4), colour, dtype=np.uint8)


@pytest.fixture
def store(tmp_path):
    return TimelapseStore(str(tmp_path))


def test_changes_are_laid_over_each_other(store):
    store.append(_canvas(), (0, 0), _SIZE)
    store.append(_patch(5, 4), (10, 6), _SIZE, length=12, brush=BrushMark(12, 8, 3))
    store.append(_patch(5, 4, (0, 0, 200, 255)), (12, 6), _SIZE, length=7)
    first, middle, last = (frame.copy() for frame in store.replay([1, 2, 3]))
    assert (first == 255).all()
    assert tuple(middle[7, 13]) == (200, 0, 0) and tuple(last[7, 13]) == (0, 0, 200)
    assert tuple(last[7, 11]) == (200, 0, 0)          # the first patch stays beside it
    assert [change.length for change in store.changes] == [0, 12, 7]
    assert store.changes[1].brush == BrushMark(12, 8, 3)


def test_only_the_pixels_that_differ_are_kept(store):
    store.append(_canvas(), (0, 0), _SIZE)
    whole = _canvas()
    whole[10:12, 20:23] = (0, 90, 0, 255)
    assert store.append(whole, (0, 0), _SIZE) is True
    assert store.changes[-1].corner == (20, 10)
    np.testing.assert_array_equal(next(iter(store.replay([2]))), whole[..., :3])


def test_failed_size_estimation_still_leaves_a_playable_recording(store, monkeypatch, caplog):
    def no_room(_image):
        raise MemoryError("JPEG allocation failed")

    store.append(_canvas(), (0, 0), _SIZE)
    default_detail = store.detail
    monkeypatch.setattr(ts, "picture_detail", no_room)
    store.finish()
    assert "JPEG allocation failed" in caplog.text
    assert store.detail == default_detail and (next(store.replay([1])) == 255).all()


def test_an_unchanged_canvas_adds_nothing(store):
    store.append(_canvas(), (0, 0), _SIZE)
    assert store.append(_canvas(), (0, 0), _SIZE, length=99) is False
    assert len(store.changes) == 1


def test_transparency_is_laid_on_white(store):
    store.append(np.zeros((30, 40, 4), dtype=np.uint8), (0, 0), _SIZE)
    store.append(_patch(1, 1, (0, 0, 0, 128)), (3, 3), _SIZE)
    frame = next(iter(store.replay([2])))
    assert tuple(frame[0, 0]) == (255, 255, 255)
    assert tuple(frame[3, 3]) == (127, 127, 127)


def test_a_new_canvas_size_starts_over(store):
    store.append(_canvas(), (0, 0), _SIZE)
    store.append(_canvas(10, (20, 50)), (0, 0), (20, 50))
    sizes = [frame.shape[:2] for frame in store.replay([1, 2])]
    assert sizes == [(30, 40), (50, 20)] and store.canvas_size == (20, 50)


def test_a_partial_patch_cannot_start_a_canvas(store):
    with pytest.raises(ValueError, match="whole canvas"):
        store.append(_patch(5, 5), (0, 0), _SIZE)
    assert store.canvas_size is None


def test_stopping_twice_at_the_same_entry_gives_the_same_picture(store):
    store.append(_canvas(), (0, 0), _SIZE)
    store.append(_patch(2, 2), (0, 0), _SIZE)
    a, b = (frame.copy() for frame in store.replay([2, 2]))
    np.testing.assert_array_equal(a, b)


def test_recording_stops_before_the_disk_is_full(store, monkeypatch):
    monkeypatch.setattr(shutil, "disk_usage",
                        lambda _path: SimpleNamespace(free=ts.MIN_FREE_BYTES - 1))
    with pytest.raises(OSError, match="almost full"):
        store.append(_canvas(), (0, 0), _SIZE)
    assert store.changes == []


@pytest.mark.parametrize(("free", "low"), [
    (ts.LOW_FREE_BYTES, False), (ts.LOW_FREE_BYTES - 1, True), (ts.MIN_FREE_BYTES, True)])
def test_a_disk_that_fills_up_is_noticed_before_recording_stops(store, monkeypatch, free, low):
    monkeypatch.setattr(shutil, "disk_usage", lambda _path: SimpleNamespace(free=free))
    assert store.append(_canvas(), (0, 0), _SIZE) is True
    assert store.low_on_space is low


def test_texture_has_more_detail_than_flat_colour(store):
    noise = np.random.default_rng(1).integers(0, 255, (300, 400, 3), dtype=np.uint8)
    flat = np.full((300, 400, 3), 90, dtype=np.uint8)
    assert ts.picture_detail(noise) > 10 * ts.picture_detail(flat) > 0
    store.append(_canvas(), (0, 0), _SIZE)
    store.finish()
    assert store.detail == ts.picture_detail(np.full((30, 40, 3), _canvas()[0, 0, 0], np.uint8))


def test_a_recording_of_nothing_can_be_finished(store):
    store.finish()
    assert store.detail > 0


def test_the_painting_time_is_that_of_the_last_change(store):
    assert store.seconds == 0.0
    store.append(_canvas(), (0, 0), _SIZE)
    store.append(_patch(5, 4), (10, 6), _SIZE, at=2.5)
    store.append(_patch(5, 4), (10, 6), _SIZE, at=9.0)          # changed nothing
    assert [change.at for change in store.changes] == [0.0, 2.5] and store.seconds == 2.5


def test_a_dropped_recording_is_deleted(store):
    store.retire()
    assert not store.folder.exists()


def test_a_dropped_recording_waits_for_its_reader(store):
    store.append(_canvas(), (0, 0), _SIZE)
    store.acquire()
    store.retire()
    assert next(iter(store.replay([1]))).shape == (30, 40, 3)
    store.release()
    assert not store.folder.exists()


def test_a_kept_recording_outlives_its_reader(store):
    store.acquire()
    store.release()
    assert store.folder.exists()


def test_only_old_leftovers_are_removed(tmp_path):
    old, new = TimelapseStore(str(tmp_path)), TimelapseStore(str(tmp_path))
    other = tmp_path / "somebody_elses"
    other.mkdir()
    long_ago = time.time() - 30 * 24 * 3600
    os.utime(old.folder / "changes.bin", (long_ago, long_ago))
    os.utime(other, (long_ago, long_ago))
    assert ts.remove_stale_recordings(str(tmp_path)) == 1
    assert not old.folder.exists() and new.folder.exists() and other.exists()
