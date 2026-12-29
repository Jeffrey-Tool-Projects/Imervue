"""Encode a recorded Paint time-lapse in the background.

The frames go straight from the recording into ffmpeg's standard input, so
nothing but the finished file is written. While it grows, the room left on the
disk is compared with what the rest will need. Writing beside the target,
moving it into place, progress, cancelling and Background Jobs are those of
every video export (:class:`Imervue.video_edit.workers.FfmpegExportWorker`).
"""
from __future__ import annotations

import subprocess  # nosec B404  # only its pipe constants; the shared worker runs ffmpeg
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Signal

from Imervue.image.video_frames import find_ffmpeg
from Imervue.paint.timelapse_store import TimelapseStore
from Imervue.paint.timelapse_video import (
    FORMAT_GIF,
    TimelapseSettings,
    encode_command,
    gif_palette,
    output_size,
    video_frames,
)
from Imervue.plugin.subprocess_util import terminate_process
from Imervue.system.disk_space import free_bytes
from Imervue.video_edit.file_state import ExpectedDestination
from Imervue.video_edit.workers import NO_FFMPEG, FfmpegExportWorker

__all__ = ["DISK_FULL", "TimelapseExportWorker"]

# done(False, DISK_FULL): there was no room for the rest of the video.
DISK_FULL = "the disk is full"
# What ffmpeg says on every system when a write finds no room.
_NO_SPACE = "No space left on device"
_LOOK_EVERY_S = 1.0
# Before this much is written its size says little about the rest.
_TELLING_FRACTION = 0.05
# With less than this left, and more than that to come, the export gives up.
_HOPELESS_BYTES = 128 * 1024 * 1024


class TimelapseExportWorker(FfmpegExportWorker):
    """Export *store* to *output*; the recording's files stay until it is done."""

    #: (bytes still needed, bytes free), once, when the disk looks too small for the rest.
    low_space = Signal(object, object)

    def __init__(self, store: TimelapseStore, output: str, settings: TimelapseSettings, *,
                 expected: ExpectedDestination = ...) -> None:
        super().__init__(output, output, expected=expected)
        self._store = store
        self._settings = settings
        self._look_at = 0.0
        self._warned = False
        self._no_room = False
        store.acquire()

    def reads(self, store: TimelapseStore | None) -> bool:
        """Whether *store* is the recording this export is made from."""
        return store is self._store

    def run(self) -> None:
        """Encode, then let go of the recording whatever came of it."""
        try:
            super().run()
        finally:
            self._store.release()

    def _encode(self, partial: str) -> str | None:
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            return NO_FFMPEG
        size = output_size(self._store.canvas_size, self._settings.side)
        with tempfile.TemporaryDirectory(prefix="imervue_palette_") as folder:
            palette = Path(folder) / "palette.png"
            if self._settings.fmt == FORMAT_GIF:
                palette.write_bytes(gif_palette(self._store, cancelled=self._cancel_requested))
            command = encode_command(ffmpeg, partial, size, self._settings, str(palette))
            error = self._run_ffmpeg(command, lambda proc: self._feed(proc, partial),
                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        return DISK_FULL if self._no_room or _NO_SPACE in (error or "") else error

    def _feed(self, proc: subprocess.Popen, partial: str) -> None:
        """Send every frame, then end the input: only then does ffmpeg finish the file."""
        total = self._settings.frames
        try:
            with proc.stdin as pipe:
                frames = video_frames(self._store, self._settings, cancelled=self._cancel_requested)
                for sent, frame in enumerate(frames, 1):
                    if self._cancel_requested():
                        return
                    pipe.write(frame)
                    self._report(sent / total)
                    if not self._room_for_rest(partial, sent / total):
                        self._no_room = True
                        terminate_process(proc)
                        return
        except OSError:
            # ffmpeg ended early (or was stopped): its exit code and message say why.
            if proc.wait() == 0 and not self._cancel_requested():
                raise

    def _room_for_rest(self, partial: str, fraction: float) -> bool:
        """Look at the disk now and then: warn once when it runs short, False when hopeless."""
        now = time.monotonic()
        if now < self._look_at or fraction < _TELLING_FRACTION:
            return True
        self._look_at = now + _LOOK_EVERY_S
        target = Path(partial)
        free = free_bytes(target.parent)
        written = target.stat().st_size if target.exists() else 0
        needed = round(written / fraction * (1 - fraction))
        if free is None or needed <= free:
            return True
        if not self._warned:
            self._warned = True
            self.low_space.emit(needed, free)
        return free >= _HOPELESS_BYTES
