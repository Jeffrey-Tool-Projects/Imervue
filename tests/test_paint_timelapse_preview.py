"""Preview a recording in the export window and leave it intact on close."""
from __future__ import annotations

from threading import Event

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractSlider

from Imervue.paint import timelapse_preview as tp
from Imervue.paint.timelapse_dialog import TimelapseDialog
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import TimelapseSettings


@pytest.fixture
def recording(tmp_path):
    store = TimelapseStore(str(tmp_path))
    canvas = np.full((30, 60, 4), 255, np.uint8)
    store.append(canvas, (0, 0), (60, 30))
    canvas[..., :3] = (20, 30, 40)
    store.append(canvas, (0, 0), (60, 30), length=1, at=12)
    store.finish()
    yield store
    if store.folder.exists():
        store.retire()


def _finish(dialog):
    worker = dialog._worker
    worker.requestInterruption()
    worker.wait()
    dialog.reject()


def test_play_pause_seek_and_replay(qapp, recording, pump_until):
    settings = TimelapseSettings(length_s=12, hold_s=4, fps=30)
    dialog = tp.TimelapsePreviewDialog(recording, settings)
    try:
        dialog.show()
        assert pump_until(dialog._timer.isActive)
        assert dialog.focusWidget() is dialog._seek
        assert "2×" in dialog._hint.text()
        assert pump_until(lambda: dialog._seek.value() > 0)
        QTest.mouseClick(dialog._play, Qt.MouseButton.LeftButton)
        assert not dialog._timer.isActive()
        dialog._seek.setValue(0)
        assert dialog._image.pixmap().toImage().pixelColor(0, 0).red() == 255
        QTest.keyClick(dialog.focusWidget(), Qt.Key.Key_Right)
        assert dialog._seek.value() == dialog._clip.positions[1]
        QTest.mouseClick(dialog._play, Qt.MouseButton.LeftButton)
        assert dialog.focusWidget() is dialog._seek
        dialog._seek.triggerAction(QAbstractSlider.SliderAction.SliderToMaximum)
        assert not dialog._timer.isActive()
        assert dialog._image.pixmap().toImage().pixelColor(0, 0).red() == 20
        assert "0:16.000" in dialog._position.text()
        dialog._play.click()
        assert dialog._timer.isActive() and dialog._seek.value() == 0
        QTest.keyClick(dialog.focusWidget(), Qt.Key.Key_Space)
        assert not dialog._timer.isActive()
    finally:
        _finish(dialog)
        dialog.deleteLater()


def test_playback_stops_on_the_last_picture_and_keeps_the_recording(qapp, recording, pump_until):
    settings = TimelapseSettings(length_s=1, hold_s=0, fps=24)
    dialog = tp.TimelapsePreviewDialog(recording, settings)
    try:
        assert pump_until(lambda: dialog._seek.value() == settings.frames)
        assert not dialog._timer.isActive() and "1×" in dialog._hint.text()
        assert dialog._image.pixmap().toImage().pixelColor(0, 0).red() == 20
        assert dialog._position.text() == "0:01.000 / 0:01.000"
    finally:
        _finish(dialog)
        dialog.deleteLater()
    assert recording.folder.exists()


def test_arrow_keys_visit_each_sample_once_even_when_the_spacing_varies(
        qapp, recording, pump_until):
    dialog = tp.TimelapsePreviewDialog(recording, TimelapseSettings(length_s=17, fps=30))
    try:
        assert pump_until(dialog._timer.isActive)
        dialog._seek.setValue(0)
        for position in dialog._clip.positions[1:]:
            QTest.keyClick(dialog._seek, Qt.Key.Key_Right)
            assert dialog._seek.value() == position
        assert not dialog._timer.isActive()
        for position in reversed(dialog._clip.positions[:-1]):
            QTest.keyClick(dialog._seek, Qt.Key.Key_Left)
            assert dialog._seek.value() == position
    finally:
        _finish(dialog)
        dialog.deleteLater()


@pytest.mark.parametrize("error", [OSError("recording unavailable"), RuntimeError("decoder failed")])
def test_load_failure_leaves_a_closeable_preview(
        qapp, recording, pump_until, monkeypatch, caplog, error):
    def fail(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(tp, "make_preview", fail)
    dialog = tp.TimelapsePreviewDialog(recording, TimelapseSettings())
    try:
        assert pump_until(lambda: dialog._image.text() == "No preview")
        assert any(record.exc_info and record.exc_info[1] is error for record in caplog.records)
        assert not dialog._timer.isActive() and not dialog._play.isEnabled()
        assert not dialog._seek.isEnabled()
    finally:
        _finish(dialog)
        dialog.deleteLater()
    recording.retire()
    assert not recording.folder.exists()


def test_close_cancels_the_reader_and_keeps_the_files_until_it_exits(
        qapp, recording, pump_until, monkeypatch):
    started, release = Event(), Event()
    make = tp.make_preview

    def stalled(*args, **kwargs):
        kwargs["progress"](7, 61)
        started.set()
        release.wait(5)
        return make(*args, **kwargs)

    monkeypatch.setattr(tp, "make_preview", stalled)
    dialog = tp.TimelapsePreviewDialog(recording, TimelapseSettings())
    closed = []
    dialog.finished.connect(closed.append)
    worker = dialog._worker
    try:
        dialog.show()
        assert pump_until(started.is_set)
        assert pump_until(lambda: "7 / 61" in dialog._image.text())
        recording.retire()
        dialog.reject()
        assert worker.isInterruptionRequested() and recording.folder.exists()
        assert not closed
    finally:
        release.set()
        worker.wait()
        assert pump_until(lambda: bool(closed))
        dialog.deleteLater()
    assert not recording.folder.exists() and len(closed) == 1


def test_a_preview_keeps_its_recording_even_before_the_reader_starts(qapp, recording, monkeypatch):
    monkeypatch.setattr(tp._PreviewWorker, "start", lambda self: None)
    dialog = tp.TimelapsePreviewDialog(recording, TimelapseSettings())
    try:
        recording.retire()
        assert recording.folder.exists()
        dialog._worker.run()
        assert dialog._worker.clip is not None and not recording.folder.exists()
    finally:
        dialog.reject()
        dialog.deleteLater()


def test_opening_a_preview_uses_unsaved_settings_and_does_not_export(
        qapp, recording, monkeypatch, pump_until):
    seen = []

    def preview(dialog):
        try:
            assert pump_until(lambda: dialog._play.isEnabled())
            seen.append(dialog._settings)
        finally:
            _finish(dialog)

    monkeypatch.setattr(tp.TimelapsePreviewDialog, "exec", preview)
    export = TimelapseDialog(recording, TimelapseSettings())
    try:
        export._brush.setChecked(True)
        export._length.setValue(17)
        export._pace.setCurrentIndex(1)
        export._preview.click()
        assert seen == [export.settings()] and seen[0].show_brush
        assert seen[0].length_s == 17 and seen[0].pace == "painted"
        assert export.result() == 0 and recording.folder.exists()
    finally:
        export.deleteLater()
