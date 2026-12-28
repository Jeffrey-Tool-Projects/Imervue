"""Tests for the Video Edit ffmpeg workers (``video_edit.workers``).

The real-ffmpeg tests start the actual QThread and join it in ``finally``;
the error-path tests run ``run()`` inline with ffmpeg replaced.
"""
from __future__ import annotations

import subprocess  # nosec B404
import sys
from functools import partial
from pathlib import Path
from threading import Event, get_ident

import pytest
from PySide6.QtCore import Qt

from Imervue.gui.background_jobs_registry import JobRegistry
from Imervue.plugin.subprocess_util import terminate_process
from Imervue.video_edit import workers as vw
from Imervue.video_edit.ffmpeg_command import ProbeResult
from Imervue.video_edit.project import Segment, VideoExportSettings

_AV = ProbeResult(2000, 160, 120, 25.0, has_video=True, has_audio=True)


def _out_dir(tmp_path: Path) -> Path:
    """An empty folder for the export, apart from the generated source clip."""
    folder = tmp_path / "out"
    folder.mkdir()
    return folder


def _collect(signal) -> list:
    results = []
    signal.connect(lambda *args: results.append(args), Qt.ConnectionType.DirectConnection)
    return results


def _run_stalled_ffmpeg(worker, monkeypatch, *, cancel=None, during_launch=False):
    """Run a real child that reports one progress line, then holds its pipes open."""
    children, waits = [], []
    reading = Event()

    class StalledChild(subprocess.Popen):
        def __init__(self, command, **options):
            if command[-1].endswith(".part"):
                Path(command[-1]).write_bytes(b"unfinished")
            script = "import time; print('out_time_us=100000', flush=True); time.sleep(60)"
            super().__init__([sys.executable, "-c", script], **options)
            children.append(self)
            if during_launch:
                cancel()

        def communicate(self, *args, **kwargs):
            reading.set()
            return super().communicate(*args, **kwargs)

        def wait(self, *args, **kwargs):
            waits.append(get_ident())
            return super().wait(*args, **kwargs)

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(vw.subprocess, "Popen", StalledChild)
    if isinstance(worker, vw.ExportWorker):
        worker.progress.connect(lambda _percent: reading.set(), Qt.ConnectionType.DirectConnection)
    worker.start()
    try:
        if cancel is not None and not during_launch:
            assert reading.wait(5), "worker did not start reading"
            cancel()
        assert worker.wait(5000), "worker is still waiting on the child"
        assert len(children) == 1 and children[0].returncode is not None
        assert get_ident() not in waits, "the caller waited for the child"
    finally:
        for child in children:
            terminate_process(child)
        worker.wait()


def test_partial_path_is_hidden_beside_the_target_without_a_video_extension(tmp_path):
    from Imervue.image.formats import VIEWER_EXTENSIONS
    target = tmp_path / "movie.webm"
    partial = Path(vw.partial_path(str(target)))
    assert partial.parent == tmp_path
    assert partial.name.startswith(".movie.webm.") and partial.suffix == ".part"
    assert partial.suffix not in VIEWER_EXTENSIONS      # the browser never lists it
    assert partial != Path(vw.partial_path(str(target)))   # a fresh name each time


def test_move_into_place_retries_a_briefly_locked_target(tmp_path, monkeypatch):
    real_replace = vw.os.replace
    calls = []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(5, "Access is denied")
        real_replace(src, dst)

    monkeypatch.setattr(vw.os, "replace", flaky)
    monkeypatch.setattr(vw.time, "sleep", lambda _s: None)
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"new")
    assert vw.move_into_place(str(partial), str(target)) is None
    assert len(calls) == 3 and target.read_bytes() == b"new"


def test_move_into_place_reports_a_target_that_stays_locked(tmp_path, monkeypatch):
    def refuse(*_args):
        raise PermissionError(5, "Access is denied")

    sleeps = []
    monkeypatch.setattr(vw.os, "replace", refuse)
    monkeypatch.setattr(vw.time, "sleep", sleeps.append)
    assert vw.move_into_place(str(tmp_path / "p"), str(tmp_path / "t")) == vw.TARGET_LOCKED
    assert len(sleeps) == vw._MOVE_ATTEMPTS - 1                       # noqa: SLF001


