"""What the time-lapse recorder captures, and when."""
from __future__ import annotations

from threading import Event

import numpy as np
import pytest

from Imervue.paint import timelapse_recorder as tr
from Imervue.paint.document import PaintDocument
from Imervue.paint.timelapse_recorder import TimelapseRecorder
from Imervue.paint.timelapse_store import TimelapseStore

_HEIGHT, _WIDTH = 200, 300


class _Pen:
    """A document painted by hand, with the travel and clock the recorder reads."""

    def __init__(self, folder) -> None:
        self.document = PaintDocument()
        self.document.load_image(np.full((_HEIGHT, _WIDTH, 4), 255, dtype=np.uint8))
        self.travel, self.now, self.told = 0.0, 0.0, 0
        self.store = TimelapseStore(str(folder))
        self.recorder = TimelapseRecorder(
            self.store, travel=lambda: self.travel, clock=lambda: self.now,
            on_change=self._tell)
        self.recorder.watch(self.document)

    def _tell(self) -> None:
        self.told += 1

    def dab(self, x: int, y: int, *, moved: float = 0.0, colour: int = 0) -> None:
        self.travel += moved
        self.document.active_layer().image[y:y + 4, x:x + 4, :3] = colour
        self.document.mark_composite_dirty((x, y, 4, 4))

    def entries(self) -> int:
        self.recorder.stop()
        return len(self.store.changes)

    def finished(self) -> np.ndarray:
        self.recorder.stop()
        return next(iter(self.store.replay([len(self.store.changes)])))


@pytest.fixture
def pen(tmp_path):
    return _Pen(tmp_path)


def test_a_recording_starts_with_the_canvas_as_it_is(pen):
    assert pen.entries() == 1
    assert pen.store.canvas_size == (_WIDTH, _HEIGHT)


def test_the_last_change_is_never_lost(pen):
    pen.dab(50, 50, moved=1)
    np.testing.assert_array_equal(pen.finished(), pen.document.composite()[..., :3])


def test_a_long_stroke_is_caught_on_its_way(pen):
    for step in range(20):
        pen.dab(10 + step * 12, 100, moved=30)
    assert pen.entries() >= 15


