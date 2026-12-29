"""Watch a Paint document and record its changes for a time-lapse video.

The document says which pixels changed; the recorder gathers those boxes and
now and then copies just that part of the flattened canvas, which a writer
thread compresses and stores (:mod:`Imervue.paint.timelapse_store`). How
often follows how far the pen has travelled, not the clock: a long stroke is
caught several times on its way, thousands of tiny ones share an entry, and a
pause records nothing.

Pure: no Qt. The workspace calls :meth:`TimelapseRecorder.capture` from a
timer for what is left between those steps.
"""
from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import TYPE_CHECKING, NamedTuple

from Imervue.paint.timelapse_store import BrushMark, TimelapseStore

if TYPE_CHECKING:
    import numpy as np

    from Imervue.paint.document import PaintDocument
    from Imervue.paint.document_composite import DamageBox

logger = logging.getLogger("Imervue.paint.timelapse")

# Pen travel, in canvas pixels, between two entries of one stroke: a hundredth
# of the diagonal, so big canvases are not caught more often than small ones.
_STEPS_PER_DIAGONAL = 100
_MIN_STEP = 24.0
# Two changes are kept apart when the box around both is this much bigger than
# they are, like the end of one stroke and the start of the next.
_WASTEFUL_UNION = 2
_SMALL_AREA = 64 * 64
# What a dab counts for when the pen barely moves (stippling).
_DAB_LENGTH = 4.0
# Whole-canvas copies (undo, a layer change) while the pen is working.
_WHOLE_INTERVAL_S = 0.25
#: A pause longer than this counts as this long in the painting time.
LONGEST_PAUSE_S = 2.0
# Copies waiting for the writer. Past this, changes gather until it catches up.
_MAX_BACKLOG_BYTES = 128 * 1024 * 1024


class _Snapshot(NamedTuple):
    patch: np.ndarray
    corner: tuple[int, int]
    size: tuple[int, int]
    length: float
    at: float
    mark: BrushMark | None


def _union(a: DamageBox, b: DamageBox) -> DamageBox:
    if a is None or b is None:
        return a or b
    x0, y0 = min(a[0], b[0]), min(a[1], b[1])
    x1, y1 = max(a[0] + a[2], b[0] + b[2]), max(a[1] + a[3], b[1] + b[3])
    return x0, y0, x1 - x0, y1 - y0


def _far_apart(a: DamageBox, b: DamageBox) -> bool:
    """Whether one box around *a* and *b* would be mostly canvas neither of them changed."""
    if a is None or b is None:
        return False
    _x, _y, width, height = _union(a, b)
    return width * height > _WASTEFUL_UNION * (a[2] * a[3] + b[2] * b[3]) + _SMALL_AREA


