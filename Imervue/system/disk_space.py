"""How much room a disk has left, and how a size is written for people."""
from __future__ import annotations

import logging
import os
import shutil

logger = logging.getLogger("Imervue.disk_space")

_STEP = 1024


def free_bytes(folder: str | os.PathLike) -> int | None:
    """Bytes free on the disk of *folder*, or None when it cannot be told."""
    try:
        return shutil.disk_usage(folder).free
    except OSError as exc:
        logger.info("Could not read the free space of %s: %s", folder, exc)
        return None


def size_text(size: int) -> str:
    """*size* bytes in the unit that suits them: ``512 B``, ``1.5 KB``, ``2.0 GB``."""
    if size < _STEP:
        return f"{int(size)} B"
    value = float(size)
    for unit in ("KB", "MB"):
        value /= _STEP
        if value < _STEP:
            return f"{value:.1f} {unit}"
    return f"{value / _STEP:.1f} GB"
