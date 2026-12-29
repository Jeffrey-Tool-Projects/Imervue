"""Tests for the Video Edit ffmpeg workers (``video_edit.workers``).

The real-ffmpeg tests start the actual QThread and join it in ``finally``;
the error-path tests run ``run()`` inline with ffmpeg replaced.
"""
from __future__ import annotations

import errno
import os
import re
import shutil
import subprocess  # nosec B404
import sys
from contextlib import nullcontext
from dataclasses import replace
from functools import partial
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace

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
    target.write_bytes(b"original")
    assert vw.move_into_place(str(partial), str(target)) is None
    assert len(calls) == 3 and target.read_bytes() == b"new" and not partial.exists()


def test_move_into_place_reports_a_target_that_stays_locked(tmp_path, monkeypatch):
    def refuse(*_args):
        raise PermissionError(5, "Access is denied")

    sleeps = []
    monkeypatch.setattr(vw.os, "replace", refuse)
    monkeypatch.setattr(vw.time, "sleep", sleeps.append)
    (tmp_path / "t").write_bytes(b"original")
    assert vw.move_into_place(str(tmp_path / "p"), str(tmp_path / "t")) == vw.TARGET_LOCKED
    assert len(sleeps) == vw._MOVE_ATTEMPTS - 1                       # noqa: SLF001


def test_move_into_place_reports_other_errors_at_once(tmp_path, monkeypatch):
    def gone(*_args):
        raise FileNotFoundError(2, "No such file")

    monkeypatch.setattr(vw.os, "replace", gone)
    monkeypatch.setattr(vw.time, "sleep", lambda _s: pytest.fail("no retry"))
    (tmp_path / "t").write_bytes(b"original")
    assert "No such file" in vw.move_into_place(str(tmp_path / "p"), str(tmp_path / "t"))


def test_move_into_place_rechecks_the_original_target_after_a_lock(tmp_path, monkeypatch):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"replacement")
    target.write_bytes(b"original")
    replace = os.replace

    def locked_once(src, dst):
        if target.read_bytes() == b"original":
            raise PermissionError("locked")
        replace(src, dst)

    monkeypatch.setattr(os, "replace", locked_once)
    monkeypatch.setattr(vw.time, "sleep", lambda _seconds: target.write_bytes(b"other edit"))
    result = vw.move_into_place(str(partial), str(target))
    assert target.read_bytes() == b"other edit"
    assert result == vw.TARGET_CHANGED and partial.read_bytes() == b"replacement"


def test_move_cannot_retry_without_a_readable_initial_destination(tmp_path, monkeypatch):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"replacement")
    target.write_bytes(b"original")
    stat = os.stat

    def unreadable_once(path, **kwargs):
        if path == str(target) and target.read_bytes() == b"original":
            target.write_bytes(b"other edit")
            raise PermissionError("locked")
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", unreadable_once)
    monkeypatch.setattr(vw.time, "sleep", lambda _seconds: None)
    result = vw.move_into_place(str(partial), str(target))
    assert target.read_bytes() == b"other edit" and result == vw.TARGET_LOCKED


def test_new_target_appearing_during_the_install_is_kept(tmp_path, monkeypatch):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"replacement")
    operation = "rename" if sys.platform == "win32" else "link"
    install = getattr(os, operation)

    def competing_writer(src, dst):
        target.write_bytes(b"other edit")
        install(src, dst)

    monkeypatch.setattr(os, operation, competing_writer)
    result = vw.move_into_place(str(partial), str(target))
    assert target.read_bytes() == b"other edit"
    assert result == vw.TARGET_CHANGED and partial.exists()


@pytest.mark.parametrize("cleanup_error", [False, True])
def test_posix_install_succeeds_even_if_removing_the_link_fails(
        tmp_path, monkeypatch, caplog, cleanup_error):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"new")

    def refuse(*_args, **_kwargs):
        raise OSError("could not unlink partial")

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(os, "link", shutil.copyfile)
    if cleanup_error:
        monkeypatch.setattr(Path, "unlink", refuse)
    assert vw.move_into_place(str(partial), str(target)) is None
    assert target.read_bytes() == b"new" and partial.exists() is cleanup_error
    assert ("could not unlink partial" in caplog.text) is cleanup_error


