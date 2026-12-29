"""Save a single encoded video frame beside the source without overwriting a file."""
from __future__ import annotations

import errno
import os
import shutil
import tempfile
from pathlib import Path

from PySide6.QtGui import QImage

from Imervue.system.best_effort import best_effort
from Imervue.video_edit.ffmpeg_command import snapshot_name

_WINDOWS = os.name == "nt"
_MAX_COMPONENT = 255
_MAX_WINDOWS_PATH = 259  # MAX_PATH includes the terminating NUL.
_MAX_ATTEMPTS = 1000
_NO_LINKS = {errno.EPERM, errno.EXDEV, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP}


def _units(text: str) -> int:
    if _WINDOWS:
        return len(text.encode("utf-16-le", "surrogatepass")) // 2
    return len(os.fsencode(text))


def snapshot_path(source: Path, position_ms: int, serial: int = 0) -> Path:
    """Keep the timestamp and optional serial in a path the file manager can open."""
    suffix = Path(snapshot_name("", position_ms))
    number = f"_{serial}" if serial else ""
    tail = f"{suffix.stem}{number}{suffix.suffix}"
    room = _MAX_COMPONENT - _units(tail)
    if _WINDOWS:
        absolute = os.path.abspath(source.with_name(tail))
        room = min(room, _MAX_WINDOWS_PATH - _units(absolute))
    if room < 0:
        raise OSError(errno.ENAMETOOLONG, "No room for a frame name", str(source.with_name(tail)))
    stem = source.stem
    for index, character in enumerate(stem):
        room -= _units(character)
        if room < 0:
            stem = stem[:index]
            break
    return source.with_name(stem + tail)


def _publish(staged: Path, target: Path) -> None:
    """Fail if the name has been taken, even while the PNG was being encoded."""
    if _WINDOWS:
        os.rename(staged, target)
        return
    try:
        os.link(staged, target)
    except OSError as exc:
        if exc.errno not in _NO_LINKS:
            raise
        # Volumes such as exFAT have no hard links. Never unlink a failed
        # destination by name: another writer could already have replaced it.
        with staged.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)


def save_snapshot(frame: QImage, source: Path, position_ms: int) -> Path:
    """Save a PNG once, retrying occupied names. Errors name the intended PNG."""
    target = snapshot_path(source, position_ms)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=source.parent, prefix=".", suffix=".tmp",
                                         delete=False) as stream:
            staged = Path(stream.name)
        if not frame.save(str(staged), "PNG") or not staged.stat().st_size:
            raise OSError(errno.EIO, "Could not encode the frame")
        for serial in range(_MAX_ATTEMPTS):
            if serial:
                target = snapshot_path(source, position_ms, serial)
            try:
                _publish(staged, target)
            except (FileExistsError, IsADirectoryError):
                continue
            except PermissionError:
                # An occupied directory can report access denied on exclusive open.
                if not target.is_dir():
                    raise
                continue
            if _WINDOWS:
                staged = None  # The rename released this name. It is no longer ours.
            return target
        raise FileExistsError(errno.EEXIST, "No free frame name")
    except OSError as exc:
        exc.filename = str(target)
        raise
    finally:
        if staged is not None:
            with best_effort("remove the temporary video frame"):
                staged.unlink(missing_ok=True)