def test_move_into_place_reports_other_errors_at_once(tmp_path, monkeypatch):
    def gone(*_args):
        raise FileNotFoundError(2, "No such file")

    monkeypatch.setattr(vw.os, "replace", gone)
    monkeypatch.setattr(vw.time, "sleep", lambda _s: pytest.fail("no retry"))
    assert "No such file" in vw.move_into_place(str(tmp_path / "p"), str(tmp_path / "t"))


def test_cancelling_before_install_keeps_the_previous_video(qapp, tmp_path, monkeypatch):
    target = tmp_path / "out.mp4"
    target.write_bytes(b"original")
    worker = vw.FfmpegExportWorker("source", str(target))
    done = _collect(worker.done)

    def finish_encoding(partial):
        Path(partial).write_bytes(b"replacement")
        worker.job_state.request_cancel()

    monkeypatch.setattr(worker, "_encode", finish_encoding)
    worker.run()
    assert done == [(False, vw.CANCELLED)]
    assert target.read_bytes() == b"original" and list(tmp_path.glob("*.part")) == []


def test_cancel_during_a_locked_target_retry(tmp_path, monkeypatch):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"replacement")
    target.write_bytes(b"original")
    attempts = []
    replace = vw.os.replace

    def locked_once(src, dst):
        attempts.append(dst)
        if len(attempts) == 1:
            raise PermissionError("locked")
        replace(src, dst)

    monkeypatch.setattr(vw.os, "replace", locked_once)
    monkeypatch.setattr(vw.time, "sleep", lambda _seconds: None)
    result = vw.move_into_place(str(partial), str(target), cancelled=lambda: bool(attempts))
    assert result == vw.CANCELLED and target.read_bytes() == b"original"


def test_a_locked_partial_does_not_hide_the_export_failure(qapp, tmp_path, monkeypatch, caplog):
    worker = vw.FfmpegExportWorker("source", str(tmp_path / "out.mp4"))
    done = _collect(worker.done)

    def locked(*_args, **_kwargs):
        raise PermissionError("partial is locked")

    monkeypatch.setattr(worker, "_encode", lambda _path: "encoder failed")
    monkeypatch.setattr(Path, "unlink", locked)
    worker.run()
    assert done == [(False, "encoder failed")]
    assert worker.job_state.snapshot().status == "failed"
    assert "partial is locked" in caplog.text


def test_probe_reports_a_real_clip(qapp, sample_video_clip, pump_until):
    worker = vw.ProbeWorker(sample_video_clip)
    results = _collect(worker.done)
    worker.start()
    try:
        assert pump_until(lambda: bool(results), timeout=30)
    finally:
        worker.wait()
    path, probe, error = results[0]
    assert path == sample_video_clip and error == ""
    assert probe.has_video and probe.has_audio and probe.width == 160


def test_probe_of_a_non_video_reports_an_error(qapp, tmp_path):
    bogus = tmp_path / "not.mp4"
    bogus.write_text("hello", encoding="utf-8")
    worker = vw.ProbeWorker(str(bogus))
    results = _collect(worker.done)
    worker.run()
    _path, probe, error = results[0]
    assert probe is None and error


def test_probe_without_ffmpeg(qapp, monkeypatch):
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: None)
    worker = vw.ProbeWorker("clip.mp4")
    results = _collect(worker.done)
    worker.run()
    assert results == [("clip.mp4", None, vw.NO_FFMPEG)]


def test_cancel_before_probe_skips_launch(qapp, monkeypatch):
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: pytest.fail("probe was cancelled"))
    worker = vw.ProbeWorker("clip.mp4")
    results = _collect(worker.done)
    worker.requestInterruption()
    worker.run()
    assert results == [("clip.mp4", None, vw.CANCELLED)]


def test_cannot_stop_child_is_logged_without_raising_on_the_caller(qapp, caplog):
    class BusyChild:
        @staticmethod
        def kill():
            raise PermissionError("child still busy")

    worker = vw.ProbeWorker("clip.mp4")
    worker._proc = BusyChild()
    worker.abort()
    assert worker._cancel_requested()
    assert "child still busy" in caplog.text


@pytest.mark.parametrize("during_launch", [False, True])
def test_cancel_probe_reaps_the_child(qapp, monkeypatch, during_launch):
    worker = vw.ProbeWorker("clip.mp4")
    results = _collect(worker.done)
    _run_stalled_ffmpeg(worker, monkeypatch, cancel=worker.requestInterruption,
                        during_launch=during_launch)
    assert results == [("clip.mp4", None, vw.CANCELLED)]