@pytest.mark.parametrize("outcome", ["success", "conflict", "cancel", "io_error"])
def test_install_on_a_posix_volume_without_hard_links(tmp_path, monkeypatch, outcome):
    partial, target = tmp_path / "p.part", tmp_path / "out.mp4"
    partial.write_bytes(b"new")
    cancel = Event()

    def unsupported(*_args):
        if outcome == "conflict":
            target.write_bytes(b"other")
        if outcome == "cancel":
            cancel.set()
        if outcome == "io_error":
            raise OSError(errno.EIO, "disk error")
        raise OSError(errno.ENOTSUP, "no hard links")

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(os, "link", unsupported)
    result = vw.move_into_place(str(partial), str(target), cancelled=cancel.is_set)
    if outcome == "success":
        assert result is None and not partial.exists() and target.read_bytes() == b"new"
    elif outcome == "conflict":
        assert target.read_bytes() == b"other" and result == vw.TARGET_CHANGED
    else:
        assert not target.exists() and partial.read_bytes() == b"new"
        assert result == vw.CANCELLED if outcome == "cancel" else "disk error" in result


@pytest.mark.parametrize("when", ["before", "after", "cancel"])
def test_export_stops_if_the_destination_cannot_be_checked(qapp, tmp_path, monkeypatch, when):
    target = tmp_path / "out.mp4"
    target.write_bytes(b"original")
    worker = vw.FfmpegExportWorker("source", str(target))
    done = _collect(worker.done)
    stat = os.stat
    encoded = []

    def encode(partial):
        encoded.append(partial)
        Path(partial).write_bytes(b"new")

    def check(path, **kwargs):
        if path == str(target) and (when == "before" or encoded):
            if when != "cancel":
                raise PermissionError("no access to destination")
            worker.job_state.request_cancel()
        return stat(path, **kwargs)

    monkeypatch.setattr(worker, "_encode", encode)
    monkeypatch.setattr(os, "stat", check)
    monkeypatch.setattr(vw.time, "sleep", lambda _seconds: None)
    worker.run()
    assert target.read_bytes() == b"original" and list(tmp_path.iterdir()) == [target]
    assert bool(encoded) == (when != "before")
    expected = {"before": "no access to destination", "after": vw.TARGET_LOCKED,
                "cancel": vw.CANCELLED}
    assert done == [(False, expected[when])]
    assert worker.job_state.snapshot().status == ("cancelled" if when == "cancel" else "failed")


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
    assert worker.job_state.snapshot().status == "cancelled"
    assert target.read_bytes() == b"original" and list(tmp_path.glob("*.part")) == []


@pytest.mark.parametrize("operation", ["rename", "replace", "unlink"])
def test_cancellation_after_install_cannot_undo_a_successful_export(
        qapp, tmp_path, monkeypatch, operation):
    output = tmp_path / "out.mp4"
    worker = vw.FfmpegExportWorker("source", str(output))
    done = _collect(worker.done)
    if operation == "replace":
        output.write_bytes(b"old")
    if operation == "unlink":
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setattr(os, "link", shutil.copyfile)
    else:
        monkeypatch.setattr(sys, "platform", "win32")
    original = getattr(os, operation)

    def cancel_during_install(*args, **kwargs):
        original(*args, **kwargs)
        worker.abort()

    def encode(partial):
        Path(partial).write_bytes(b"new")

    monkeypatch.setattr(os, operation, cancel_during_install)
    monkeypatch.setattr(worker, "_encode", encode)
    worker.run()
    snap = worker.job_state.snapshot()
    assert worker.job_state.cancelled and done == [(True, str(output))]
    assert output.read_bytes() == b"new" and list(tmp_path.iterdir()) == [output]
    assert snap.status == snap.items[0].status == "succeeded"
    assert snap.items[0].output == str(output)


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


