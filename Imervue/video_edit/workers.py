"""Background ffmpeg runs: reading a source, and exporting a video.

Both run ffmpeg as a child process on a ``QThread`` and report back with one
terminal signal. :class:`FfmpegExportWorker` is what every video export shares;
:class:`ExportWorker` is the Video Edit tab's. An export writes to a temporary
file beside the target and moves it into place only when ffmpeg succeeds, so a
failed or cancelled run never leaves half a video or replaces an earlier one.
Any thread can call ``abort`` or ``requestInterruption``. Only the worker waits
for the child process to exit.
"""
from __future__ import annotations

import errno
import logging
import os
import re
import subprocess  # nosec B404  # runs the ffmpeg binary found by find_ffmpeg
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import CancelledError
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from Imervue.image.video_frames import find_ffmpeg
from Imervue.plugin.subprocess_util import terminate_process
from Imervue.system.best_effort import best_effort
from Imervue.system.job_state import JobState
from Imervue.video_edit.ffmpeg_command import (
    ProbeResult,
    VideoEditError,
    expected_frame_count,
    export_command,
    output_duration_s,
    parse_probe,
    probe_command,
    progress_fraction,
)
from Imervue.video_edit.file_state import (
    ExpectedDestination,
    FileState,
    file_state,
    source_file_state,
    source_matches,
)
from Imervue.video_edit.project import Segment, VideoExportSettings

logger = logging.getLogger("Imervue.video_edit")

_PROBE_TIMEOUT_S = 30
_STDERR_TAIL = 600
_PERCENT = 100
# A file just written is often held for a moment by a virus scanner or the
# search indexer; moving the export over the target retries that long.
_MOVE_ATTEMPTS = 5
_MOVE_RETRY_S = 0.2
_PARTIAL_RETRY_DELAYS_S = (0.01, 0.04, 0.1)
CANCELLED = "cancelled"
# done(False, TARGET_LOCKED): the target is open in another program.
TARGET_LOCKED = "target-locked"
TARGET_CHANGED = "target-changed"
SOURCE_CHANGED = "source-changed"
NO_FFMPEG = "ffmpeg was not found: install imageio-ffmpeg or put ffmpeg on PATH"
_INCOMPLETE_VIDEO = "Incomplete video: expected "
_FRAME_COUNT = re.compile(r"frame=\s*([0-9]{1,19})")


def is_empty_output(error: str) -> bool:
    """Whether ffmpeg lacked packets for an output stream or skipped part of the picture."""
    return (error.startswith(_INCOMPLETE_VIDEO)
            or re.search(r"(?:^|\n|\] )Empty output stream\.?$", error.strip()) is not None
            or ("Could not open encoder before EOF" in error and "received no packets" in error))