def test_many_tiny_strokes_share_entries(pen):
    for step in range(200):
        pen.dab(50 + step % 10, 50 + step // 40, colour=step % 250)
    assert pen.entries() < 60


def test_changes_far_apart_are_kept_apart(pen):
    pen.dab(5, 5)
    pen.dab(280, 180)
    assert pen.entries() == 3
    assert [change.corner for change in pen.store.changes[1:]] == [(5, 5), (280, 180)]


def test_the_length_of_the_stroke_goes_with_the_entry(pen):
    pen.dab(50, 50, moved=10)
    pen.dab(54, 50, moved=9)
    pen.recorder.stop()
    assert sum(change.length for change in pen.store.changes) == pytest.approx(19)


def test_a_whole_canvas_change_waits_for_the_timer(pen):
    """Its caller may be half-way through; and dragging a slider sends many."""
    pen.document.active_layer().image[..., :3] = 30
    pen.document.invalidate_composite()
    assert pen.recorder.pending and pen.told == 1
    assert pen.recorder.capture() is True
    assert not pen.recorder.pending
    assert (pen.finished() == 30).all()


def test_a_selection_or_layer_click_records_nothing(pen):
    pen.document.invalidate_composite()
    assert pen.entries() == 1


def test_pauses_are_left_out_of_the_time(pen):
    pen.now = 1.0
    pen.dab(10, 10)
    pen.now = 601.0                       # ten minutes away from the desk
    pen.dab(20, 10)
    assert pen.recorder.seconds == pytest.approx(1.0 + 2.0)


def test_manual_pause_excludes_intermediate_edits_time_and_pen_travel(pen):
    pen.now = 1
    pen.dab(20, 20, moved=15)
    pen.recorder.set_paused(True)
    pen.now = 301
    pen.dab(40, 20, colour=120, moved=700)
    pen.recorder.set_paused(True)
    assert pen.recorder.paused and not pen.recorder.pending
    assert not pen.recorder.capture()
    pen.dab(40, 20, colour=60, moved=300)
    pen.recorder.set_paused(False)
    pen.now += 0.5
    pen.recorder.set_paused(False)
    pen.dab(60, 20, moved=12)
    assert pen.entries() == 4
    assert [change.at for change in pen.store.changes] == pytest.approx([0, 1, 1, 1.5])
    assert [change.length for change in pen.store.changes] == pytest.approx([0, 15, 0, 12])
    before, resumed, after = (frame.copy() for frame in pen.store.replay([2, 3, 4]))
    assert before[20, 20, 0] == 0 and before[20, 40, 0] == 255
    assert resumed[20, 40, 0] == 60 and resumed[20, 60, 0] == 255
    np.testing.assert_array_equal(after, pen.document.composite()[..., :3])


def test_stop_while_paused_ends_on_the_last_active_stroke(pen, monkeypatch):
    monkeypatch.setattr(tr, "_MAX_BACKLOG_BYTES", 0)
    pen.dab(40, 40)
    expected = pen.document.composite()[..., :3].copy()
    pen.recorder.set_paused(True)
    pen.dab(80, 20)
    pen.document.invalidate_composite()
    np.testing.assert_array_equal(pen.finished(), expected)
    assert not pen.document._damage_watchers


def test_a_pause_without_edits_adds_no_frame(pen):
    pen.recorder.set_paused(True)
    pen.now += 60
    pen.recorder.set_paused(False)
    assert pen.entries() == 1 and pen.recorder.seconds == 0


def test_pausing_keeps_one_last_snapshot_without_waiting_for_a_slow_disk(pen, monkeypatch):
    pen.recorder._writer.submit(lambda: None).result()
    writing, release, timed_out = Event(), Event(), Event()
    append = pen.store.append

    def slow_append(*args, **kwargs):
        writing.set()
        if not release.wait(3):
            timed_out.set()
        return append(*args, **kwargs)

    monkeypatch.setattr(pen.store, "append", slow_append)
    monkeypatch.setattr(tr, "_MAX_BACKLOG_BYTES", 1)
    pen.dab(10, 10)
    assert pen.recorder.capture()
    try:
        assert writing.wait(3)
        for x in range(20, 220, 10):
            pen.recorder.set_paused(False)
            pen.now += 0.5
            pen.dab(x, 20, moved=10)
            pen.recorder.set_paused(True)
            assert not timed_out.is_set()
            assert pen.recorder.writing and not pen.recorder.pending
        expected = pen.document.composite()[..., :3].copy()
        pen.dab(250, 50)
    finally:
        release.set()
    np.testing.assert_array_equal(pen.finished(), expected)
    assert len(pen.store.changes) == 3 and not pen.recorder.writing
    assert pen.store.changes[-1].length == 200
    assert pen.store.changes[-1].at == 10


def test_a_new_document_is_captured_only_on_resume(pen):
    pen.recorder.set_paused(True)
    other = PaintDocument()
    other.load_image(np.full((80, 90, 4), 255, dtype=np.uint8))
    pen.recorder.watch(other)
    other.active_layer().image[..., :3] = 40
    other.invalidate_composite()
    assert not pen.recorder.pending
    pen.recorder.set_paused(False)
    assert (pen.finished() == 40).all() and len(pen.store.changes) == 2
    assert pen.store.canvas_size == (90, 80)


def test_every_entry_knows_when_it_was_painted(pen):
    for now, x in ((1.0, 10), (1.5, 150), (601.5, 280)):      # the last after ten minutes away
        pen.now = now
        pen.dab(x, 10, moved=130)
    pen.recorder.stop()
    assert [change.at for change in pen.store.changes] == pytest.approx([0.0, 1.0, 1.5, 3.5])


def test_an_entry_is_as_late_as_its_last_dab(pen):
    for now, x in ((0.2, 10), (0.4, 14), (0.9, 18)):
        pen.now = now
        pen.dab(x, 10)
    pen.now = 5.0                         # captured by the timer, long after the pen stopped
    pen.recorder.capture()
    pen.recorder.stop()
    assert pen.store.changes[-1].at == pytest.approx(0.9)


def test_clicks_after_the_last_stroke_are_no_painting_time(pen):
    pen.now = 1.0
    pen.dab(10, 10)
    pen.recorder.capture()
    pen.now = 2.5
    pen.document.invalidate_composite()   # a layer was clicked: nothing looks different
    pen.recorder.stop()
    assert pen.recorder.seconds == pytest.approx(2.5)
    assert pen.store.seconds == pytest.approx(1.0)


def test_the_time_goes_on_with_another_document(pen):
    pen.now = 1.0
    pen.dab(10, 10)
    pen.recorder.capture()
    other = PaintDocument()
    other.load_image(np.full((_HEIGHT, _WIDTH, 4), 50, dtype=np.uint8))
    pen.recorder.watch(other)
    pen.recorder.stop()
    assert [change.at for change in pen.store.changes] == pytest.approx([0.0, 1.0, 1.0])


def test_changes_gather_while_the_writer_is_behind(pen, monkeypatch):
    pen.recorder._writer.submit(lambda: None).result()
    monkeypatch.setattr(tr, "_MAX_BACKLOG_BYTES", 0)
    pen.recorder._backlog = 1             # noqa: SLF001 - as if a copy were waiting
    pen.dab(40, 40)
    assert pen.recorder.capture() is False and pen.recorder.pending
    pen.recorder._backlog = 0             # noqa: SLF001
    assert pen.recorder.capture() is True


def test_a_crop_records_the_new_canvas(pen):
    pen.document.load_image(np.full((80, 90, 4), 7, dtype=np.uint8))
    assert pen.finished().shape == (80, 90, 3)


def test_another_document_can_take_over(pen):
    other = PaintDocument()
    other.load_image(np.full((_HEIGHT, _WIDTH, 4), (99, 99, 99, 255), dtype=np.uint8))
    pen.recorder.watch(other)
    pen.dab(10, 10)                        # the first one is not followed any more
    assert not pen.recorder.pending
    assert (pen.finished() == 99).all()


def test_a_write_error_ends_the_recording_and_keeps_the_rest(pen, monkeypatch):
    def fail(*_args, **_kwargs):
        raise OSError("disk gone")

    pen.dab(10, 10)
    pen.recorder.capture()
    pen.recorder._writer.submit(lambda: None).result()      # noqa: SLF001 - written by now
    monkeypatch.setattr(pen.store, "append", fail)
    pen.dab(60, 60)
    pen.recorder.stop()
    assert pen.recorder.error == "disk gone"
    assert len(pen.store.changes) == 2


def test_nothing_follows_after_the_stop(pen):
    pen.recorder.stop()
    pen.dab(10, 10)
    assert not pen.recorder.pending and pen.document._damage_watchers == []   # noqa: SLF001