def test_cancelled_export_retries_a_briefly_locked_partial(qapp, tmp_path, monkeypatch):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    unlink = Path.unlink
    attempts = []

    def locked_once(path, *, missing_ok=False):
        if path.suffix == ".part":
            attempts.append((path, get_ident()))
            if len(attempts) == 1:
                raise PermissionError("ffmpeg still holds the partial")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", locked_once)
    _run_stalled_ffmpeg(worker, monkeypatch, cancel=worker.abort)
    assert done == [(False, vw.CANCELLED)]
    assert worker.job_state.snapshot().status == "cancelled"
    assert output.read_bytes() == b"original" and list(tmp_path.iterdir()) == [output]
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert attempts[0][1] != get_ident()


def test_cancel_during_partial_cleanup_keeps_the_job_and_signal_in_sync(
        qapp, tmp_path, monkeypatch):
    worker = vw.FfmpegExportWorker("source", str(tmp_path / "out.mp4"))
    done = _collect(worker.done)
    unlink = Path.unlink

    def fail(partial):
        Path(partial).write_bytes(b"unfinished")
        return "encoder failed"

    def locked_until_cancel(path, *, missing_ok=False):
        if not worker.job_state.cancelled:
            raise PermissionError("partial is locked")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(worker, "_encode", fail)
    monkeypatch.setattr(Path, "unlink", locked_until_cancel)
    monkeypatch.setattr(vw.time, "sleep", lambda _seconds: worker.job_state.request_cancel())
    worker.run()
    snapshot = worker.job_state.snapshot()
    assert done == [(False, vw.CANCELLED)]
    assert snapshot.status == snapshot.items[0].status == "cancelled"
    assert worker.job_state.failed_paths() == () and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("error", [PermissionError, OSError])
def test_a_locked_partial_does_not_hide_the_export_failure(
        qapp, tmp_path, monkeypatch, caplog, error):
    worker = vw.FfmpegExportWorker("source", str(tmp_path / "out.mp4"))
    done = _collect(worker.done)
    sleeps = []

    def locked(*_args, **_kwargs):
        raise error("partial is locked")

    monkeypatch.setattr(worker, "_encode", lambda _path: "encoder failed")
    monkeypatch.setattr(Path, "unlink", locked)
    monkeypatch.setattr(vw.time, "sleep", sleeps.append)
    worker.run()
    assert done == [(False, "encoder failed")]
    assert worker.job_state.snapshot().status == "failed"
    assert "partial is locked" in caplog.text
    assert tuple(sleeps) == (vw._PARTIAL_RETRY_DELAYS_S if error is PermissionError else ())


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
    assert probe.source_state == vw.file_state(path)


@pytest.mark.parametrize("when", ["absent", "appeared", "edited", "removed", "cancelled"])
def test_probe_rejects_a_source_changed_during_read(qapp, tmp_path, monkeypatch, when):
    source = tmp_path / "clip.mp4"
    if when not in {"absent", "appeared"}:
        source.write_bytes(b"original")
    worker = vw.ProbeWorker(str(source))
    results = _collect(worker.done)

    def communicate(**_kwargs):
        if when == "removed":
            source.unlink()
        elif when != "absent":
            source.write_bytes(b"new")
        if when == "cancelled":
            worker.abort()
        return None, "Stream #0:0: Video: h264, 320x240, 25 fps"

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(worker, "_process",
                        lambda *_a, **_kw: nullcontext(SimpleNamespace(communicate=communicate)))
    worker.run()
    expected = vw.CANCELLED if when == "cancelled" else vw.SOURCE_CHANGED
    assert results == [(str(source), None, expected)]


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


