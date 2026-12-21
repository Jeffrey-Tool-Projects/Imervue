"""One Undo / Redo for the Modify tab: strokes and develop edits in the order they were made.

:class:`UnifiedUndoMixin` is composed into
:class:`~Imervue.gui.develop_panel.DevelopPanel`. It watches the canvas's undo
stack (strokes) and the recipe commits (sliders, crop, presets) and keeps
their order in an :class:`~Imervue.gui.edit_history.EditHistory`; Ctrl+Z /
Ctrl+Y on the canvas run :meth:`undo_last_edit` / :meth:`redo_last_edit`.
The separate Undo buttons of each section keep working and are noticed too.
"""
from __future__ import annotations

from Imervue.gui.edit_history import ANNOTATION, RECIPE, EditHistory


class UnifiedUndoMixin:
    """Undo / Redo across the canvas strokes and the recipe edits of one picture."""

    def _init_unified_undo(self) -> None:
        self._edit_history = EditHistory()
        self._own_canvas_step = False
        self._canvas_seen: set[int] = set()
        self._canvas_index = self._canvas_undo_stack.index()
        self._canvas_undo_stack.indexChanged.connect(self._on_canvas_undo_index)

    def _reset_edit_history(self) -> None:
        """Another picture is bound: its edits start a new order."""
        self._edit_history.reset()
        self._canvas_seen.clear()
        self._canvas_index = self._canvas_undo_stack.index()

    def _note_recipe_commit(self) -> None:
        """A develop edit was committed (it went onto the viewer's stack)."""
        self._edit_history.pushed(RECIPE)

    def _on_canvas_undo_index(self, index: int) -> None:
        """Tell a new stroke from an Undo / Redo made with the Annotate buttons."""
        stack = self._canvas_undo_stack
        previous, self._canvas_index = self._canvas_index, index
        if self._own_canvas_step:
            return
        if stack.count() == 0:              # cleared with the picture
            self._canvas_seen.clear()
            return
        if index < previous:
            self._edit_history.undone(ANNOTATION)
        elif index > previous:
            key = id(stack.command(index - 1))
            if key in self._canvas_seen:
                self._edit_history.redone(ANNOTATION)
            else:
                self._canvas_seen.add(key)
                self._edit_history.pushed(ANNOTATION)

    def undo_last_edit(self) -> bool:
        """Ctrl+Z: take back the latest stroke or develop edit; False when there is none."""
        self._flush_pending_recipe()
        return self._run_step(self._edit_history.next_undo(), backwards=True)

    def redo_last_edit(self) -> bool:
        """Ctrl+Y / Ctrl+Shift+Z: bring back the latest undone edit; False when there is none."""
        return self._run_step(self._edit_history.next_redo(), backwards=False)

    def _flush_pending_recipe(self) -> None:
        debounce = getattr(self, "_debounce", None)
        if debounce is not None:
            debounce.stop()
        self._commit_recipe()

    def _run_step(self, preferred: str | None, *, backwards: bool) -> bool:
        order = [preferred] if preferred else []
        order += [kind for kind in (ANNOTATION, RECIPE) if kind not in order]
        for kind in order:
            if self._step(kind, backwards=backwards):
                record = self._edit_history.undone if backwards else self._edit_history.redone
                record(kind)
                return True
        return False

    def _step(self, kind: str, *, backwards: bool) -> bool:
        if kind == ANNOTATION:
            stack = self._canvas_undo_stack
            if not (stack.canUndo() if backwards else stack.canRedo()):
                return False
            self._own_canvas_step = True
            try:
                stack.undo() if backwards else stack.redo()
            finally:
                self._own_canvas_step = False
                self._canvas_index = stack.index()
            return True
        stack = self._undo_stack
        before = stack.index()
        self.step_edit(backwards)
        return stack.index() != before
