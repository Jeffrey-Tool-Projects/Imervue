"""Pure bounded thumbnail planning; unvisited rows create no decode jobs."""
from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Collection, Mapping

from Imervue.gpu_image_view.tile_viewport import VIEWPORT_BUFFER, TileViewport

# Screens of rows decoded beyond the viewport on each side, after the visible
# tiles. Bounded so a long folder never queues its whole library.
LOOKAHEAD_SCREENS = 1


class ThumbnailQueue:
    """Prioritize the current viewport and explicit requests within worker slots."""

    def __init__(self, images: list[str], generation: int, *, limit: int = 8):
        self.generation = generation
        self.limit = max(1, int(limit))
        self.active: dict[str, object] = {}
        self.urgent: OrderedDict[str, str] = OrderedDict()
        self.requested: set[str] = set()
        self._bind(images)

    def _bind(self, images: list[str]) -> None:
        self.images = images
        self._length = len(images)
        self.positions: dict[str, int] = {}
        for index, path in enumerate(images):
            self.positions.setdefault(path, index)
        self._background_cursor = 0
        self._background: dict[str, None] = {}

    def sync(self, images: list[str], *, verify_order: bool = False) -> None:
        """Rebind changed lists, checking for in-place reorders only on explicit refresh."""
        if images is self.images and len(images) == self._length:
            if verify_order and images != list(self.positions):
                self._bind(images)
            return
        # The old list may have been edited in place. For unique paths the
        # index keys retain the exact original order, independent of that list.
        if (len(images) > self._length and len(self.positions) == self._length
                and images[:self._length] == list(self.positions)):
            for index in range(self._length, len(images)):
                self.positions.setdefault(images[index], index)
            self.images = images
            self._length = len(images)
            return
        self._bind(images)

    def contains(self, images: list[str], path: str) -> bool:
        """Check membership in O(1), rebuilding after legacy list mutations."""
        self.sync(images)
        position = self.positions.get(path)
        if position is not None and images[position] == path:
            return True
        # Direct rename/reorder callers retain the list object and length.
        # A mismatch triggers one rebuild, not a scan for each completed tile.
        if position is not None or path in images:
            self._bind(images)
        return path in self.positions

    def request(self, path: str, *, filmstrip: bool = False, replay: bool = False) -> None:
        """Queue an explicit decode/retry ahead of ordinary wall candidates."""
        if path not in self.active or replay:
            self.urgent[path] = "filmstrip" if filmstrip else "wall"

    def plan(self, viewport: TileViewport, cached: Mapping[str, object],
             failed: Mapping[str, object], offline: Collection[str], *,
             wall: bool = True, hover: str | None = None,
             full_resolution: bool = False, allow_lookahead: bool = True) -> list[str]:
        """Replace unstarted work after a pan, keeping only bounded active jobs."""
        indices = list(viewport.indices(buffer=0)) if wall else []
        center = (indices[0] + indices[-1]) / 2 if indices else 0
        indices.sort(key=lambda i: (self.images[i] != hover, abs(i - center)))
        paths = list(dict.fromkeys(self.images[i] for i in indices))
        candidates = list(self.urgent)

        def needs_pixels(path: str) -> bool:
            return path not in cached and path not in failed and path not in offline

        pending = [path for path in paths if needs_pixels(path)]
        candidates.extend(pending)
        # Even a spare worker decoding offscreen competes for CPU and disk
        # with the visible JPEGs. Let the renderer start prefetch after it
        # draws the ready tiles and finishes this screen's texture uploads.
        if wall and allow_lookahead and not pending:
            candidates.extend(path for path in self._lookahead(viewport, indices, center)
                              if needs_pixels(path))
            if full_resolution:
                # Full-size tiles may overlap distant cells.
                candidates.extend(self._backfill(cached, failed, offline))
        self.requested = set(paths) | set(self.active) | set(self.urgent) | set(self._background)
        return list(dict.fromkeys(path for path in candidates if path not in self.active))

    def _lookahead(self, viewport: TileViewport, visible: list[int],
                   center: float) -> list[str]:
        """Paths in the rows one screen beyond the viewport, nearest first."""
        if viewport.cell <= 0 or not math.isfinite(viewport.height / viewport.cell):
            return []
        rows = max(VIEWPORT_BUFFER, math.ceil(viewport.height / viewport.cell)) * LOOKAHEAD_SCREENS
        shown = set(visible)
        ahead = [i for i in viewport.indices(buffer=rows) if i not in shown]
        ahead.sort(key=lambda i: abs(i - center))
        return list(dict.fromkeys(self.images[i] for i in ahead))

    def _backfill(self, cached, failed, offline) -> list[str]:
        for path in tuple(self._background):
            if path in cached or path in failed or path in offline:
                self._background.pop(path)
        while self._background_cursor < len(self.images) and len(self._background) < self.limit:
            path = self.images[self._background_cursor]
            self._background_cursor += 1
            if (path not in self.active and path not in cached
                    and path not in failed and path not in offline):
                self._background[path] = None
        return list(self._background)

    def started(self, path: str, worker: object) -> str:
        """Register one admitted worker and return its result callback mode."""
        self.active[path] = worker
        self._background.pop(path, None)
        return self.urgent.pop(path, "wall")

    def completed_count(self, cached: Mapping[str, object], failed: Mapping[str, object],
                        offline: Collection[str]) -> int:
        """Count terminal requested paths without traversing the library/cache."""
        return sum(path in cached or path in failed or path in offline for path in self.requested)
