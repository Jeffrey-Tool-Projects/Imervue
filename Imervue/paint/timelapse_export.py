"""Encode a recorded Paint time-lapse in the background.

The frames go straight from the recording into ffmpeg's standard input, so
nothing but the finished file is written. Writing beside the target, moving
it into place, progress, cancelling and Background Jobs are those of every
video export (:class:`Imervue.video_edit.workers.FfmpegExportWorker`).
"""
from __future__ import annotations

import subprocess  # nosec B404  # only its pipe constants; the shared worker runs ffmpeg
import tempfile
from pathlib import Path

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
from Imervue.video_edit.workers import NO_FFMPEG, FfmpegExportWorker

__all__ = ["TimelapseExportWorker"]


class TimelapseExportWorker(FfmpegExportWorker):
    """Export *store* to *output*; the recording's files stay until it is done."""

    def __init__(self, store: TimelapseStore, output: str, settings: TimelapseSettings) -> None:
        super().__init__(output, output)
        self._store = store
        self._settings = settings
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
                palette.write_bytes(gif_palette(self._store))
            command = encode_command(ffmpeg, partial, size, self._settings, str(palette))
            return self._run_ffmpeg(command, self._feed, stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL)

    def _feed(self, proc: subprocess.Popen) -> None:
        """Send every frame, then end the input: only then does ffmpeg finish the file."""
        total = self._settings.frames
        try:
            with proc.stdin as pipe:
                for sent, frame in enumerate(video_frames(self._store, self._settings), 1):
                    if self._cancel_requested():
                        return
                    pipe.write(frame)
                    self._report(sent / total)
        except OSError:
            # ffmpeg ended early (or was stopped): its exit code and message say why.
            if proc.wait() == 0 and not self._cancel_requested():
                raise