@pytest.mark.skipif(sys.platform != "win32", reason="exercise the Windows command line limit")
def test_windows_export_with_many_cuts(qapp, tmp_path, sample_video_clip):
    version = subprocess.run([vw.find_ffmpeg(), "-version"], capture_output=True, check=True,
                             timeout=10).stdout
    major = re.match(rb"ffmpeg version n?(\d+)\.", version)
    if major and int(major[1]) < 7:
        pytest.skip("older ffmpeg may not support -/filter_complex")
    output = _out_dir(tmp_path) / "out.mp4"
    cuts = (Segment(0, 120),) * 240
    worker = vw.ExportWorker(sample_video_clip, str(output), cuts, VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(True, str(output))]
    reader = vw.ProbeWorker(str(output))
    results = _collect(reader.done)
    reader.run()
    _, probe, error = results[0]
    assert not error and probe.has_video and probe.has_audio
    assert probe.duration_ms == pytest.approx(28_800, abs=80)


@pytest.mark.parametrize("preview", [False, True])
@pytest.mark.parametrize("platform", ["windows", "posix"])
def test_oversized_export_retries_with_the_same_graph_in_a_file(
        qapp, tmp_path, monkeypatch, preview, platform):
    output = tmp_path / "out.mp4"
    cuts = (Segment(0, 120),) * 240
    settings = VideoExportSettings()
    worker = vw.ExportWorker("in.mp4", str(output), cuts, settings, _AV, preview=preview)
    done, progress = _collect(worker.done), _collect(worker.progress)
    attempts = []

    def launch(command, **_options):
        attempts.append(command.copy())
        if len(attempts) == 1:
            if platform == "windows":
                error = OSError("command line too long")
                error.winerror = 206
                raise error
            raise OSError(errno.E2BIG, "argument list too long")

        def read_graph_at_exit():
            graph = Path(command[command.index("-/filter_complex") + 1])
            Path(command[-1]).write_bytes(graph.read_bytes())
            return 0

        return nullcontext(SimpleNamespace(stdout=["progress=end"], poll=lambda: 0,
                                           wait=read_graph_at_exit))

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(vw.subprocess, "Popen", launch)
    worker.run()
    assert done == [(True, str(output))] and progress == [(100,)]
    original, retry = attempts
    assert original == vw.export_command("ffmpeg", "in.mp4", original[-1], cuts, settings,
                                         _AV, preview=preview)
    index = original.index("-filter_complex")
    graph = Path(retry[index + 1])
    assert retry == [*original[:index], "-/filter_complex", str(graph), *original[index + 2:]]
    assert retry[retry.index("-abort_on") + 1] == "empty_output_stream"
    assert retry[retry.index("-loglevel") + 1] == "error"
    assert output.read_bytes() == original[index + 1].encode("utf-8")
    assert not graph.parent.exists()


@pytest.mark.parametrize("error", [None, "encoder failed"])
def test_graph_cleanup_failure_preserves_the_encoder_result(
        qapp, tmp_path, monkeypatch, caplog, error):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    cleanup = vw.tempfile.TemporaryDirectory.cleanup

    def encode(command, *_args, **_kwargs):
        if "-filter_complex" in command:
            raise OSError(errno.E2BIG, "argument list too long")
        Path(command[-1]).write_bytes(b"replacement")
        return error

    def locked(directory):
        cleanup(directory)
        raise PermissionError("graph directory is locked")

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(worker, "_run_ffmpeg", encode)
    monkeypatch.setattr(vw.tempfile.TemporaryDirectory, "cleanup", locked)
    worker.run()
    assert done == [(error is None, error or str(output))]
    assert "graph directory is locked" in caplog.text
    assert output.read_bytes() == (b"original" if error else b"replacement")
    assert list(tmp_path.iterdir()) == [output]