def _process_options() -> dict:
    """Popen options that keep a console window from flashing up on Windows."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def partial_path(output: str) -> str:
    """A temporary name beside ``output`` without a video extension.

    The browser lists video files, so a ``.mp4`` partial would be thumbnailed
    (and held open) while ffmpeg writes it; the muxer is named on the command
    line instead.
    """
    target = Path(output)
    return str(target.with_name(f".{target.name}.{uuid.uuid4().hex[:8]}.part"))


def export_destination(output: str) -> tuple[FileState | None, str]:
    """Capture the confirmed destination before any further prompts or queued work."""
    try:
        return file_state(output, follow_symlinks=False), ""
    except PermissionError:
        return None, TARGET_LOCKED
    except (OSError, ValueError) as exc:
        return None, str(exc) or type(exc).__name__


def _discard_partial(partial: str) -> None:
    """Windows can briefly hold the output even after a stopped ffmpeg has exited."""
    path = Path(partial)
    with best_effort("delete the partial video", logger):
        for delay in _PARTIAL_RETRY_DELAYS_S:
            try:
                path.unlink(missing_ok=True)
                return
            except PermissionError:
                time.sleep(delay)
        path.unlink(missing_ok=True)


def _install_new(partial: str, output: str, cancelled: Callable[[], bool] | None) -> str | None:
    """Refuse a name taken even after the last check, where the filesystem allows it."""
    if sys.platform == "win32":
        os.rename(partial, output)
        return None
    try:
        os.link(partial, output)
    except OSError as exc:
        if exc.errno not in {errno.EPERM, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP}:
            raise
        # On volumes without hard links (e.g. exFAT), the last check and atomic
        # rename are separate, as when replacing an existing destination.
        if file_state(output, follow_symlinks=False) is not None:
            return TARGET_CHANGED
        if cancelled and cancelled():
            return CANCELLED
        os.replace(partial, output)
    else:
        _discard_partial(partial)
    return None


def move_into_place(partial: str, output: str, *,
                    expected: ExpectedDestination = ...,
                    cancelled: Callable[[], bool] | None = None,
                    source_is_current: Callable[[], bool] | None = None) -> str | None:
    """Install only over the expected destination. None means it must still be absent.

    Standalone callers can omit the snapshot to guard changes across retries only.
    """
    for attempt in range(_MOVE_ATTEMPTS):
        if cancelled and cancelled():
            return CANCELLED
        # The worker checked on completion, but the input may change during a lock delay.
        if attempt and source_is_current and not source_is_current():
            return SOURCE_CHANGED
        try:
            current = file_state(output, follow_symlinks=False)
            if cancelled and cancelled():
                return CANCELLED
            if expected is ...:
                expected = current
            elif current != expected:
                return TARGET_CHANGED
            if current is None:
                return _install_new(partial, output, cancelled)
            os.replace(partial, output)
            return None
        except FileExistsError:
            return TARGET_CHANGED
        except PermissionError as exc:
            if expected is ... or attempt == _MOVE_ATTEMPTS - 1:
                logger.warning("The export target %s is locked: %s", output, exc)
                return TARGET_LOCKED
            time.sleep(_MOVE_RETRY_S)
        except OSError as exc:
            logger.warning("Could not move the export into place: %s", exc)
            return str(exc) or type(exc).__name__
    return TARGET_LOCKED


class _FfmpegWorker(QThread):
    """Own one child process and let a caller interrupt blocked pipe I/O."""

    def __init__(self, source: str) -> None:
        super().__init__()
        self._source = source
        self._aborted = Event()
        self._proc: subprocess.Popen | None = None

    def abort(self) -> None:
        """Stop the child without waiting for it on the caller's thread."""
        self._aborted.set()
        proc = self._proc
        if proc is not None:
            try:
                proc.kill()
            except OSError as exc:
                logger.warning("Could not stop ffmpeg: %s", exc)

    def requestInterruption(self) -> None:
        """Keep Qt's interrupt flag and unblock a pending read or write."""
        super().requestInterruption()
        self.abort()

    def _cancel_requested(self) -> bool:
        return self._aborted.is_set() or self.isInterruptionRequested()

    def release(self, owner: QObject, *, cancel: bool) -> None:
        """Detach from a GUI owner and finish any outstanding join in the background."""
        QObject.disconnect(self, None, owner, None)
        if self.wait(0):
            self.deleteLater()
            return
        if cancel:
            self.requestInterruption()
        from Imervue.plugin.worker_retirement import retire_workers
        retire_workers(owner, [self], lambda: None, cancel=False)

    @contextmanager
    def _process(self, command: list[str], **options) -> Iterator[subprocess.Popen]:
        if self._cancel_requested():
            raise CancelledError
        with subprocess.Popen(command, **options, **_process_options()) as proc:
            self._proc = proc
            try:
                # A cancellation during Popen could not see the child yet.
                if self._cancel_requested():
                    raise CancelledError
                yield proc
            finally:
                self._proc = None
                terminate_process(proc)