class TimelapseRecorder:
    """Copies what changes on one document at a time into a :class:`TimelapseStore`."""

    def __init__(self, store: TimelapseStore, *,
                 travel: Callable[[], float] = lambda: 0.0,
                 brush: Callable[[], BrushMark | None] = lambda: None,
                 on_change: Callable[[], None] = lambda: None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """*travel* is the pen's total way so far, *brush* where it is now.

        *on_change* is told that something waits for :meth:`capture`.
        """
        self.store = store
        #: Why recording ended early ("" while all is well).
        self.error = ""
        #: Painting time so far, without the pauses.
        self.seconds = 0.0
        self._travel, self._brush = travel, brush
        self._on_change, self._clock = on_change, clock
        self._document: PaintDocument | None = None
        self._unwatch: Callable[[], None] | None = None
        # None once stopped: the last entry is then stored on the caller's thread.
        self._writer: ThreadPoolExecutor | None = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="timelapse")
        self._deferred: _Snapshot | None = None
        self._lock = Lock()
        self._backlog = 0
        self._size: tuple[int, int] | None = None
        self._step = _MIN_STEP
        self._last_travel = travel()
        self._last_change = clock()
        self._last_whole = -math.inf
        self._forget_pending()

    def _forget_pending(self) -> None:
        self._box: DamageBox = None
        self._whole = False
        self._length = 0.0
        self._mark: BrushMark | None = None

    @property
    def pending(self) -> bool:
        """Whether a change waits to be captured."""
        return self._whole or self._box is not None

    @property
    def writing(self) -> bool:
        """Whether the writer may still report a failure for the last capture."""
        with self._lock:
            return self._backlog > 0 or self._deferred is not None

    @property
    def paused(self) -> bool:
        """A paused recording keeps its document but no longer observes edits."""
        return self._document is not None and self._unwatch is None

    # ---- following a document --------------------------------------------

    def watch(self, document: PaintDocument) -> None:
        """Follow *document* from now on, starting with the whole canvas as it is."""
        if self.paused:
            self._document = document
            return
        if self._unwatch is not None:
            self._flush_and_detach()
        self._document = document
        self._attach()

    def _attach(self) -> None:
        self._unwatch = self._document.watch_damage(self._on_damage)
        self._whole = True
        self.capture()

    def _flush_and_detach(self) -> None:
        self._unwatch()
        self._unwatch = None
        self.capture(detaching=True)
        self._forget_pending()

    def set_paused(self, paused: bool) -> None:
        """Freeze at the last stroke or resume with the current canvas in one step."""
        if self._document is None or paused == self.paused:
            return
        if paused:
            self._flush_and_detach()
        else:
            self._last_change, self._last_travel = self._clock(), self._travel()
            self._attach()

    def _on_damage(self, box: DamageBox) -> None:
        """Note a change; first capture the earlier ones when enough has gathered."""
        now, travel = self._clock(), self._travel()
        # Never from a whole-canvas change: its caller may not be done with it.
        if box is not None and self._enough_gathered(box, now):
            self.capture()
        self.seconds += min(max(0.0, now - self._last_change), LONGEST_PAUSE_S)
        moved = max(0.0, travel - self._last_travel)
        self._last_change, self._last_travel = now, travel
        if box is None:
            self._whole = True
            self._length = max(self._length + moved, self._step)
        else:
            self._box = _union(self._box, box)
            self._length += max(moved, _DAB_LENGTH)
        if box is not None or moved:
            self._mark = self._brush()
        self._on_change()

    def _enough_gathered(self, box: tuple[int, int, int, int], now: float) -> bool:
        if self._whole:
            return now - self._last_whole >= _WHOLE_INTERVAL_S
        return self._length >= self._step or _far_apart(self._box, box)

    # ---- capturing -------------------------------------------------------

    def capture(self, *, detaching: bool = False) -> bool:
        """Hand the changed part of the canvas to the writer; False when it stays pending."""
        if not self.pending or self.error or self._document is None:
            return False
        frame = self._document.composite()
        if frame is None:
            return False
        patch, corner = self._changed_part(frame)
        with self._lock:
            full = self._backlog > 0 and self._backlog + patch.nbytes > _MAX_BACKLOG_BYTES
            defer = full or self._deferred is not None
            if defer and not detaching:
                return False
            if not defer:
                self._backlog += patch.nbytes
        if patch.shape[1::-1] == self._size:
            self._last_whole = self._clock()
        job = _Snapshot(patch.copy(), corner, self._size, self._length, self.seconds, self._mark)
        self._forget_pending()
        if self._writer is None:
            self._store(job)
        elif defer:
            self._defer(job)
        else:
            self._writer.submit(self._store, job)
        return True

    def _defer(self, job: _Snapshot) -> None:
        """Keep one last snapshot while the writer drains. Each reattachment starts whole."""
        with self._lock:
            if self._deferred is not None:
                self._deferred = job._replace(length=self._deferred.length + job.length)
                return
            self._deferred = job
        self._writer.submit(self._store_deferred)

    def _store_deferred(self) -> None:
        with self._lock:
            job, self._deferred = self._deferred, None
            self._backlog += job.patch.nbytes
        self._store(job)

    def _changed_part(self, frame: np.ndarray) -> tuple[np.ndarray, tuple[int, int]]:
        size = frame.shape[1], frame.shape[0]
        if size != self._size:
            self._size = size
            self._step = max(_MIN_STEP, math.hypot(*size) / _STEPS_PER_DIAGONAL)
            self._whole = True
        if self._whole or self._box is None:
            return frame, (0, 0)
        x, y, width, height = self._box
        return frame[y:y + height, x:x + width], (x, y)

    def _store(self, job: _Snapshot) -> None:
        """Writer thread: store one entry; the first failure ends the recording."""
        try:
            if not self.error:
                self.store.append(job.patch, job.corner, job.size, length=job.length,
                                  at=job.at, brush=job.mark)
        except (OSError, ValueError, MemoryError) as exc:
            logger.warning("The time-lapse recording stopped: %s", exc)
            self.error = str(exc) or type(exc).__name__
        finally:
            with self._lock:
                self._backlog -= job.patch.nbytes

    def stop(self) -> None:
        """Record what is left and stop following; the store is complete afterwards."""
        if self._unwatch is not None:
            self._unwatch()
            self._unwatch = None
        if self._writer is not None:
            self._writer.shutdown(wait=True)
            self._writer = None
        self.capture()
        self._document = None
        self.store.finish()
