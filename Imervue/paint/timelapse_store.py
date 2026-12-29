"""The recorded changes of a Paint time-lapse, kept in a temporary folder on disk.

A recording is the canvas as it was when it started, then one entry per
change: the pixels that differ, as a small PNG in one append-only file, how
much drawing the change stands for and when it was made. Hours of painting stay small that
way, and any moment can be rebuilt at the full canvas size by laying the
changes over each other (:meth:`TimelapseStore.replay`).

Pure: no Qt. :meth:`TimelapseStore.append` runs on the recorder's writer
thread and :meth:`TimelapseStore.replay` on the export's.
"""
from __future__ import annotations

import io
import logging
import shutil
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import CancelledError
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image

from Imervue.system.best_effort import best_effort

logger = logging.getLogger("Imervue.paint.timelapse")

FOLDER_PREFIX = "imervue_timelapse_"
_LOG_NAME = "changes.bin"
# A crash leaves its folder behind; one untouched this long belongs to nobody.
_STALE_AFTER_S = 7 * 24 * 3600
# Recording stops before it fills the disk the system also runs from, and
# :attr:`TimelapseStore.low_on_space` says so well before that.
MIN_FREE_BYTES = 512 * 1024 * 1024
LOW_FREE_BYTES = 2 * 1024 * 1024 * 1024
#: The error of a recording that stopped for want of room.
DISK_ALMOST_FULL = "the disk is almost full"
_FREE_CHECK_BYTES = 16 * 1024 * 1024
_OPAQUE = 255
# How large a picture's JPEG is, in bytes per pixel: measured on a copy this size.
_DETAIL_SIDE = 1280
_DETAIL_QUALITY = 90
_COMMON_DETAIL = 0.4


@dataclass(frozen=True, slots=True)
class BrushMark:
    """Where the brush was, in canvas pixels, and how wide."""

    x: float
    y: float
    radius: float


@dataclass(frozen=True, slots=True)
class Change:
    """One recorded change: its pixels in the file, its place, its share of the drawing and
    the painting time, in seconds since the start, at which it was made."""

    offset: int
    size: int
    corner: tuple[int, int]
    canvas: tuple[int, int]
    length: float
    at: float
    brush: BrushMark | None = None


