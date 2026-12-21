"""Undo / redo for the Video Edit cut list.

Removing, moving, splitting or resetting segments could not be taken back:
a stray Delete or "Whole Video" lost the cut list. Segments are immutable
tuples, so each state is cheap to keep. :class:`SegmentHistory` stores
``(segments, pristine)`` states; the workspace records one before every edit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# States kept on each side; a cut list is a handful of tuples, so this is small.
MAX_STEPS = 100

State = tuple[tuple, bool]


@dataclass
class SegmentHistory:
    """Undo and redo stacks of cut-list states."""

    undo_states: list[State] = field(default_factory=list)
    redo_states: list[State] = field(default_factory=list)

    def record(self, state: State) -> None:
        """Remember *state* before an edit changes it; a new edit drops the redo side."""
        if self.undo_states and self.undo_states[-1] == state:
            return
        self.undo_states.append(state)
        del self.undo_states[:-MAX_STEPS]
        self.redo_states.clear()

    def undo(self, current: State) -> State | None:
        """The state before *current*, or None when there is nothing to undo."""
        if not self.undo_states:
            return None
        self.redo_states.append(current)
        return self.undo_states.pop()

    def redo(self, current: State) -> State | None:
        """The state undone last, or None when there is nothing to redo."""
        if not self.redo_states:
            return None
        self.undo_states.append(current)
        return self.redo_states.pop()

    def clear(self) -> None:
        """Forget every state (another video was loaded)."""
        self.undo_states.clear()
        self.redo_states.clear()
