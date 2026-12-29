"""Remember which entries a deferred deletion was authorized to remove."""
from __future__ import annotations

import logging
import os
import stat
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from Imervue.system.file_transfer import AdobeSidecarOwners, sidecar_candidates

logger = logging.getLogger("Imervue.deletion_guard")


class Unavailable(Enum):
    """A missing name can safely stay missing. An unreadable entry has no known identity."""

    MISSING = auto()
    UNREADABLE = auto()


@dataclass(frozen=True, slots=True)
class FileIdentity:
    """Identity and revision of an entry itself, including the type of a link."""

    kind: int
    device: int
    inode: int
    size: int
    mtime_ns: int
    ctime_ns: int
    birthtime_ns: int | None


@dataclass(frozen=True, slots=True)
class DeletionSnapshot:
    """One marked path with observations of all its possible sidecar names."""

    path: str
    identity: FileIdentity | Unavailable
    sidecars: tuple[tuple[str, FileIdentity | Unavailable], ...]


SnapshotSource = DeletionSnapshot | Callable[[], DeletionSnapshot | None] | None


def _identity(path: str) -> FileIdentity | Unavailable:
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return Unavailable.MISSING
    except (OSError, ValueError):
        return Unavailable.UNREADABLE
    kind = stat.S_IFMT(info.st_mode)
    if kind not in (stat.S_IFREG, stat.S_IFDIR, stat.S_IFLNK):
        return Unavailable.UNREADABLE
    # A junction can look like an ordinary directory to a recursive remover.
    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if kind != stat.S_IFLNK and (reparse or getattr(info, "st_reparse_tag", 0)):
        return Unavailable.UNREADABLE
    return FileIdentity(kind, info.st_dev, info.st_ino, info.st_size,
                        info.st_mtime_ns, info.st_ctime_ns, getattr(info, "st_birthtime_ns", None))


def _regular(identity: FileIdentity | Unavailable) -> bool:
    return isinstance(identity, FileIdentity) and identity.kind == stat.S_IFREG


def capture(path: str) -> DeletionSnapshot:
    """Read the marked entry and possible sidecars without following a symbolic link."""
    identity = _identity(path)
    if not _regular(identity):
        return DeletionSnapshot(path, identity, ())
    # Capture even a shared Adobe sidecar. The whole JPEG + RAW pair may go later.
    sides = tuple((name, _identity(name)) for name, _ in sidecar_candidates(path))
    return DeletionSnapshot(path, identity, sides)


def _resolve(source: SnapshotSource) -> DeletionSnapshot | None:
    try:
        return source() if callable(source) else source
    except Exception:  # noqa: BLE001 - failed background reads grant no permission
        logger.exception("Could not resolve a pending deletion snapshot")
        return None


class DeletionGuard:
    """Check one operation and its retries against the same immutable observations.

    Construction copies the mappings without waiting for queued snapshot reads.
    The delete worker resolves each requested source once. Callers can inspect
    *protected* after completion to distinguish changed items from disk errors.
    """

    def __init__(self, snapshots: Mapping[str, SnapshotSource]):
        self.protected: set[str] = set()
        self._pending: dict[str, list[SnapshotSource]] = {}
        self._resolved: set[str] = set()
        self._expected: dict[str, FileIdentity | Unavailable] = {}
        self._owners: dict[str, set[str]] = {}
        self._add(snapshots)

    @classmethod
    def from_mappings(cls, mappings: Iterable[Mapping[str, SnapshotSource]]) -> DeletionGuard:
        """Combine actions, requiring every observation of the same name to agree."""
        guard = cls({})
        for snapshots in mappings:
            guard._add(snapshots)
        return guard

    def _add(self, snapshots: Mapping[str, SnapshotSource]) -> None:
        for path, source in snapshots.items():
            entries = self._pending.setdefault(path, [])
            if not any(entry is source for entry in entries):
                entries.append(source)

    def _remember(self, path: str, identity: FileIdentity | Unavailable) -> None:
        if self._expected.setdefault(path, identity) != identity:
            self._expected[path] = Unavailable.UNREADABLE

    def prepare(self, paths: Iterable[str]) -> set[str]:
        """Resolve requested marks before deleting. Return the regular file owners."""
        self._owners.clear()
        files = set()
        for path in paths:
            if path not in self._resolved:
                self._resolved.add(path)
                for source in self._pending.pop(path, (None,)):
                    snapshot = _resolve(source)
                    if not isinstance(snapshot, DeletionSnapshot) or snapshot.path != path:
                        self._remember(path, Unavailable.UNREADABLE)
                        continue
                    self._remember(path, snapshot.identity)
                    for side, identity in snapshot.sidecars:
                        self._remember(side, identity)
            if _regular(self._expected[path]):
                files.add(path)
        return files

    def _owner_safe(self, path: str) -> bool:
        # The camera may have reused this name since the shell moved the original.
        if (path not in self.protected
                and _identity(path) in (Unavailable.MISSING, self._expected[path])):
            return True
        self.protected.add(path)
        return False

    def allows(self, path: str) -> bool:
        """Check again immediately before removal, retry or reporting an ordinary failure."""
        if path in self.protected:
            return False
        expected = self._expected.get(path, Unavailable.UNREADABLE)
        if expected is not Unavailable.UNREADABLE:
            current = _identity(path)
            if current is Unavailable.MISSING:
                return False
            if current == expected and all(self._owner_safe(p) for p in self._owners.get(path, ())):
                return True
        self.protected.add(path)
        return False

    def sidecars(self, paths: Iterable[str]) -> list[str]:
        """Find unchanged sidecars still owned solely by the removed files."""
        self._owners.clear()
        owners = AdobeSidecarOwners()
        result = []
        for path in paths:
            for name, adobe in sidecar_candidates(path):
                if not self.allows(name) or not _regular(self._expected[name]):
                    continue
                shared = owners.shared(Path(path)) if adobe else False
                if shared is None:
                    self.protected.add(name)
                elif not shared:
                    self._owners.setdefault(name, set()).add(path)
                    result.append(name)
        return result