@pytest.mark.parametrize(("outcomes", "expected"), [
    (("permission",), "access denied"),
    (("cancel",), vw.CANCELLED),
    (("encoder",), "encoder failed"),
    (("long", "encoder"), "encoder failed"),
    (("long", "long"), str(OSError(errno.E2BIG, "argument list too long"))),
])
def test_failed_export_launch_preserves_the_target_and_bounds_retries(
        qapp, tmp_path, monkeypatch, outcomes, expected):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    attempts = []

    def launch(command, **options):
        attempts.append(command.copy())
        outcome = outcomes[len(attempts) - 1]
        if outcome == "permission":
            raise PermissionError("access denied")
        if outcome == "cancel":
            worker.abort()
        if outcome in ("long", "cancel"):
            raise OSError(errno.E2BIG, "argument list too long")
        Path(command[-1]).write_bytes(b"unfinished")
        options["stderr"].write(b"encoder failed")
        return nullcontext(SimpleNamespace(stdout=["frame=0", "progress=end"],
                                           poll=lambda: 1, wait=lambda: 1))

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(vw.subprocess, "Popen", launch)
    worker.run()
    assert done == [(False, expected)]
    assert len(attempts) == len(outcomes)
    if len(attempts) == 2:
        graph = Path(attempts[1][attempts[1].index("-/filter_complex") + 1])
        assert not graph.parent.exists()
    assert output.read_bytes() == b"original" and list(tmp_path.iterdir()) == [output]


def _mock_export_progress(monkeypatch, lines, *, retry=False):
    def launch(command, **_options):
        if retry and "-filter_complex" in command:
            raise OSError(errno.E2BIG, "argument list too long")
        Path(command[-1]).write_bytes(b"new")
        return nullcontext(SimpleNamespace(stdout=lines, poll=lambda: 0, wait=lambda: 0))

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(vw.subprocess, "Popen", launch)


@pytest.mark.parametrize("fmt", ["mp4", "m4a"])
@pytest.mark.parametrize(("when", "runs"), [
    ("queued", 0), ("unreadable", 0), ("encoding", 1), ("failed", 1), ("cancel", 1),
    ("before_retry", 1), ("during_retry", 2),
])
def test_changed_source_never_replaces_a_destination(
        qapp, tmp_path, monkeypatch, when, runs, fmt):
    source, output = tmp_path / "in.mp4", tmp_path / f"out.{fmt}"
    source.write_bytes(b"source")
    output.write_bytes(b"previous")
    probe = replace(_AV, source_state=vw.file_state(source))
    worker = vw.ExportWorker(str(source), str(output), (Segment(0, 1000),),
                             VideoExportSettings(fmt=fmt), probe)
    done, attempts = _collect(worker.done), []

    def encode(command, *_args, **_kwargs):
        attempts.append(command)
        if when.endswith("_retry") and "-filter_complex" in command:
            if when == "before_retry":
                source.unlink()
            raise OSError(errno.E2BIG, "argument list too long")
        Path(command[-1]).write_bytes(b"new")
        source.write_bytes(b"replacement")
        if when == "cancel":
            worker.job_state.request_cancel()
        return "ffmpeg error" if when == "failed" else None

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(worker, "_run_ffmpeg", encode)
    if when == "queued":
        source.unlink()
    elif when == "unreadable":
        stat = os.stat

        def check(path, **kwargs):
            if path == str(source):
                raise PermissionError("unreadable")
            return stat(path, **kwargs)

        monkeypatch.setattr(os, "stat", check)
    worker.run()
    assert len(attempts) == runs
    assert output.read_bytes() == b"previous" and not list(tmp_path.glob("*.part"))
    snapshot = worker.job_state.snapshot()
    expected = vw.CANCELLED if when == "cancel" else vw.SOURCE_CHANGED
    assert done == [(False, expected)]
    assert snapshot.status == ("cancelled" if when == "cancel" else "failed")
    assert snapshot.items[0].error == expected and not snapshot.items[0].output