class ProbeWorker(_FfmpegWorker):
    """Run ``ffmpeg -i`` on a source and report its :class:`ProbeResult`."""

    # (path, ProbeResult or None, error text)
    done = Signal(str, object, str)

    def run(self) -> None:
        """Probe the source; a missing ffmpeg or a timeout is reported, never raised."""
        try:
            probe, error = self._probe()
        except CancelledError:
            probe, error = None, CANCELLED
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("Could not read %s: %s", self._source, exc)
            probe, error = None, str(exc)
        except Exception as exc:  # noqa: BLE001 - the tab waits for this signal
            logger.exception("Reading %s failed", self._source)
            probe, error = None, str(exc) or type(exc).__name__
        if self._cancel_requested():
            probe, error = None, CANCELLED
        self.done.emit(self._source, probe, error)

    def _probe(self) -> tuple[ProbeResult | None, str]:
        if self._cancel_requested():
            raise CancelledError
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            return None, NO_FFMPEG
        before = source_file_state(self._source)
        with self._process(probe_command(ffmpeg, self._source), stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                           encoding="utf-8", errors="replace") as proc:
            _, stderr = proc.communicate(timeout=_PROBE_TIMEOUT_S)
        if before is None or not source_matches(self._source, before):
            return None, SOURCE_CHANGED
        probe = parse_probe(stderr)
        if not (probe.has_video or probe.has_audio):
            return None, stderr.strip()[-_STDERR_TAIL:]
        return replace(probe, source_state=before), ""


class FfmpegExportWorker(_FfmpegWorker):
    """One video export; ``progress`` carries 0-100, ``done`` (ok, path or error) ends it.

    A subclass says how to make the file in :meth:`_encode`.
    """

    progress = Signal(int)
    done = Signal(bool, str)

    def __init__(self, source: str, output: str, *, expected: ExpectedDestination = ...) -> None:
        super().__init__(source)
        self._output = output
        self._expected = expected
        self._percent = -1
        # Background Jobs shows the export, its progress and result, and can cancel it.
        self.job_state = JobState([source])

    @property
    def output(self) -> str:
        """Where the finished video goes."""
        return self._output

    def abort(self) -> None:
        """Stop the export if its output has not already been installed."""
        self.job_state.request_cancel()
        super().abort()

    def _cancel_requested(self) -> bool:
        return self.job_state.cancelled or super()._cancel_requested()

    def _source_is_current(self) -> bool:
        """Only jobs based on a file probe have an input identity to check."""
        return True

    def run(self) -> None:
        """Install a successful encode only if both the source and destination still match."""
        partial = partial_path(self._output)
        try:
            if self._cancel_requested():
                raise CancelledError
            current = file_state(self._output, follow_symlinks=False)
            if self._cancel_requested():
                raise CancelledError
            if self._expected is not ... and current != self._expected:
                error = TARGET_CHANGED
            elif not self._source_is_current():
                error = SOURCE_CHANGED
            else:
                error = self._encode(partial)
                if not self._source_is_current():
                    error = SOURCE_CHANGED
            if error is None:
                error = move_into_place(partial, self._output, expected=current,
                                        cancelled=self._cancel_requested,
                                        source_is_current=self._source_is_current)
        except CancelledError:
            self.abort()
            error = CANCELLED
        except (OSError, VideoEditError) as exc:
            logger.warning("Video export to %s failed: %s", self._output, exc)
            error = str(exc) or type(exc).__name__
        except Exception as exc:  # noqa: BLE001 - the window waits for this signal
            logger.exception("Video export to %s failed", self._output)
            error = str(exc) or type(exc).__name__
        if error is not None:
            _discard_partial(partial)
            if self._cancel_requested():
                error = CANCELLED
            if error != CANCELLED:
                self.job_state.record(self._source, error=error)
            self.job_state.finish(error=error)
            self.done.emit(False, error)
            return
        self.job_state.record(self._source, output=self._output)
        self.job_state.finish(committed=True)
        self.done.emit(True, self._output)

    def _encode(self, partial: str) -> str | None:
        """Write the video to ``partial``; return None on success, else the error text."""
        raise NotImplementedError

    def _report(self, fraction: float) -> None:
        """Tell the window and Background Jobs how far the export is, once per percent."""
        percent = int(fraction * _PERCENT)
        if percent != self._percent:
            self._percent = percent
            self.job_state.progress(min(percent, _PERCENT), _PERCENT)
            self.progress.emit(percent)

    def _run_ffmpeg(self, command: list[str], drive: Callable[[subprocess.Popen], None],
                    **popen) -> str | None:
        """Run ``command`` while ``drive`` reads or feeds it; return None or the error text."""
        # stderr goes to a file: a pipe nobody reads fills up and stalls ffmpeg.
        with tempfile.TemporaryFile() as stderr:
            with self._process(command, stderr=stderr, **popen) as proc:
                drive(proc)
                if self._cancel_requested():
                    raise CancelledError
                code = proc.wait()
            if code == 0 or self._cancel_requested():
                return None
            stderr.seek(0)
            tail = stderr.read().decode("utf-8", "replace").strip()[-_STDERR_TAIL:]
        logger.warning("ffmpeg exited with %s: %s", code, tail)
        return tail or f"ffmpeg exited with {code}"


