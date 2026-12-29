"""Convert filesystem timestamps that can exceed the platform's local calendar."""
from __future__ import annotations

from datetime import date, datetime
from os import stat_result

_TIME_ERRORS = (OSError, OverflowError, ValueError)


def local_datetime(timestamp: float) -> datetime | None:
    """Return the local date and time, or None if the platform rejects it."""
    try:
        return datetime.fromtimestamp(timestamp)
    except _TIME_ERRORS:
        return None


def local_date(timestamp: float) -> date | None:
    """Read the local day directly so microsecond rounding cannot cross midnight."""
    try:
        return date.fromtimestamp(timestamp)
    except _TIME_ERRORS:
        return None


def file_times_from_stat(stat: stat_result) -> tuple[datetime | None, datetime | None]:
    """Convert creation and modification times independently from a single stat."""
    return local_datetime(stat.st_ctime), local_datetime(stat.st_mtime)
