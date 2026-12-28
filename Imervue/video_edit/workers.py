"""Background ffmpeg runs: reading a source, and exporting a video.

Both run ffmpeg as a child process on a ``QThread`` and report back with one
terminal signal. :class:`FfmpegExportWorker` is what every video export shares;
:class:`ExportWorker` is the Video Edit tab's. An export writes to a temporary
file beside the target and moves it into place only when ffmpeg succeeds, so a
failed or cancelled run never leaves half a video or replaces an earlier one. ``abort`` stops the
child process; it only touches thread-safe state, so it may be called from
any thread.
"""
from __future__ import annotations

import logging
import os
import subprocess  # nosec B404  # runs the ffmpeg binary found by find_ffmpeg
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from concurrent.futures import CancelledError
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from Imervue.image.video_frames import find_ffmpeg
from Imervue.plugin.subprocess_util import terminate_process
from Imervue.system.best_effort import best_effort
from Imervue.video_edit.ffmpeg_command import (
    ProbeResult,
    VideoEditError,
    export_command,
    output_duration_s,
    parse_probe,
    probe_command,
    progress_fraction,
)
from Imervue.video_edit.project import Segment, VideoExportSettings
from Imervue.system.job_state import JobState

logger = logging.getLogger("Imervue.video_edit")

_PROBE_TIMEOUT_S = 30
_STDERR_TAIL = 600
_PERCENT = 100
# A file just written is often held for a moment by a virus scanner or the
# search indexer; moving the export over the target retries that long.
_MOVE_ATTEMPTS = 5
_MOVE_RETRY_S = 0.2
CANCELLED = "cancelled"
# done(False, TARGET_LOCKED): the target is open in another program.
TARGET_LOCKED = "target-locked"
NO_FFMPEG = "ffmpeg was not found: install imageio-ffmpeg or put ffmpeg on PATH"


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


def move_into_place(partial: str, output: str, *,
                    cancelled: Callable[[], bool] | None = None) -> str | None:
    """Replace the target unless cancelled, returning None or the reason it failed."""
    for attempt in range(_MOVE_ATTEMPTS):
        if cancelled and cancelled():
            return CANCELLED
        try:
            os.replace(partial, output)
            return None
        except PermissionError as exc:
            if attempt == _MOVE_ATTEMPTS - 1:
                logger.warning("The export target %s stays locked: %s", output, exc)
                return TARGET_LOCKED
            time.sleep(_MOVE_RETRY_S)
        except OSError as exc:
            logger.warning("Could not move the export into place: %s", exc)
            return str(exc)
    return TARGET_LOCKED


class ProbeWorker(QThread):
    """Run ``ffmpeg -i`` on a source and report its :class:`ProbeResult`."""

    # (path, ProbeResult or None, error text)
    done = Signal(str, object, str)

    def __init__(self, source: str) -> None:
        super().__init__()
        self._source = source

    def run(self) -> None:
        """Probe the source; a missing ffmpeg or a timeout is reported, never raised."""
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            self.done.emit(self._source, None, NO_FFMPEG)
            return
        try:
            result = subprocess.run(  # nosec B603  # fixed argv, no shell
                probe_command(ffmpeg, self._source), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=_PROBE_TIMEOUT_S,
                check=False, stdin=subprocess.DEVNULL, **_process_options())
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("Could not read %s: %s", self._source, exc)
            self.done.emit(self._source, None, str(exc))
            return
        except Exception as exc:  # noqa: BLE001 - the tab waits for this signal
            logger.exception("Reading %s failed", self._source)
            self.done.emit(self._source, None, str(exc))
            return
        probe = parse_probe(result.stderr)
        if not (probe.has_video or probe.has_audio):
            self.done.emit(self._source, None, result.stderr.strip()[-_STDERR_TAIL:])
            return
        self.done.emit(self._source, probe, "")


class FfmpegExportWorker(QThread):
    """One video export; ``progress`` carries 0-100, ``done`` (ok, path or error) ends it.

    A subclass says how to make the file in :meth:`_encode`.
    """

    progress = Signal(int)
    done = Signal(bool, str)

    def __init__(self, source: str, output: str) -> None:
        super().__init__()
        self._source = source
        self._output = output
        self._aborted = False
        self._percent = -1
        self._proc: subprocess.Popen | None = None
        # Background Jobs shows the export, its progress and result, and can cancel it.
        self.job_state = JobState([source])

    @property
    def output(self) -> str:
        """Where the finished video goes."""
        return self._output

    def abort(self) -> None:
        """Stop the export; the run then reports ``done(False, CANCELLED)``."""
        self._aborted = True
        self.job_state.request_cancel()
        terminate_process(self._proc)

    def _cancel_requested(self) -> bool:
        """Cancel from its own window, or from Background Jobs (which only asks)."""
        if not self._aborted and (self.job_state.cancelled or self.isInterruptionRequested()):
            self.abort()
        return self._aborted

    def run(self) -> None:
        """Encode to a temporary file, then move it over the target on success."""
        partial = partial_path(self._output)
        try:
            error = CANCELLED if self._cancel_requested() else self._encode(partial)
        except CancelledError:
            self.abort()
            error = CANCELLED
        except (OSError, VideoEditError) as exc:
            logger.warning("Video export to %s failed: %s", self._output, exc)
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 - the window waits for this signal
            logger.exception("Video export to %s failed", self._output)
            error = str(exc) or type(exc).__name__
        if self._cancel_requested():
            error = CANCELLED
        if error is None:
            error = move_into_place(partial, self._output, cancelled=self._cancel_requested)
        if error is not None:
            with best_effort("delete the partial video", logger):
                Path(partial).unlink(missing_ok=True)
            if error != CANCELLED:
                self.job_state.record(self._source, error=error)
            self.job_state.finish(error=error)
            self.done.emit(False, error)
            return
        self.job_state.record(self._source, output=self._output)
        self.job_state.finish()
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
            self._proc = subprocess.Popen(  # nosec B603  # fixed argv, no shell
                command, stderr=stderr, **popen, **_process_options())
            try:
                drive(self._proc)
                code = self._proc.wait()
            finally:
                terminate_process(self._proc)
            if code == 0 or self._aborted:
                return None
            stderr.seek(0)
            tail = stderr.read().decode("utf-8", "replace").strip()[-_STDERR_TAIL:]
        logger.warning("ffmpeg exited with %s: %s", code, tail)
        return tail or f"ffmpeg exited with {code}"


class ExportWorker(FfmpegExportWorker):
    """Export the Video Edit tab's segments."""

    def __init__(self, source: str, output: str, segments: tuple[Segment, ...],
                 settings: VideoExportSettings, probe: ProbeResult) -> None:
        super().__init__(source, output)
        self._segments = segments
        self._settings = settings
        self._probe = probe

    def _encode(self, partial: str) -> str | None:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            return NO_FFMPEG
        command = export_command(ffmpeg, self._source, partial, self._segments,
                                 self._settings, self._probe)
        return self._run_ffmpeg(command, self._follow_progress, stdout=subprocess.PIPE,
                                stdin=subprocess.DEVNULL, text=True,
                                encoding="utf-8", errors="replace")

    def _follow_progress(self, proc: subprocess.Popen) -> None:
        """Read ffmpeg's own progress lines until it ends or the export is cancelled."""
        duration_s = output_duration_s(self._segments, self._settings.speed)
        for line in proc.stdout:
            if self._cancel_requested():
                return
            fraction = progress_fraction(line, duration_s)
            if fraction is not None:
                self._report(fraction)