def test_probe_timeout_is_reported_and_reaps_the_child(qapp, monkeypatch):
    monkeypatch.setattr(vw, "_PROBE_TIMEOUT_S", 0.05)
    worker = vw.ProbeWorker("clip.mp4")
    results = _collect(worker.done)
    _run_stalled_ffmpeg(worker, monkeypatch)
    assert results[0][1] is None and "timed out" in results[0][2]


@pytest.mark.parametrize("cancel_from", ["launch", "workspace", "jobs"])
def test_cancel_export_reaps_a_silent_encoder(qapp, tmp_path, monkeypatch, cancel_from):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    results = _collect(worker.done)
    registry = JobRegistry()
    job = registry.add(worker, "Export")
    try:
        cancel = partial(registry.cancel, job) if cancel_from == "jobs" else worker.abort
        _run_stalled_ffmpeg(worker, monkeypatch, cancel=cancel, during_launch=cancel_from == "launch")
        registry.poll()
        assert job.settled and job.state.snapshot().status == "cancelled"
        assert results == [(False, vw.CANCELLED)]
        assert output.read_bytes() == b"original" and list(tmp_path.iterdir()) == [output]
    finally:
        registry.deleteLater()


def test_export_read_error_reaps_the_child_and_cleans_the_partial(qapp, tmp_path, monkeypatch):
    def broken(*_args):
        raise OSError("lost progress pipe")

    monkeypatch.setattr(vw, "progress_fraction", broken)
    worker = vw.ExportWorker("in.mp4", str(tmp_path / "out.mp4"), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    results = _collect(worker.done)
    _run_stalled_ffmpeg(worker, monkeypatch)
    assert results == [(False, "lost progress pipe")]
    assert worker.job_state.snapshot().status == "failed" and list(tmp_path.iterdir()) == []


def test_export_writes_the_target_and_reports_progress(qapp, sample_video_clip, tmp_path,
                                                      pump_until):
    folder = _out_dir(tmp_path)
    output = folder / "out.mp4"
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    progress = _collect(worker.progress)
    done = _collect(worker.done)
    worker.start()
    try:
        assert pump_until(lambda: bool(done), timeout=60)
    finally:
        worker.wait()
    assert done == [(True, str(output))]
    assert worker.output == str(output)
    assert output.stat().st_size > 0
    assert progress and progress[-1] == (100,)
    assert [p.name for p in folder.iterdir() if ".part" in p.name] == []


def test_failed_export_keeps_an_existing_file_and_leaves_no_partial(qapp, sample_video_clip,
                                                                   tmp_path):
    folder = _out_dir(tmp_path)
    output = folder / "out.mp4"
    output.write_bytes(b"earlier result")
    # The source has no picture according to this probe: the command is refused.
    silent = ProbeResult(2000, 0, 0, 0.0, has_video=False, has_audio=True)
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 1000),),
                             VideoExportSettings(), silent)
    done = _collect(worker.done)
    worker.run()
    assert done[0][0] is False and "no picture" in done[0][1]
    assert output.read_bytes() == b"earlier result"
    assert [p.name for p in folder.iterdir()] == ["out.mp4"]


def test_ffmpeg_error_is_reported_with_its_message(qapp, tmp_path):
    bogus = tmp_path / "not.mp4"
    bogus.write_text("hello", encoding="utf-8")
    output = tmp_path / "out.mp4"
    worker = vw.ExportWorker(str(bogus), str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    ok, message = done[0]
    assert ok is False and message
    assert not output.exists()


def test_export_without_ffmpeg(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: None)
    worker = vw.ExportWorker("in.mp4", str(tmp_path / "o.mp4"), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(False, vw.NO_FFMPEG)]


def test_cancelled_export_writes_nothing(qapp, sample_video_clip, tmp_path, pump_until):
    folder = _out_dir(tmp_path)
    output = folder / "out.mp4"
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 2000),),
                             VideoExportSettings(speed=0.25, quality="high"), _AV)
    done = _collect(worker.done)
    worker.abort()   # before it starts: the run must still end as cancelled
    worker.start()
    try:
        assert pump_until(lambda: bool(done), timeout=60)
    finally:
        worker.wait()
    assert done == [(False, vw.CANCELLED)]
    assert list(folder.iterdir()) == []


