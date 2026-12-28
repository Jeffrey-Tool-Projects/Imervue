"""Metadata used to detect a file changing during a video operation."""
from __future__ import annotations

import os
from dataclasses import dataclass
from types import EllipsisType


@dataclass(frozen=True, slots=True)
class FileState:
    """The file's identity and the size and modification time observed together."""

    device: int
    inode: int
    size: int
    mtime_ns: int


# None means the destination was absent. Only ... defers the check to the worker.
ExpectedDestination = FileState | None | EllipsisType


def file_state(path: str | os.PathLike[str], *, follow_symlinks: bool = True) -> FileState | None:
    """Return None only for a missing path. A replacement acts on the link itself."""
    try:
        info = os.stat(path, follow_symlinks=follow_symlinks)
    except FileNotFoundError:
        return None
    return FileState(info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
