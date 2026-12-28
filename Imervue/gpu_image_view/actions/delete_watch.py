"""Transient, nonrecursive watches for a batch of deferred deletion snapshots."""
from __future__ import annotations

import logging
import os
import struct
import sys
from functools import cache
from threading import BoundedSemaphore

logger = logging.getLogger("Imervue.delete_watch")
_WAIT_TIMEOUT = 0x102
_LOCAL_DRIVES = (2, 3, 6)  # removable, fixed, RAM disk
_FILE_OR_DIR_NAME = 0x01 | 0x02
_LAST_WRITE = 0x10
_slots = BoundedSemaphore(1024)
_INOTIFY_EVENT = struct.Struct("iIII")
_INOTIFY_WRITES = 0x02 | 0x04 | 0x08  # modify, attribute changes, close-write
_INOTIFY_NAMES = 0x40 | 0x80 | 0x100 | 0x200 | 0x400 | 0x800  # moves, creates, deletes
_INOTIFY_OVERFLOW = 0x4000


class WatchBudgetError(RuntimeError):
    """Use an immediate snapshot when other local watches occupy all slots."""


@cache
def _kernel():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.FindFirstChangeNotificationW.argtypes = (
        wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD)
    kernel.FindFirstChangeNotificationW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.FindCloseChangeNotification.argtypes = (wintypes.HANDLE,)
    kernel.FindCloseChangeNotification.restype = wintypes.BOOL
    kernel.GetDriveTypeW.argtypes = (wintypes.LPCWSTR,)
    kernel.GetDriveTypeW.restype = wintypes.UINT
    return kernel


def _watch(directory: str) -> int | None:
    from ctypes import c_void_p

    try:
        full = os.path.abspath(directory)
        drive, _ = os.path.splitdrive(full)
        if full.startswith("\\\\") or _kernel().GetDriveTypeW(drive + os.sep) not in _LOCAL_DRIVES:
            return None
    except (OSError, ValueError):
        return None
    if not _slots.acquire(blocking=False):
        raise WatchBudgetError
    handle = None
    try:
        events = _FILE_OR_DIR_NAME | _LAST_WRITE
        handle = _kernel().FindFirstChangeNotificationW(full, False, events)
        if handle == c_void_p(-1).value:
            handle = None
        return handle
    except (OSError, ValueError):
        return None
    finally:
        if handle is None:
            _slots.release()


def _close(handle: int) -> None:
    try:
        if not _kernel().FindCloseChangeNotification(handle):
            logger.warning("Could not release directory notification")
    except OSError:
        logger.warning("Could not release directory notification", exc_info=True)
    finally:
        _slots.release()


class _WindowsWatches:
    def __init__(self):
        self._handles: dict[str, int] = {}

    def add(self, directory: str) -> bool:
        handle = _watch(directory)
        if handle is None:
            return False
        self._handles[directory] = handle
        return True

    def unchanged(self, directory: str) -> bool:
        handle = self._handles.pop(directory, None)
        if handle is None:
            return False
        try:
            return _kernel().WaitForSingleObject(handle, 0) == _WAIT_TIMEOUT
        finally:
            _close(handle)

    def close(self) -> None:
        while self._handles:
            _close(self._handles.popitem()[1])


class _LinuxWatches:
    def __init__(self, libc, fd: int, read=os.read, close=os.close):
        self._read = read
        self._close = close
        self._descriptors: dict[str, int] = {}
        self._changed: set[int] = set()
        self._libc = libc
        self._fd = fd

    def add(self, directory: str) -> bool:
        if self._fd < 0:
            return False
        name = os.fsencode(directory)
        if b"\0" in name:
            return False
        wd = self._libc.inotify_add_watch(self._fd, name, _INOTIFY_NAMES | _INOTIFY_WRITES)
        if wd < 0:
            return False
        self._descriptors[directory] = wd
        return True

    def _consume(self, data: bytes) -> bool:
        offset = 0
        while offset < len(data):
            wd, mask, _, length = _INOTIFY_EVENT.unpack_from(data, offset)
            offset += _INOTIFY_EVENT.size + length
            if wd < 0 or mask & _INOTIFY_OVERFLOW or offset > len(data):
                return False
            self._changed.add(wd)
        return bool(data)

    def unchanged(self, directory: str) -> bool:
        if self._fd < 0:
            return False
        # A busy directory must not keep the cancellation lock indefinitely.
        try:
            for _ in range(16):
                if not self._consume(self._read(self._fd, 65536)):
                    break
        except BlockingIOError:
            return self._descriptors[directory] not in self._changed
        except (OSError, struct.error):
            logger.warning("Could not read directory notifications", exc_info=True)
        self.close()
        return False

    def close(self) -> None:
        if self._fd >= 0:
            fd, self._fd = self._fd, -1
            try:
                self._close(fd)
            except OSError:
                logger.warning("Could not release directory notifications", exc_info=True)


def new_watches() -> _WindowsWatches | _LinuxWatches | None:
    """Open one local watch collection per batch, or request immediate snapshots."""
    if os.name == "nt":
        return _WindowsWatches()
    if sys.platform == "linux":
        import ctypes

        libc = ctypes.CDLL(None)
        if hasattr(libc, "inotify_init1") and hasattr(libc, "inotify_add_watch"):
            libc.inotify_init1.argtypes = (ctypes.c_int,)
            libc.inotify_add_watch.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
            return _LinuxWatches(libc, libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC))
    return None
