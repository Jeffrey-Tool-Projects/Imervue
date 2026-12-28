"""Undo and redo for the ordered Video Edit cut list and its selection."""
from __future__ import annotations

from dataclasses import dataclass, field

from Imervue.video_edit.project import Segment

# States kept on each side; a cut list is a handful of tuples, so this is small.
MAX_STEPS = 100


@dataclass(frozen=True)
class CutListState:
    """The cut list and selection, with pristine set until the first edit or after a reset."""

    segments: tuple[Segment, ...]
    pristine: bool
    selected: int


@dataclass
class SegmentHistory:
    """Undo and redo stacks of cut-list states."""

    undo_states: list[CutListState] = field(default_factory=list)
    redo_states: list[CutListState] = field(default_factory=list)

    def record(self, state: CutListState) -> None:
        """Remember *state* before an edit changes it; a new edit drops the redo side."""
        if self.undo_states and self.undo_states[-1] == state:
            return
        self.undo_states.append(state)
        del self.undo_states[:-MAX_STEPS]
        self.redo_states.clear()

    def undo(self, current: CutListState) -> CutListState | None:
        """The state before *current*, or None when there is nothing to undo."""
        if not self.undo_states:
            return None
        self.redo_states.append(current)
        return self.undo_states.pop()

    def redo(self, current: CutListState) -> CutListState | None:
        """The state undone last, or None when there is nothing to redo."""
        if not self.redo_states:
            return None
        self.undo_states.append(current)
        return self.redo_states.pop()

    def clear(self) -> None:
        """Forget every state (another video was loaded)."""
        self.undo_states.clear()
        self.redo_states.clear()
