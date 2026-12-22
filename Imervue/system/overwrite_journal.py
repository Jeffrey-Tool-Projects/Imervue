"""A copy of each photo just before Imervue writes over it, so the write can be undone.

Saving an edit or annotations over the original, stripping metadata in place,
rewriting EXIF (GPS, capture time) and re-encoding a rotation all replace the
file. :func:`keep_before_overwrite` copies the file aside first and records it
in ``journal.json``; File > Restore Overwritten Files… lists the copies and
puts one back. The newest :data:`MAX_ENTRIES` copies are kept, within
:data:`MAX_BYTES` in all. Keeping a copy is best effort: a failure is logged
and never stops the write it guards.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from Imervue.system.atomic_write import replace_atomically, write_text_atomically

logger = logging.getLogger("Imervue.overwrite_journal")

MAX_ENTRIES = 200
MAX_BYTES = 2 * 1024 ** 3
_INDEX = "journal.json"

# What wrote over the file; the restore list names it (``journal_op_<key>``).
OP_EDIT = "edit"
OP_METADATA = "metadata"
OP_STRIP = "strip"
OP_ROTATE = "rotate"
OP_RESTORE = "restore"


@dataclass(frozen=True)
class JournalEntry:
    """One kept copy: where it came from, what wrote over it, and when."""

    entry_id: str
    path: str
    backup: str
    operation: str
    time: float
    size: int


def user_data_dir(platform: str = sys.platform) -> Path:
    """The per-user Imervue data folder on *platform*."""
    if platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Imervue"
    return Path.home() / ".cache" / "imervue"


def journal_dir() -> Path:
    """Where the copies live (the tests point it at their own folder)."""
    return user_data_dir() / "overwritten"


def _read_index(directory: Path) -> list[JournalEntry]:
    try:
        raw = json.loads((directory / _INDEX).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        logger.warning("Unreadable overwrite journal in %s; starting a new one", directory,
                       exc_info=True)
        return []
    entries = []
    for number, item in enumerate(raw if isinstance(raw, list) else [], start=1):
        try:
            entries.append(JournalEntry(**item))
        except TypeError:
            # Its place only: what a damaged file holds does not belong in the log.
            logger.warning("Skipping malformed overwrite journal entry %d", number)
    return entries


def _write_index(directory: Path, entries: list[JournalEntry]) -> None:
    write_text_atomically(directory / _INDEX,
                          json.dumps([asdict(e) for e in entries], ensure_ascii=False))


def _prune(directory: Path, entries: list[JournalEntry]) -> list[JournalEntry]:
    """Drop the oldest copies past :data:`MAX_ENTRIES` or :data:`MAX_BYTES`."""
    kept: list[JournalEntry] = []
    total = 0
    for entry in sorted(entries, key=lambda e: e.time, reverse=True):
        if len(kept) < MAX_ENTRIES and total + entry.size <= MAX_BYTES:
            kept.append(entry)
            total += entry.size
        else:
            (directory / entry.backup).unlink(missing_ok=True)
    return kept


def keep_before_overwrite(path: str | Path, operation: str) -> JournalEntry | None:
    """Copy *path* aside before *operation* writes over it; ``None`` when no copy was kept."""
    source = Path(path)
    directory = journal_dir()
    try:
        size = source.stat().st_size
        if size > MAX_BYTES:
            return None
        directory.mkdir(parents=True, exist_ok=True)
        entry_id = uuid.uuid4().hex
        backup = f"{entry_id}{source.suffix.lower()}"
        shutil.copy2(source, directory / backup)
        entry = JournalEntry(entry_id=entry_id, path=str(source.resolve()), backup=backup,
                             operation=operation, time=time.time(), size=size)
        _write_index(directory, _prune(directory, [*_read_index(directory), entry]))
    except OSError:
        logger.warning("Could not keep a copy of %s before %s", source, operation, exc_info=True)
        return None
    return entry


def list_entries() -> list[JournalEntry]:
    """The kept copies, newest first; a copy whose file has gone is left out."""
    directory = journal_dir()
    entries = [e for e in _read_index(directory) if (directory / e.backup).is_file()]
    return sorted(entries, key=lambda e: e.time, reverse=True)


def _find(entry_id: str) -> tuple[Path, list[JournalEntry], JournalEntry | None]:
    directory = journal_dir()
    entries = _read_index(directory)
    return directory, entries, next((e for e in entries if e.entry_id == entry_id), None)


def restore_entry(entry_id: str) -> bool:
    """Put the kept copy back over its photo; False when the copy is gone or the write fails.

    The photo as it is now is kept first, so a restore can be undone too.
    """
    directory, _, entry = _find(entry_id)
    if entry is None or not (directory / entry.backup).is_file():
        return False
    if Path(entry.path).exists():
        keep_before_overwrite(entry.path, OP_RESTORE)
    try:
        replace_atomically(entry.path,
                           lambda tmp: shutil.copyfile(directory / entry.backup, tmp))
    except OSError:
        logger.warning("Could not restore %s", entry.path, exc_info=True)
        return False
    forget_entry(entry_id)
    return True


def forget_entry(entry_id: str) -> bool:
    """Delete one kept copy; False when there is no such entry."""
    directory, entries, entry = _find(entry_id)
    if entry is None:
        return False
    (directory / entry.backup).unlink(missing_ok=True)
    _write_index(directory, [e for e in entries if e.entry_id != entry_id])
    return True