def on_paper(rgba: np.ndarray) -> np.ndarray:
    """Lay straight-alpha RGBA pixels over white; video has no transparency."""
    alpha = rgba[..., 3:].astype(np.uint16)
    if alpha.min(initial=_OPAQUE) == _OPAQUE:
        return rgba[..., :3].copy()
    mixed = rgba[..., :3] * alpha + _OPAQUE * (_OPAQUE - alpha)
    return ((mixed + _OPAQUE // 2) // _OPAQUE).astype(np.uint8)


def changed_box(old: np.ndarray, new: np.ndarray) -> tuple[int, int, int, int] | None:
    """``(x, y, width, height)`` around the pixels that differ, or None when none do."""
    differs = (old != new).any(axis=2)
    rows = np.flatnonzero(differs.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(differs.any(axis=0))
    x, y = int(cols[0]), int(rows[0])
    return x, y, int(cols[-1]) - x + 1, int(rows[-1]) - y + 1


def picture_detail(rgb: np.ndarray) -> float:
    """Bytes a pixel of *rgb* takes in a good JPEG: little for flat colours, more for texture."""
    picture = Image.fromarray(rgb)
    picture.thumbnail((_DETAIL_SIDE, _DETAIL_SIDE), Image.Resampling.BOX)
    packed = io.BytesIO()
    picture.save(packed, format="JPEG", quality=_DETAIL_QUALITY)
    return packed.tell() / (picture.width * picture.height)


def remove_stale_recordings(parent: str | None = None) -> int:
    """Delete recordings a crashed session left behind; returns how many."""
    removed = 0
    oldest = time.time() - _STALE_AFTER_S
    for folder in Path(parent or tempfile.gettempdir()).glob(f"{FOLDER_PREFIX}*"):
        with best_effort("remove a leftover time-lapse recording", logger):
            log = folder / _LOG_NAME
            if (log if log.exists() else folder).stat().st_mtime < oldest:
                shutil.rmtree(folder)
                removed += 1
    return removed


class TimelapseStore:
    """An append-only record of canvas changes that can be played back."""

    def __init__(self, parent: str | None = None) -> None:
        self.folder = Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX, dir=parent))
        self._path = self.folder / _LOG_NAME
        self._path.touch()
        self.changes: list[Change] = []
        #: Whether the disk had little room left when it was last looked at.
        self.low_on_space = False
        #: :func:`picture_detail` of the finished canvas, once the recording is complete.
        self.detail = _COMMON_DETAIL
        self._canvas: np.ndarray | None = None
        self._written = 0
        self._change_bytes: dict[float, float] = {}
        self._next_free_check = 0
        self._lock = Lock()
        self._users = 0
        self._retired = False

    # ---- writing ---------------------------------------------------------

    def append(self, patch: np.ndarray, corner: tuple[int, int], canvas: tuple[int, int], *,
               length: float = 0.0, at: float = 0.0, brush: BrushMark | None = None) -> bool:
        """Record RGBA *patch* at *corner* of a ``(width, height)`` *canvas*.

        *length* is how much drawing it stands for, *at* the painting time it was made at.

        Returns False, recording nothing, when no pixel changed. The first
        patch, and the first after the canvas changed size, must cover it all.
        """
        paper = on_paper(patch)
        height, width = paper.shape[:2]
        if self._canvas is None or self._canvas.shape[1::-1] != canvas:
            if (width, height) != canvas:
                raise ValueError("a new canvas size needs the whole canvas")
            self._write(paper, (0, 0), canvas, length, at, brush)
            self._canvas = paper
            return True
        x, y = corner
        view = self._canvas[y:y + height, x:x + width]
        box = changed_box(view, paper)
        if box is None:
            return False
        dx, dy, w, h = box
        piece = paper[dy:dy + h, dx:dx + w]
        self._write(piece, (x + dx, y + dy), canvas, length, at, brush)
        view[dy:dy + h, dx:dx + w] = piece
        return True

    def _write(self, pixels: np.ndarray, corner: tuple[int, int], canvas: tuple[int, int],
               length: float, at: float, brush: BrushMark | None) -> None:
        if self._written >= self._next_free_check:
            free = shutil.disk_usage(self.folder).free
            self.low_on_space = free < LOW_FREE_BYTES
            if free < MIN_FREE_BYTES:
                raise OSError(DISK_ALMOST_FULL)
            self._next_free_check = self._written + _FREE_CHECK_BYTES
        packed = io.BytesIO()
        Image.fromarray(pixels).save(packed, format="PNG", compress_level=1)
        with self._path.open("ab") as log:
            log.write(packed.getbuffer())
        size = packed.tell()
        self.changes.append(
            Change(self._written, size, corner, canvas, float(length), float(at), brush))
        self._written += size
        self._change_bytes.clear()

    def finish(self) -> None:
        """Nothing more is coming: let go of the writer's copy of the canvas."""
        if self._canvas is not None:
            with best_effort("estimate time-lapse picture detail", logger):
                self.detail = picture_detail(self._canvas)
        self._canvas = None

    # ---- reading ---------------------------------------------------------

    @property
    def canvas_size(self) -> tuple[int, int] | None:
        """``(width, height)`` of the canvas at the end, or None before the first entry."""
        return self.changes[-1].canvas if self.changes else None

    @property
    def seconds(self) -> float:
        """The painting time the entries cover: when the last one was made."""
        return self.changes[-1].at if self.changes else 0.0

    def change_bytes(self, limit: float) -> float:
        """Sum patch sizes after the starting canvas, capped at *limit* per patch."""
        if limit not in self._change_bytes:
            self._change_bytes[limit] = sum(
                min(change.size, limit) for change in islice(self.changes, 1, None))
        return self._change_bytes[limit]

    def replay(self, stops: Iterable[int], *,
               cancelled: Callable[[], bool] | None = None) -> Iterator[np.ndarray]:
        """Yield the canvas as it was after ``stop`` entries, for each rising *stops*.

        The yielded RGB array is reused: copy it to keep it. A cancellation
        raises CancelledError between patches, even within a single frame.
        """
        canvas = np.empty((0, 0, 3), dtype=np.uint8)
        done = 0
        with self._path.open("rb") as log:
            for stop in stops:
                for index in range(done, stop):
                    if cancelled and cancelled():
                        raise CancelledError
                    canvas = self._lay(log, self.changes[index], canvas)
                done = max(done, stop)
                yield canvas

    @staticmethod
    def _lay(log, change: Change, canvas: np.ndarray) -> np.ndarray:
        log.seek(change.offset)
        with Image.open(io.BytesIO(log.read(change.size))) as image:
            pixels = np.asarray(image.convert("RGB"))
        height, width = pixels.shape[:2]
        if canvas.shape[1::-1] != change.canvas:
            return pixels.copy()
        x, y = change.corner
        canvas[y:y + height, x:x + width] = pixels
        return canvas

    # ---- lifetime --------------------------------------------------------

    def acquire(self) -> None:
        """Keep the files until :meth:`release`, even once the recording is dropped."""
        with self._lock:
            self._users += 1

    def release(self) -> None:
        """End one :meth:`acquire`; the last one deletes a dropped recording."""
        with self._lock:
            self._users -= 1
            delete = self._retired and self._users <= 0
        if delete:
            self._delete()

    def retire(self) -> None:
        """Drop the recording: delete its files now, or when the last reader is done."""
        with self._lock:
            self._retired = True
            delete = self._users <= 0
        if delete:
            self._delete()

    def _delete(self) -> None:
        with best_effort("delete a time-lapse recording", logger):
            shutil.rmtree(self.folder)