def test_source_changes_during_a_locked_destination_retry(qapp, tmp_path, monkeypatch):
    source, output = tmp_path / "in.mp4", tmp_path / "out.mp4"
    source.write_bytes(b"original")
    output.write_bytes(b"previous")
    worker = vw.ExportWorker(str(source), str(output), (Segment(0, 1000),),
                             VideoExportSettings(), replace(_AV, source_state=vw.file_state(source)))
    done = _collect(worker.done)
    install = os.replace

    def locked(partial, target):
        if source.exists():
            raise PermissionError("locked on first attempt")
        install(partial, target)

    _mock_export_progress(monkeypatch, ["frame=25", "progress=end"])
    monkeypatch.setattr(os, "replace", locked)
    monkeypatch.setattr(vw.time, "sleep", lambda _delay: source.unlink())
    worker.run()
    assert done == [(False, vw.SOURCE_CHANGED)]
    assert output.read_bytes() == b"previous" and not list(tmp_path.glob("*.part"))


@pytest.mark.parametrize("queued", [False, True])
@pytest.mark.parametrize("change", ["created", "removed", "resized", "edited", "replaced"])
def test_export_keeps_a_destination_changed_while_queued_or_encoding(
        qapp, tmp_path, monkeypatch, change, queued):
    output = tmp_path / "out.mp4"
    if change != "created":
        output.write_bytes(b"old")
    expected, error = vw.export_destination(str(output))
    assert not error
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV, expected=expected)
    done = _collect(worker.done)

    def change_destination(_percent):
        if change == "removed":
            output.unlink()
        elif change == "created":
            output.write_bytes(b"other")
        else:
            before = output.stat()
            path = tmp_path / "other.mp4" if change == "replaced" else output
            path.write_bytes(b"other" if change == "resized" else b"alt")
            offset = 2_000_000_000 if change == "edited" else 0
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + offset))
            if change == "replaced":
                path.replace(output)

    if queued:
        change_destination(0)
    else:
        worker.progress.connect(change_destination)
    _mock_export_progress(monkeypatch, ["frame=25", "progress=end"])
    worker.run()
    if change == "removed":
        assert list(tmp_path.iterdir()) == []
    else:
        assert output.read_bytes() == (b"other" if change in {"created", "resized"} else b"alt")
        assert list(tmp_path.iterdir()) == [output]
    assert done == [(False, vw.TARGET_CHANGED)]
    snapshot = worker.job_state.snapshot()
    assert snapshot.status == snapshot.items[0].status == "failed"
    assert snapshot.items[0].error == vw.TARGET_CHANGED and not snapshot.items[0].output
    assert worker.job_state.failed_paths() == ("in.mp4",)


@pytest.mark.parametrize("confirmed", [False, True])
def test_an_unchanged_confirmation_or_a_deferred_check_allows_replacement(
        qapp, tmp_path, monkeypatch, confirmed):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"old")
    options = {"expected": vw.file_state(output)} if confirmed else {}
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV, **options)
    if not confirmed:
        output.write_bytes(b"before run")
    done = _collect(worker.done)
    _mock_export_progress(monkeypatch, ["frame=25", "progress=end"])
    worker.run()
    assert done == [(True, str(output))] and output.read_bytes() == b"new"


@pytest.mark.parametrize("retry", [False, True])
@pytest.mark.parametrize(("frames", "error"), [
    (0, "Incomplete video: expected 25 frames, got 0."),
    (24, "Incomplete video: expected 25 frames, got 24."),
    (25, ""),
    (26, ""),
])
def test_only_a_short_final_frame_count_blocks_replacement(
        qapp, tmp_path, monkeypatch, frames, error, retry):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)

    lines = ["frame=0", "progress=continue", f"frame=  {frames}\n", "out_time_us=1000000",
             "progress=end\n"]
    _mock_export_progress(monkeypatch, lines, retry=retry)
    worker.run()
    assert done == [(not error, error or str(output))]
    assert output.read_bytes() == (b"original" if error else b"new")
    assert list(tmp_path.iterdir()) == [output]
    assert worker.job_state.snapshot().items[0].error == error


