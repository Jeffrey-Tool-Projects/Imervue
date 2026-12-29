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


def reconcile_file_stats(
    observed: stat_result | None, current: stat_result | None,
) -> tuple[bool, stat_result | None]:
    """Keep the strongest matching observation. A single failed stat requires a retry."""
    if observed is None or current is None:
        return observed is current, None
    if observed.st_size != current.st_size or observed.st_mtime_ns != current.st_mtime_ns:
        return False, None
    previous_id = file_id_from_stat(observed)
    current_id = file_id_from_stat(current)
    if previous_id is not None and current_id is None:
        return True, observed
    if previous_id is not None and previous_id != current_id:
        return False, None
    return True, current
