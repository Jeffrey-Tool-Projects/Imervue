"""Write a detached video frame while the player and editor keep running."""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QThread
from PySide6.QtGui import QImage

from Imervue.plugin.worker_retirement import retire_workers
from Imervue.video_edit import snapshot
from Imervue.video_edit.ffmpeg_command import snapshot_name

logger = logging.getLogger("Imervue.video_edit")


def save_frame(frame: QImage, source: Path, position_ms: int) -> tuple[bool, str]:
    """Return success and the saved or attempted path for either workspace save mode."""
    try:
        return True, str(snapshot.save_snapshot(frame, source, position_ms))
    except OSError as exc:
        return False, exc.filename or str(source.with_name(snapshot_name(source.stem, position_ms)))


class SnapshotJob(QThread):
    """Own the pixels captured at click time until the PNG has been written."""

    def __init__(self, frame: QImage, source: Path, position_ms: int) -> None:
        super().__init__()
        self._frame = frame.copy()
        self._source = source
        self._position_ms = position_ms
        self.result = False, str(source.with_name(snapshot_name(source.stem, position_ms)))

    def start_for(self, owner: QObject, completed: Callable[[SnapshotJob], None]) -> None:
        """Join off the GUI thread, including when the window closes mid-save."""
        self.start()
        # Register immediately so even an explicit process exit drains the save.
        retire_workers(owner, [self], lambda: completed(self), cancel=False)

    def run(self) -> None:
        """Encode once and leave a failure result even for an unexpected encoder error."""
        try:
            self.result = save_frame(self._frame, self._source, self._position_ms)
        except Exception:  # noqa: BLE001 - the worker must always return a result
            logger.exception("Could not save a frame from %s", self._source)
