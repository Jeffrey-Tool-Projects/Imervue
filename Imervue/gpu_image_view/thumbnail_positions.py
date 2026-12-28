"""First visible occurrence of each thumbnail path after incremental removals."""
from __future__ import annotations

from bisect import bisect_left, insort
from collections.abc import Iterator, Mapping

# Bound both the cost of shifting the sorted gaps and retained deletion history.
_MAX_GAPS = 4096


class ThumbnailPositions(Mapping[str, int]):
    """Keep insertion order and translate original slots past any deleted rows."""

    def __init__(self, images: list[str]):
        self._images = images
        self._length = len(images)
        self._rebuild()

    def _rebuild(self) -> None:
        self._slots: dict[str, int] = {}
        for index, path in enumerate(self._images):
            self._slots.setdefault(path, index)
        self._gaps: list[int] = []

    def __len__(self) -> int:
        return len(self._slots)

    def __iter__(self) -> Iterator[str]:
        return iter(self._slots)

    def __contains__(self, path: object) -> bool:
        return path in self._slots

    def __getitem__(self, path: str) -> int:
        slot = self._slots[path]
        index = slot - bisect_left(self._gaps, slot) if self._gaps else slot
        # During removal the queue still needs the pre-pop slots. Once the
        # lengths agree, a mismatched slot reveals a legacy in-place edit.
        if len(self._images) == self._length and self._images[index] != path:
            self._rebuild()
            return self._slots[path]
        return index

    def extend(self, images: list[str]) -> None:
        """Bind the verified prefix and index only the appended rows."""
        for index in range(self._length, len(images)):
            self._slots.setdefault(images[index], index + len(self._gaps))
        self._images = images
        self._length = len(images)

    def remove_unique(self, path: str) -> None:
        """Record one gap in a list already verified to contain unique paths."""
        insort(self._gaps, self._slots.pop(path))
        self._length -= 1
        if len(self._gaps) >= min(_MAX_GAPS, len(self._slots)):
            for index, remaining in enumerate(self._slots):
                self._slots[remaining] = index
            self._gaps.clear()
