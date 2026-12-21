"""One Undo / Redo order for the Modify tab's two kinds of edit.

Modify keeps annotation strokes on the canvas's undo stack and develop edits
(sliders, crop, presets) as recipe commands on the viewer's stack. Ctrl+Z on
the canvas used to undo strokes only, so a crop or a slider move could not be
taken back from the keyboard. :class:`EditHistory` records which kind each
edit was, in order, so Undo takes back the latest edit whichever it was.
Qt-free; the panel feeds it and runs the step it names.
"""
from __future__ import annotations

ANNOTATION = "annotation"
RECIPE = "recipe"


class EditHistory:
    """The kinds of the edits made on one picture, newest last, plus the undone ones."""

    def __init__(self) -> None:
        self._done: list[str] = []
        self._undone: list[str] = []

    def pushed(self, kind: str) -> None:
        """A new edit of *kind* was made; anything undone can no longer be redone."""
        self._done.append(kind)
        self._undone.clear()

    def next_undo(self) -> str | None:
        """The kind Undo should take back, or ``None`` when nothing is recorded."""
        return self._done[-1] if self._done else None

    def next_redo(self) -> str | None:
        """The kind Redo should bring back, or ``None``."""
        return self._undone[-1] if self._undone else None

    def undone(self, kind: str) -> None:
        """An edit of *kind* was taken back (from here or from its own button)."""
        for i in range(len(self._done) - 1, -1, -1):
            if self._done[i] == kind:
                del self._done[i]
                break
        self._undone.append(kind)

    def redone(self, kind: str) -> None:
        """An edit of *kind* was brought back."""
        for i in range(len(self._undone) - 1, -1, -1):
            if self._undone[i] == kind:
                del self._undone[i]
                break
        self._done.append(kind)

    def reset(self) -> None:
        """Another picture: start a new order."""
        self._done.clear()
        self._undone.clear()