@dataclass(slots=True)
class _FrameReport:
    pending: int | None = None
    final: int | None = None

    def consume(self, line: str) -> None:
        if line.startswith("frame="):
            match = _FRAME_COUNT.fullmatch(line)
            self.pending = int(match[1]) if match else None
        elif line.startswith("progress="):
            self.final = self.pending if line == "progress=end" else None
            self.pending = None


class ExportWorker(FfmpegExportWorker):
    """Export the Video Edit tab's segments."""

    def __init__(self, source: str, output: str, segments: tuple[Segment, ...],
                 settings: VideoExportSettings, probe: ProbeResult, *,
                 preview: bool = False, expected: ExpectedDestination = ...) -> None:
        super().__init__(source, output, expected=expected)
        self._segments = segments
        self._settings = settings
        self._probe = probe
        self._preview = preview

    def _source_is_current(self) -> bool:
        return source_matches(self._source, self._probe.source_state)

    def _encode(self, partial: str) -> str | None:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            return NO_FFMPEG
        command = export_command(ffmpeg, self._source, partial, self._segments,
                                 self._settings, self._probe, preview=self._preview)
        try:
            return self._run_export(command)
        except OSError as exc:
            if exc.errno != errno.E2BIG and getattr(exc, "winerror", None) != 206:
                raise
        if self._cancel_requested():
            raise CancelledError
        # Many cuts can exceed the OS command line limit. The slash tells
        # ffmpeg to read this option's value from the file instead.
        index = command.index("-filter_complex")
        directory = tempfile.TemporaryDirectory()
        try:
            graph = Path(directory.name) / "filters.txt"
            graph.write_bytes(command[index + 1].encode("utf-8"))
            retry = [*command[:index], "-/filter_complex", str(graph), *command[index + 2:]]
            if not self._source_is_current():
                return SOURCE_CHANGED
            return self._run_export(retry)
        finally:
            with best_effort("remove the temporary ffmpeg filter graph", logger):
                directory.cleanup()

    def _run_export(self, command: list[str]) -> str | None:
        """A successful encode can still lack pictures when a cut precedes the first frame."""
        duration_s = output_duration_s(self._segments, self._settings.speed)
        report = _FrameReport()

        def follow_progress(proc: subprocess.Popen) -> None:
            for raw_line in proc.stdout:
                if self._cancel_requested():
                    return
                line = raw_line.strip()
                report.consume(line)
                fraction = progress_fraction(line, duration_s)
                if fraction is not None:
                    self._report(fraction)

        error = self._run_ffmpeg(command, follow_progress, stdout=subprocess.PIPE,
                                 stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                                 errors="replace")
        final_frames = report.final
        if error is not None or final_frames is None:
            return error
        expected = expected_frame_count(self._segments, self._settings, self._probe.fps)
        if expected is not None and final_frames < expected:
            return f"{_INCOMPLETE_VIDEO}{expected} frames, got {final_frames}."
        return None
