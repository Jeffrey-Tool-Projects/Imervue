"""File > Time-lapse: recording, stopping, keeping and dropping, on a stand-in workspace."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMainWindow, QMenu, QTabWidget, QWidget

from Imervue.gui import background_jobs
from Imervue.paint import timelapse_controller as tc
from Imervue.paint.document import PaintDocument
from Imervue.paint.timelapse_export import DISK_FULL
from Imervue.paint.timelapse_store import DISK_ALMOST_FULL, TimelapseStore
from Imervue.paint.timelapse_video import TimelapseSettings
from Imervue.user_settings.user_setting_dict import user_setting_dict
from Imervue.video_edit.workers import CANCELLED, NO_FFMPEG, TARGET_CHANGED, TARGET_LOCKED

_SHORT = TimelapseSettings(length_s=1, hold_s=0, fps=24, side=0)


class _Canvas(QWidget):
    image_loaded = Signal(int, int)

    def __init__(self) -> None:
        super().__init__()
        self._document = PaintDocument()
        self._document.load_image(np.full((60, 80, 4), 255, dtype=np.uint8))

    def document(self) -> PaintDocument:
        return self._document

    def open_picture(self, value: int) -> None:
        self._document = PaintDocument()
        self._document.load_image(np.full((60, 80, 4), (value, value, value, 255), np.uint8))
        self.image_loaded.emit(80, 60)

    def paint(self, x: int = 10) -> None:
        self._document.active_layer().image[10:20, x:x + 10, :3] = 0
        self._document.mark_composite_dirty((x, 10, 10, 10))


class _Toasts(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.shown: list[tuple[str, str]] = []
        for level in ("info", "success", "warning", "error"):
            setattr(self, level, lambda text, action=None, at=level: self.shown.append((at, text)))


class _Workspace(QMainWindow):
    """What the controller asks of the Paint workspace, without the OpenGL canvas."""

    def __init__(self) -> None:
        super().__init__()
        self._tabs = QTabWidget()
        self.setCentralWidget(self._tabs)
        self._tabs.addTab(_Canvas(), "Sketch *")
        self._tabs.addTab(_Canvas(), "Notes")
        self._file_menu = QMenu("File", self)
        self._file_menu.addAction("Before")
        self._file_menu_bridge = SimpleNamespace(_recent_menu=self._file_menu.addMenu("Recent"))
        self._dispatcher = SimpleNamespace(pointer_travel=0.0, pointer_at=(15.0, 15.0))
        self._state = SimpleNamespace(tool="brush", brush=SimpleNamespace(size=12))
        self.toast = _Toasts()

    def canvas(self) -> _Canvas:
        return self._tabs.currentWidget()

    def state(self):
        return self._state


@pytest.fixture
def folder(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    return out


@pytest.fixture
def workspace(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(tc, "TimelapseStore", lambda: TimelapseStore(str(tmp_path)))
    monkeypatch.setattr(tc, "remove_stale_recordings", lambda: 0)
    monkeypatch.setattr(tc, "find_ffmpeg", lambda: "ff")
    user_setting_dict.pop(tc.SETTING_KEY, None)
    window = _Workspace()
    yield window
    window.close()
    window.deleteLater()


@pytest.fixture
def timelapse(workspace, monkeypatch):
    made = tc.TimelapseController(workspace)
    monkeypatch.setattr(made, "_ask_settings", lambda: None)      # the dialog is cancelled
    yield made
    made.drop()


def _record_something(timelapse, workspace) -> None:
    assert timelapse.start()
    workspace.canvas().paint()


def _answer(monkeypatch, timelapse, may_lose: bool) -> list[str]:
    asked: list[str] = []
    monkeypatch.setattr(timelapse, "_may_lose", lambda text: asked.append(text) or may_lose)
    return asked


# --- the menu ----------------------------------------------------------------------

def test_the_menu_sits_before_recent(workspace, timelapse):
    names = [action.text() for action in workspace._file_menu.actions()]
    assert names == ["Before", "Time-lapse", "Recent"]


def test_only_recording_is_offered_at_first(timelapse):
    assert timelapse._record.isEnabled() and not timelapse._record.isChecked()
    assert not timelapse._export.isEnabled() and not timelapse._discard.isEnabled()
    assert timelapse._chip.isHidden()


def test_pause_menu_tracks_the_recorded_tab_and_stops_without_resuming(workspace, timelapse):
    assert not timelapse._pause.isEnabled()
    _record_something(timelapse, workspace)
    canvas = workspace.canvas()
    expected = canvas.document().composite()[..., :3].copy()
    timelapse._pause.trigger()
    assert timelapse.recording and timelapse.unsaved and timelapse.paused
    assert "Resume" in timelapse._pause.text() and "Paused" in timelapse._chip.text()
    workspace._tabs.setCurrentIndex(1)
    assert "Sketch" in timelapse._chip.text()
    canvas.open_picture(10)
    timelapse._chip.click()
    assert not timelapse.paused and not timelapse.recording
    assert not timelapse._pause.isEnabled() and timelapse._export.isEnabled()
    np.testing.assert_array_equal(next(timelapse.store.replay([2])), expected)


def test_resume_records_the_current_canvas_and_later_strokes(workspace, timelapse):
    _record_something(timelapse, workspace)
    timelapse._pause.trigger()
    workspace.canvas().paint(30)
    timelapse._pause.trigger()
    assert not timelapse.paused and "Recording" in timelapse._chip.text()
    workspace.canvas().paint(50)
    timelapse.stop()
    store = timelapse.store
    assert len(store.changes) == 4
    np.testing.assert_array_equal(next(store.replay([4])),
                                  workspace.canvas().document().composite()[..., :3])


def test_initial_disk_failure_is_reported_even_before_the_first_stroke(
        timelapse, workspace, monkeypatch, pump_until):
    def fail(*_args, **_kwargs):
        raise OSError(DISK_ALMOST_FULL)

    monkeypatch.setattr(TimelapseStore, "append", fail)
    assert timelapse.start()
    assert pump_until(lambda: not timelapse.recording)
    assert timelapse.store is None and workspace.toast.shown[-1][0] == "error"


def test_the_menu_entry_starts_and_stops(workspace, timelapse):
    timelapse._record.trigger()
    assert timelapse.recording and timelapse._record.isChecked()
    assert not timelapse._chip.isHidden()
    workspace.canvas().paint()
    timelapse._record.trigger()
    assert not timelapse.recording and not timelapse._record.isChecked()
    assert timelapse._export.isEnabled() and timelapse._chip.isHidden()


# --- recording ---------------------------------------------------------------------

def test_what_the_pen_left_is_captured_soon(workspace, timelapse, pump_until):
    _record_something(timelapse, workspace)
    assert timelapse._recorder.pending
    assert pump_until(lambda: not timelapse._recorder.pending)


def test_painting_on_another_tab_is_not_recorded(workspace, timelapse):
    _record_something(timelapse, workspace)
    timelapse._recorder.capture()
    workspace._tabs.setCurrentIndex(1)
    assert "Sketch" in timelapse._chip.text() and "*" not in timelapse._chip.text()
    workspace.canvas().paint(40)
    assert not timelapse._recorder.pending
    workspace._tabs.setCurrentIndex(0)
    assert "Sketch" not in timelapse._chip.text()


def test_another_picture_on_the_canvas_is_followed(workspace, timelapse):
    _record_something(timelapse, workspace)
    workspace.canvas().open_picture(120)
    timelapse.stop()
    store = timelapse.store
    assert (next(iter(store.replay([len(store.changes)]))) == 120).all()


def test_closing_the_tab_keeps_the_recording(workspace, timelapse):
    canvas = workspace.canvas()
    _record_something(timelapse, workspace)
    timelapse.canvas_closing(workspace._tabs.widget(1))
    assert timelapse.recording                                    # another tab went
    timelapse.canvas_closing(canvas)
    assert not timelapse.recording and timelapse.store is not None
    assert workspace.toast.shown[-1][0] == "info"


def test_a_recording_of_nothing_is_not_kept(workspace, timelapse):
    timelapse.start()
    folder = timelapse._recorder.store.folder
    assert timelapse.stop() is False
    assert timelapse.store is None and not folder.exists()
    assert "Nothing was painted" in workspace.toast.shown[-1][1]


def test_a_full_disk_ends_the_recording_and_says_so(workspace, timelapse):
    _record_something(timelapse, workspace)
    timelapse._recorder.capture()
    timelapse._recorder._writer.submit(lambda: None).result()      # written by now
    timelapse._recorder.error = DISK_ALMOST_FULL
    timelapse._capture_rest()
    assert not timelapse.recording and timelapse.store is not None
    level, text = workspace.toast.shown[-1]
    assert level == "error" and "almost full" in text


def test_a_disk_filling_up_is_told_once_for_each_recording(workspace, timelapse, monkeypatch):
    monkeypatch.setattr(tc, "free_bytes", lambda _folder: 1536 * 1024**2)
    for _recording in range(2):
        _record_something(timelapse, workspace)
        timelapse._recorder.store.low_on_space = True
        timelapse._capture_rest()
        timelapse._capture_rest()
        warnings = [text for level, text in workspace.toast.shown if level == "warning"]
        assert len(warnings) == 1 and "1.5 GB" in warnings[0] and "512.0 MB" in warnings[0]
        assert timelapse.recording
        timelapse.drop()
        workspace.toast.shown.clear()


def test_a_disk_that_cannot_be_asked_is_not_talked_about(workspace, timelapse, monkeypatch):
    monkeypatch.setattr(tc, "free_bytes", lambda _folder: None)
    _record_something(timelapse, workspace)
    timelapse._recorder.store.low_on_space = True
    timelapse._capture_rest()
    assert workspace.toast.shown == []


def test_a_recording_that_cannot_start(workspace, timelapse, monkeypatch):
    def refuse():
        raise OSError("no room")

    monkeypatch.setattr(tc, "TimelapseStore", refuse)
    timelapse._record.trigger()
    assert not timelapse.recording and not timelapse._record.isChecked()
    assert "no room" in workspace.toast.shown[-1][1]


def test_the_brush_mark_follows_the_tool(workspace, timelapse):
    mark = timelapse._brush_mark()
    assert (mark.x, mark.y, mark.radius) == (15, 15, 6)
    workspace._state.tool = "fill"
    assert timelapse._brush_mark().radius == 0
    workspace._dispatcher.pointer_at = None
    assert timelapse._brush_mark() is None


# --- losing a recording ------------------------------------------------------------

def test_a_second_recording_asks_before_replacing_the_first(workspace, timelapse, monkeypatch):
    _record_something(timelapse, workspace)
    timelapse.stop()
    first = timelapse.store
    asked = _answer(monkeypatch, timelapse, False)
    assert timelapse.start() is False and timelapse.store is first and len(asked) == 1
    _answer(monkeypatch, timelapse, True)
    assert timelapse.start() is True
    assert not first.folder.exists()


def test_closing_asks_only_when_something_would_be_lost(workspace, timelapse, monkeypatch):
    asked = _answer(monkeypatch, timelapse, False)
    assert timelapse.confirm_close() is True and asked == []
    _record_something(timelapse, workspace)
    assert timelapse.confirm_close() is False and len(asked) == 1
    timelapse.stop()
    timelapse._exported = True
    assert timelapse.confirm_close() is True and len(asked) == 1


def test_discarding_deletes_the_files(workspace, timelapse, monkeypatch):
    _record_something(timelapse, workspace)
    folder = timelapse._recorder.store.folder
    _answer(monkeypatch, timelapse, False)
    assert timelapse.discard() is False and timelapse.recording
    _answer(monkeypatch, timelapse, True)
    assert timelapse.discard() is True
    assert not timelapse.recording and not folder.exists()


@pytest.mark.parametrize(("button", "goes"), [
    ("Discard Recording", True), ("Export Time-lapse…", False), ("Cancel", False)])
def test_the_question_offers_the_export(workspace, timelapse, monkeypatch, button, goes):
    _record_something(timelapse, workspace)
    exports: list[bool] = []
    monkeypatch.setattr(timelapse, "export", lambda: exports.append(True) or False)

    def press(box):
        next(b for b in box.buttons() if b.text().replace("&", "") == button).click()

    monkeypatch.setattr(tc.QMessageBox, "exec", press)
    assert timelapse._may_lose("text") is goes
    assert exports == ([True] if button.startswith("Export") else [])


# --- exporting ---------------------------------------------------------------------

@pytest.fixture
def stopped(workspace, timelapse):
    _record_something(timelapse, workspace)
    timelapse.stop()
    workspace.toast.shown.clear()
    return timelapse


def test_the_export_runs_in_the_background(workspace, stopped, folder, monkeypatch, pump_until):
    added: list[str] = []
    monkeypatch.setattr(background_jobs, "job_registry", lambda: SimpleNamespace(
        add=lambda _worker, title, owned: added.append(title)))
    output = folder / "drawing.mp4"
    assert stopped.export_to(str(output), _SHORT)
    worker = stopped._worker
    try:
        assert not stopped._export.isEnabled() and not stopped._chip.isHidden()
        assert stopped.export_to(str(output), _SHORT) is False     # one at a time
        assert pump_until(lambda: not stopped.exporting, timeout=60)
    finally:
        worker.wait()
    assert output.stat().st_size > 0 and added == ["Export time-lapse: drawing.mp4"]
    assert workspace.toast.shown == [("success", "Video exported: drawing.mp4")]
    assert not stopped.unsaved and stopped._export.isEnabled()     # again, in another size


@pytest.fixture
def queued_export(stopped, folder, monkeypatch):
    jobs = []
    monkeypatch.setattr(background_jobs, "job_registry", lambda: SimpleNamespace(
        add=lambda worker, _title, owned: jobs.append(worker)))
    monkeypatch.setattr(tc.TimelapseExportWorker, "start", lambda self: None)
    monkeypatch.setattr(stopped, "_ask_settings", lambda: _SHORT)
    monkeypatch.setattr(stopped, "_ask_output", lambda _settings: str(folder / "drawing.mp4"))
    yield jobs
    if stopped.exporting:
        stopped._worker.abort()
        stopped._worker.run()


@pytest.mark.parametrize("when", ["low_space", "before_run"])
def test_another_writer_after_choosing_a_name_keeps_their_video(
        workspace, stopped, queued_export, folder, monkeypatch, when):
    target = folder / "drawing.mp4"
    encoded = []

    def encode(worker, partial):
        encoded.append(partial)
        Path(partial).write_bytes(b"export")

    def proceed(_needed, _free):
        target.write_bytes(b"another video")
        return True

    monkeypatch.setattr(tc.TimelapseExportWorker, "_encode", encode)
    if when == "low_space":
        monkeypatch.setattr(tc, "free_bytes", lambda _folder: 0)
        monkeypatch.setattr(stopped, "_try_anyway", proceed)
        assert stopped.export()
    else:
        target.write_bytes(b"old")
        assert stopped.export_to(str(target), _SHORT)
        target.write_bytes(b"another video")
    worker, = queued_export
    worker.run()
    assert target.read_bytes() == b"another video" and not encoded
    assert worker.job_state.snapshot().items[0].error == TARGET_CHANGED
    assert stopped.unsaved and not stopped.exporting
    assert "destination changed" in workspace.toast.shown[-1][1]
    recording = stopped.store.folder
    stopped.drop()
    assert not recording.exists()


@pytest.mark.parametrize("error", [PermissionError("locked"), OSError("unreadable")])
def test_inaccessible_destination_keeps_the_recording_without_a_job(
        workspace, stopped, queued_export, folder, monkeypatch, error):
    target = str(folder / "drawing.mp4")
    stat = os.stat

    def deny(path, **kwargs):
        if path == target:
            raise error
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", deny)
    monkeypatch.setattr(stopped, "_has_room", lambda *_args: pytest.fail("target inaccessible"))
    assert not stopped.export()
    assert not queued_export and stopped.unsaved and not stopped.exporting
    level, text = workspace.toast.shown[-1]
    assert level == "error" and ("another program" if isinstance(error, PermissionError)
                                 else "unreadable") in text
    recording = stopped.store.folder
    stopped.drop()
    assert not recording.exists()


def test_a_recording_dropped_during_the_space_prompt_is_never_queued(
        stopped, queued_export, monkeypatch):
    recording = stopped.store.folder

    def proceed(_needed, _free):
        stopped.drop()
        return True

    monkeypatch.setattr(tc, "free_bytes", lambda _folder: 0)
    monkeypatch.setattr(stopped, "_try_anyway", proceed)
    assert not stopped.export()
    assert not queued_export and not recording.exists()


@pytest.mark.parametrize(("message", "level", "words"), [
    (CANCELLED, "info", "cancelled"), (TARGET_LOCKED, "error", "another program"),
    (TARGET_CHANGED, "error", "The destination changed during export. Choose another name"),
    (DISK_FULL, "error", "another disk"), ("Permission denied", "error", "Permission denied")])
def test_an_export_that_failed_keeps_the_recording(workspace, stopped, message, level, words):
    stopped._worker = SimpleNamespace(reads=lambda _store: True)
    stopped._on_exported(False, message)
    assert stopped.unsaved and not stopped.exporting
    assert workspace.toast.shown[-1][0] == level and words in workspace.toast.shown[-1][1]


@pytest.fixture
def chosen(queued_export, monkeypatch):
    """The settings and the place are chosen; what is exported then, and the questions asked."""
    monkeypatch.setattr(tc, "estimated_bytes", lambda _store, _settings: 2 * 1024**3)
    return SimpleNamespace(exported=queued_export, asked=[])


@pytest.mark.parametrize("free", [None, 3 * 1024**3])
def test_an_export_that_fits_asks_nothing(stopped, chosen, monkeypatch, free):
    monkeypatch.setattr(tc, "free_bytes", lambda _folder: free)
    monkeypatch.setattr(tc.QMessageBox, "exec", lambda _box: chosen.asked.append(True))
    assert stopped.export() is True
    assert len(chosen.exported) == 1 and chosen.asked == []


@pytest.mark.parametrize(("button", "goes"), [("Export Anyway", True), ("Cancel", False)])
def test_an_export_that_may_not_fit_asks_first(
        workspace, stopped, chosen, monkeypatch, button, goes):
    def press(box):
        chosen.asked.append(box.text())
        next(b for b in box.buttons() if b.text().replace("&", "") == button).click()

    monkeypatch.setattr(tc, "free_bytes", lambda _folder: 3 * 1024**3 - 1)
    monkeypatch.setattr(tc.QMessageBox, "exec", press)
    assert stopped.export() is goes and bool(chosen.exported) is goes
    assert len(chosen.asked) == 1 and "2.0 GB" in chosen.asked[0] and "3.0 GB" in chosen.asked[0]
    assert stopped.store is not None and bool(workspace.toast.shown) is not goes


def test_a_disk_filling_up_during_the_export_is_told(workspace, stopped):
    stopped._on_low_space(5 * 1024**3, 1024**3)
    level, text = workspace.toast.shown[-1]
    assert level == "warning" and "5.0 GB" in text and "1.0 GB" in text


def test_exporting_an_older_recording_does_not_mark_the_new_one(workspace, stopped):
    stopped._worker = SimpleNamespace(reads=lambda _store: False)
    stopped._on_exported(True, "old.mp4")
    assert stopped.unsaved


def test_without_ffmpeg_nothing_is_asked(workspace, stopped, monkeypatch):
    monkeypatch.setattr(tc, "find_ffmpeg", lambda: None)
    assert stopped.export() is False
    assert workspace.toast.shown == [("error", NO_FFMPEG)]


def test_a_cancelled_dialog_says_the_recording_is_kept(workspace, stopped):
    assert stopped.export() is False and stopped.store is not None
    assert "kept" in workspace.toast.shown[-1][1]


def test_the_file_is_suggested_beside_the_picture(workspace, timelapse, folder, monkeypatch):
    from Imervue.paint.document_status import document_status
    document_status(workspace.canvas()).source = str(folder / "cat.png")
    _record_something(timelapse, workspace)
    timelapse.stop()
    offered: list[str] = []
    monkeypatch.setattr(tc.QFileDialog, "getSaveFileName",
                        lambda _parent, _title, path, _filter: offered.append(path) or (
                            str(folder / "mine"), ""))
    assert timelapse._ask_output(_SHORT) == str(folder / "mine.mp4")
    assert offered == [str(folder / "cat_timelapse.mp4")]


def test_the_settings_are_remembered(workspace, stopped, monkeypatch):
    monkeypatch.setattr(tc, "schedule_save", lambda: None)
    monkeypatch.setattr(tc.TimelapseDialog, "exec",
                        lambda dialog: dialog._hold.setValue(7) or 1)
    assert tc.TimelapseController._ask_settings(stopped).hold_s == 7
    assert user_setting_dict[tc.SETTING_KEY]["hold_s"] == 7


def test_declining_a_name_collision_keeps_the_recording_and_the_video(stopped, folder, monkeypatch):
    target = folder / "before.mp4"
    target.write_bytes(b"original")
    monkeypatch.setattr(tc.QFileDialog, "getSaveFileName", lambda *_: (str(folder / "before"), ""))
    monkeypatch.setattr(tc.QMessageBox, "question", lambda *_: tc.QMessageBox.StandardButton.No)
    assert stopped._ask_output(_SHORT) == ""
    assert stopped.unsaved and target.read_bytes() == b"original"


def test_export_dialog_shows_the_same_estimate_as_the_disk_check(stopped, monkeypatch):
    shown = []
    monkeypatch.setattr(tc.TimelapseDialog, "exec",
                        lambda dialog: shown.append((dialog._summary.text(), dialog.settings())) or 0)
    assert tc.TimelapseController._ask_settings(stopped) is None
    summary, settings = shown[0]
    assert tc.size_text(tc.estimated_bytes(stopped.store, settings)) in summary
