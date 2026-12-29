"""Filesystem identity shared by the image index, previews and thumbnail cache."""
from __future__ import annotations

from os import stat_result


def file_id_from_stat(stat: stat_result) -> tuple[int, int] | None:
    """Return the device and inode from an existing stat when the file has a usable ID."""
    return usable_file_id(getattr(stat, "st_dev", None), getattr(stat, "st_ino", None))


def usable_file_id(device: object, inode: object) -> tuple[int, int] | None:
    """Normalize the same identity fields from a stat or a saved deletion snapshot."""
    if isinstance(device, int) and isinstance(inode, int) and inode:
        return device, inode
    return None