@pytest.mark.parametrize(("lines", "fps"), [
    (["frame=0", "progress=continue", "progress=end"], 25),
    (["frame=0", "out_time_us=1000000"], 25),
    (["frame=N/A", "progress=end"], 25),
    (["frame=-1", "progress=end"], 25),
    (["frame=0", "progress=end"], 0),
    ([], 25),
    (["frame=0", "progress=end", "progress=end"], 25),
    (["frame=0", "progress=end", "frame=25", "progress=end"], 25),
])
def test_missing_or_unusable_frame_counts_allow_an_otherwise_successful_export(
        qapp, tmp_path, monkeypatch, lines, fps):
    output = tmp_path / "out.mp4"
    probe = ProbeResult(2000, 160, 120, fps, True, True)
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), probe)
    done = _collect(worker.done)

    _mock_export_progress(monkeypatch, lines)
    worker.run()
    assert done == [(True, str(output))] and output.read_bytes() == b"new"


def test_encoder_error_takes_priority_over_a_short_final_report(qapp, tmp_path, monkeypatch):
    def launch(command, *, stderr, **_options):
        Path(command[-1]).write_bytes(b"partial")
        stderr.write(b"encoder failed")
        return nullcontext(SimpleNamespace(stdout=["frame=24", "progress=end"],
                                           poll=lambda: 1, wait=lambda: 1))

    monkeypatch.setattr(vw, "find_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(vw.subprocess, "Popen", launch)
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(False, "encoder failed")]
    assert worker.job_state.snapshot().items[0].error == "encoder failed"
    assert output.read_bytes() == b"original" and list(tmp_path.iterdir()) == [output]


def test_cancellation_on_the_last_report_takes_priority_over_missing_frames(
        qapp, tmp_path, monkeypatch):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"original")
    worker = vw.ExportWorker("in.mp4", str(output), (Segment(0, 1000),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.progress.connect(lambda _percent: worker.job_state.request_cancel())
    _mock_export_progress(monkeypatch, ["frame=0", "progress=end"])
    worker.run()
    assert done == [(False, vw.CANCELLED)]
    assert worker.job_state.snapshot().status == "cancelled"
    assert output.read_bytes() == b"original" and list(tmp_path.iterdir()) == [output]


@pytest.mark.parametrize("preview", [False, True])
@pytest.mark.parametrize(("cuts", "diagnostic"), [
    ((Segment(123, 225), Segment(705, 807)), None),
    ((Segment(100, 1100), Segment(26_000, 27_200)),
     "Incomplete video: expected 55 frames, got 30."),
])
def test_missing_pictures_do_not_replace_a_video_even_when_audio_is_complete(
        qapp, tmp_path, sample_video_clip, cuts, preview, diagnostic):
    # The entire audio track is present, but the first picture arrives 25 seconds in.
    source = tmp_path / "late.mp4"
    subprocess.run([vw.find_ffmpeg(), "-i", sample_video_clip, "-itsoffset", "25",
                    "-stream_loop", "1", "-i", sample_video_clip, "-map", "1:v", "-map", "0:a",
                    "-c:v", "copy", "-af", "apad=whole_dur=40", "-c:a", "aac", str(source)],
                   check=True, capture_output=True, timeout=30)
    output = _out_dir(tmp_path) / "out.mp4"
    output.write_bytes(b"earlier result")
    probe = ProbeResult(40_000, 160, 120, 25.0, has_video=True, has_audio=True)
    worker = vw.ExportWorker(str(source), str(output), cuts, VideoExportSettings(), probe,
                             preview=preview)
    done = _collect(worker.done)
    worker.run()
    (ok, error), = done
    assert not ok, error
    assert output.read_bytes() == b"earlier result" and list(output.parent.iterdir()) == [output]
    snap = worker.job_state.snapshot()
    assert snap.status == "failed" and snap.items[0].error == error
    assert vw.is_empty_output(error), error
    if diagnostic:
        assert error == diagnostic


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
    output.write_bytes(b"original")
    worker = vw.ExportWorker(sample_video_clip, str(output), (Segment(0, 500),),
                             VideoExportSettings(), _AV)
    done = _collect(worker.done)
    worker.run()
    assert done == [(False, vw.TARGET_LOCKED)]
    assert list(folder.iterdir()) == [output] and output.read_bytes() == b"original"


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