def test_move_failure_is_reported(qapp, sample_video_clip, tmp_path, monkeypatch):
    def refuse(*_args):
        raise PermissionError("locked")

    monkeypatch.setattr(vw.os, "replace", refuse)
    monkeypatch.setattr(vw.time, "sleep", lambda _s: None)
    folder = _out_dir(tmp_path)
    output = folder / "out.mp4"
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 500),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(False, vw.TARGET_LOCKED)]
    assert list(folder.iterdir()) == []


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_process_options(monkeypatch, platform):
    monkeypatch.setattr(vw.sys, "platform", platform)
    options = vw._process_options()  # noqa: SLF001
    assert ("creationflags" in options) is (platform == "win32")


@pytest.mark.parametrize(("error", "message"), [
    (OSError("launch failed"), "launch failed"),
    (UnicodeError("odd bytes"), "odd bytes"),
    (MemoryError(), "MemoryError"),
])
def test_a_probe_launch_error_is_still_reported(qapp, monkeypatch, error, message):
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ff")

    def broken(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(vw.subprocess, "Popen", broken)
    worker = vw.ProbeWorker("clip.mp4")
    results = _collect(worker.done)
    worker.run()
    assert results == [("clip.mp4", None, message)]


def test_an_unexpected_export_error_is_still_reported(qapp, monkeypatch, tmp_path):
    def broken(*_args, **_kwargs):
        raise MemoryError

    monkeypatch.setattr(vw, "export_command", broken)
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ff")
    folder = _out_dir(tmp_path)
    worker = vw.ExportWorker("in.mp4", str(folder / "o.mp4"), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(False, "MemoryError")]
    assert list(folder.iterdir()) == []


# --- Background Jobs: state, progress and cancel from the panel ------------------------

def test_the_job_state_reports_success_and_progress(qapp, sample_video_clip, tmp_path,
                                                    pump_until):
    output = _out_dir(tmp_path) / "out.mp4"
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.start()
    try:
        assert pump_until(lambda: bool(done), timeout=60)
    finally:
        worker.wait()
    snap = worker.job_state.snapshot()
    assert snap.status == "succeeded" and (snap.current, snap.total) == (100, 100)
    assert snap.items[0].output == str(output)


def test_the_job_state_reports_a_failure(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(vw, "find_ffmpeg", lambda: None)
    worker = vw.ExportWorker("in.mp4", str(tmp_path / "o.mp4"), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    worker.run()
    snap = worker.job_state.snapshot()
    assert snap.status == "failed" and snap.items[0].error == vw.NO_FFMPEG
    assert worker.job_state.failed_paths() == ("in.mp4",)


def test_cancel_from_background_jobs_stops_the_export(qapp, sample_video_clip, tmp_path,
                                                      pump_until):
    folder = _out_dir(tmp_path)
    worker = vw.ExportWorker(sample_video_clip, str(folder / "out.mp4"), (Segment(0, 2000),),
                             VideoExportSettings(speed=0.25, quality="high"), _AV)
    done = _collect(worker.done)
    worker.job_state.request_cancel()            # what the panel's Cancel does
    worker.start()
    try:
        assert pump_until(lambda: bool(done), timeout=60)
    finally:
        worker.wait()
    assert done == [(False, vw.CANCELLED)]
    assert worker.job_state.snapshot().status == "cancelled"
    assert list(folder.iterdir()) == []


def test_a_started_export_is_listed_in_background_jobs(qapp, monkeypatch, tmp_path):
    from Imervue.gui import background_jobs
    added: list = []
    monkeypatch.setattr(background_jobs, "job_registry",
                        lambda: type("R", (), {"add": lambda self, w, title: added.append(title)})())
    from Imervue.video_edit.workspace import VideoEditWorkspace
    monkeypatch.setattr(VideoEditWorkspace, "_start_probe",
                        lambda self, path: self._on_probed(path, _AV, ""))
    monkeypatch.setattr(vw.ExportWorker, "start", lambda self: None)
    widget = VideoEditWorkspace(None, current_video=lambda: None)
    widget._player._audio.setMuted(True)
    try:
        widget.load(str(tmp_path / "clip.mp4"))
        assert widget.export_to(str(tmp_path / "clip_edit.mp4"))
        assert added == ["Export video: clip_edit.mp4"]
        widget._export_worker = None
    finally:
        widget.shutdown()
        widget.deleteLater()
