"""Check the filter bar's Missing count without blocking searches on file I/O."""
from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Sequence
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot

from Imervue.image.browser_state_index import (
    ImageMeta, ImageMetadataIndex, MetadataRead, read_image_stat,
)

logger = logging.getLogger("Imervue.missing")

# Above this many rows the Missing menu stays available without a count.
MISSING_CHECK_LIMIT = 3000
_DEBOUNCE_MS = 100


def _check(paths: Sequence[str], cancelled: Event | None = None) -> tuple[int, list[ImageMeta]]:
    """Check each path once, counting every occurrence of a confirmed absence."""
    count = 0
    stats = []
    for path, copies in Counter(paths).items():
        if cancelled is not None and cancelled.is_set():
            break
        if not path:
            continue
        try:
            stats.append(read_image_stat(path))
        except FileNotFoundError:
            count += copies
        except (OSError, ValueError):
            # Inaccessible and invalid paths are also kept by Remove missing.
            continue
    return count, stats


def missing_count(paths: list[str], *, limit: int = MISSING_CHECK_LIMIT) -> int | None:
    """Count confirmed absences synchronously, or return None above the row limit."""
    return None if len(paths) > limit else _check(paths)[0]


class _Signals(QObject):
    done = Signal(object, object, object)


class _CheckFiles(QRunnable):
    def __init__(self, paths: tuple[str, ...]):
        super().__init__()
        self.paths = paths
        self.cancelled = Event()
        self.finished = Event()
        self.signals = _Signals()

    def run(self) -> None:
        """Always free the slot for a newer request, even on a worker failure."""
        try:
            count, stats = _check(self.paths, self.cancelled)
        except Exception:  # noqa: BLE001 - leave the menu available and drain the queue
            logger.exception("Checking for missing photos failed")
            count, stats = None, []
        self.finished.set()
        self.signals.done.emit(self.cancelled, count, stats)
        self.signals.deleteLater()


class MissingScan(QObject):
    """Keep one active scan and debounce the latest folder snapshot on the GUI thread."""

    count_ready = Signal(object)

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_DEBOUNCE_MS)
        self._timer.timeout.connect(self._start)
        self._active: _CheckFiles | None = None
        self._rows: tuple[str, ...] = ()
        self._index: ImageMetadataIndex | None = None
        self._snapshot: MetadataRead | None = None
        self._pending = False
        parent.destroyed.connect(self._close)

    @property
    def is_idle(self) -> bool:
        """Whether the current check and any pending replacement have drained."""
        return self._active is None and not self._pending

    def request(self, paths: list[str], index: ImageMetadataIndex | None) -> None:
        """Reuse a running check for identical rows, but refresh completed checks."""
        if index is not None:
            index.retain_recoveries(paths)
        if not paths or len(paths) > MISSING_CHECK_LIMIT:
            if index is not None:
                index.observe_presence([], snapshot={})
            self.reset(len(paths))
            return
        rows = tuple(paths)
        changed = rows != self._rows
        worker = self._active
        if (not changed and worker is not None
                and not worker.cancelled.is_set() and not worker.finished.is_set()):
            if index is not self._index:
                # The count still applies to these rows. The metadata belongs to another index.
                self._snapshot = None
            self._index = index
            return
        self.cancel()
        self._rows = rows
        self._index = index
        self._pending = True
        self._timer.start()
        if changed:
            self.count_ready.emit(0)

    def cancel(self) -> None:
        """Invalidate even a result already queued for delivery, without waiting for I/O."""
        self._timer.stop()
        self._pending = False
        self._rows = ()
        self._index = None
        self._snapshot = None
        if self._active is not None:
            self._active.cancelled.set()

    def reset(self, total: int) -> None:
        """No check is needed for an empty, oversized or just-checked list."""
        self.cancel()
        self.count_ready.emit(None if total > MISSING_CHECK_LIMIT else 0)

    @Slot()
    def _close(self) -> None:
        self.cancel()
        self._active = None

    @Slot()
    def _start(self) -> None:
        if self._active is not None or not self._pending or self._timer.isActive():
            return
        self._pending = False
        if self._index is not None:
            self._snapshot = self._index.begin_read(self._rows, prime=False)
        worker = self._active = _CheckFiles(self._rows)
        worker.signals.done.connect(self._finished, Qt.ConnectionType.QueuedConnection)
        try:
            QThreadPool.globalInstance().start(worker)
        except RuntimeError:
            logger.exception("Could not start the missing photo check")
            worker.signals.deleteLater()
            self._active = None
            self._index = None
            self._snapshot = None
            self.count_ready.emit(None)

    @Slot(object, object, object)
    def _finished(self, token: Event, count: int | None, stats: list[ImageMeta]) -> None:
        if self._active is None or token is not self._active.cancelled:
            return
        self._active = None
        if token.is_set():
            self._start()
            return
        if self._index is not None and self._snapshot is not None:
            self._index.finish_read(self._snapshot, stats)
        self._index = None
        self._snapshot = None
        self.count_ready.emit(count)
