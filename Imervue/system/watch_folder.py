"""Watched-folder automation — apply an action to images as they arrive.

Compare complete snapshots of one folder or an optional subtree. New photos
reach the UI as one sorted group and optionally an individual file processor.
"""
from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from Imervue.image.formats import STILL_IMAGE_EXTENSIONS
from Imervue.system.image_listing import list_images

logger = logging.getLogger("Imervue.watch_folder")

_DEBOUNCE_MS = 500
_FILE_SHARE_READ = 0x01
_FILE_SHARE_DELETE = 0x04
_ERROR_SHARING_VIOLATION = 32
# Every still format the viewer opens: camera RAW above all, what a tethered
# camera drops into the folder.
DEFAULT_EXTENSIONS: frozenset[str] = STILL_IMAGE_EXTENSIONS


def has_active_writer(path: str) -> bool:
    """Check for a Windows sharing conflict with a writer still holding the photo."""
    if sys.platform != "win32":
        return False
    import _winapi

    try:
        handle = _winapi.CreateFile(
            path, _winapi.GENERIC_READ, _FILE_SHARE_READ | _FILE_SHARE_DELETE,
            0, _winapi.OPEN_EXISTING, 0, 0,
        )
    except OSError as exc:
        if exc.winerror == _ERROR_SHARING_VIOLATION:
            return True
        raise
    _winapi.CloseHandle(handle)
    return False


def is_image(path: str, extensions: Iterable[str] = DEFAULT_EXTENSIONS) -> bool:
    """True when *path* has an image extension in *extensions*."""
    return Path(path).suffix.lower() in set(extensions)


def _raise_scan_error(error: OSError) -> None:
    raise error


def scan_images(root: str, extensions: Iterable[str] = DEFAULT_EXTENSIONS, *,
                recursive: bool = False, strict: bool = False) -> set[str]:
    """List visible photos under *root*, optionally rejecting incomplete scans."""
    return set(list_images(root, extensions, recursive=recursive,
                           on_error=_raise_scan_error if strict else None))


def select_new(seen: Iterable[str], current: Iterable[str]) -> list[str]:
    """Image paths present in *current* but not yet *seen*, sorted."""
    return sorted(set(current) - set(seen))


class WatchFolderService(QObject):
    """Report each group of new photos and optionally run a processor per photo."""

    arrived = Signal(list)
    processed = Signal(int)
    scan_status_changed = Signal()
    _changed = Signal(int)

    def __init__(
        self,
        processor: Callable[[str], None] | None = None,
        extensions: Iterable[str] = DEFAULT_EXTENSIONS,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._processor = processor
        self._extensions = frozenset(extensions)
        self._seen: set[str] = set()
        self._observer = None
        self._root = ""
        self._recursive = False
        self._generation = 0
        self._scan_failed = False

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._dispatch)
        self._changed.connect(self._schedule_scan)

    @property
    def root(self) -> str:
        """The current folder, or an empty string when stopped."""
        return self._root

    @property
    def scan_failed(self) -> bool:
        """Whether the last live scan left the previous snapshot in place."""
        return self._scan_failed

    def start(self, root: str, *, recursive: bool = False) -> bool:
        """Begin watching *root*; returns True once the observer is running."""
        self.stop()
        if not root or not Path(root).is_dir():
            return False
        self._recursive = recursive
        initial = self._snapshot(root)
        if initial is None or not self._start_observer(root):
            self.stop()
            return False
        self._seen = initial
        self._root = root
        self._debounce.start()
        return True

    def _snapshot(self, root: str) -> set[str] | None:
        try:
            return scan_images(root, self._extensions, recursive=self._recursive, strict=True)
        except OSError as exc:
            logger.warning("Incomplete scan of watched folder %s: %s", root, exc)
            return None

    @Slot(int)
    def _schedule_scan(self, generation: int) -> None:
        if self._root and generation == self._generation:
            self._debounce.start()

    def _start_observer(self, root: str) -> bool:
        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except ImportError:
            logger.info("watchdog not installed — watched-folder automation disabled")
            return False
        emit = self._changed.emit
        generation = self._generation

        class _Adapter(FileSystemEventHandler):
            def on_any_event(self, event):  # noqa: D401 — watchdog hook
                emit(generation)

        try:
            observer = Observer()
            self._observer = observer
            observer.schedule(_Adapter(), root, recursive=self._recursive)
            observer.daemon = True
            observer.start()
        except (OSError, RuntimeError) as exc:
            logger.warning("watched-folder observer failed on %s: %s", root, exc)
            return False
        return True

    def stop(self) -> None:
        """Retire this observer and any scan it scheduled."""
        self._generation += 1
        self._debounce.stop()
        observer = self._observer
        self._observer = None
        self._root = ""
        self._seen.clear()
        self._scan_failed = False
        if observer is None:
            return
        try:
            observer.stop()
            observer.join(timeout=1.0)
        except (RuntimeError, OSError) as exc:
            logger.debug("watched-folder observer stop raised: %s", exc)

    def recheck(self) -> frozenset[str] | None:
        """Deliver arrivals now and return the complete snapshot, if available."""
        current = self._dispatch()
        return frozenset(current) if current is not None else None

    def _dispatch(self) -> set[str] | None:
        if not self._root:
            return None
        self._debounce.stop()
        generation = self._generation
        current = self._snapshot(self._root)
        new_paths = []
        if current is not None:
            new_paths = select_new(self._seen, current)
            self._seen = current
        failed = current is None
        if self._scan_failed != failed:
            self._scan_failed = failed
            self.scan_status_changed.emit()
        if generation != self._generation:
            return None
        if self._processor is not None:
            for path in new_paths:
                try:
                    self._processor(path)
                except Exception as exc:  # noqa: BLE001 — one bad file must not stop the watcher
                    logger.warning("watched-folder processor failed on %s: %s", path, exc)
                if generation != self._generation:
                    return None
        if new_paths:
            self.arrived.emit(new_paths)
            if generation != self._generation:
                return None
            self.processed.emit(len(new_paths))
        if generation != self._generation or self._scan_failed:
            return None
        return self._seen
