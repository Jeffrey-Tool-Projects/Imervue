"""Read missing list sort keys without decoding thumbnail pixels."""
from __future__ import annotations

import os
from dataclasses import dataclass
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Signal

from Imervue.gui.image_list_values import logger
from Imervue.image.dimensions import image_dimensions
from Imervue.image.read_errors import IMAGE_READ_ERRORS


@dataclass(frozen=True, slots=True)
class _SortValues:
    path: str
    width: int | None = None
    height: int | None = None
    size_kb: float | None = None
    mtime: float | None = None
    missing: bool | None = None


def _read_values(path: str, resolution: bool) -> _SortValues:
    try:
        if resolution:
            width, height = image_dimensions(path) or (None, None)
            return _SortValues(path, width, height, missing=False if width else None)
        stat = os.stat(path)
        return _SortValues(path, size_kb=stat.st_size / 1024, mtime=stat.st_mtime, missing=False)
    except (FileNotFoundError, NotADirectoryError):
        return _SortValues(path, missing=True)
    except IMAGE_READ_ERRORS:
        return _SortValues(path)
    except Exception:  # noqa: BLE001 - a broken decoder must not strand the other rows
        logger.exception("Failed to read list sort metadata for %s", path)
        return _SortValues(path)


class _SortSignals(QObject):
    done = Signal(object, object)


class _SortWorker(QRunnable):
    """Scan one immutable batch, checking for cancellation between files."""

    def __init__(self, paths: tuple[str, ...], *, resolution: bool):
        super().__init__()
        self.paths = paths
        self.resolution = resolution
        self.cancelled = Event()
        self.signals = _SortSignals()

    def run(self) -> None:
        """Always notify the model so it can start a superseding request."""
        values = []
        try:
            for path in self.paths:
                if self.cancelled.is_set():
                    break
                values.append(_read_values(path, self.resolution))
        finally:
            self.signals.done.emit(self.cancelled, tuple(values))
            self.signals.deleteLater()
