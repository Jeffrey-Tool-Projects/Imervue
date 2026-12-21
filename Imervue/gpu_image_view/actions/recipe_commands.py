"""QUndoCommand wrappers for non-destructive recipe edits.

The Develop panel pushes one of these onto the view's undo stack every time
the user nudges a slider or hits rotate. Each command stores the old/new
recipe as plain dicts so undo/redo is trivial — just re-apply whichever
state the user wants and ask the view to reload the current image.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtGui import QUndoCommand

from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import recipe_store

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView


class EditRecipeCommand(QUndoCommand):
    """Reversible 'update the recipe for this file' action.

    We intentionally do *not* merge consecutive commands (``mergeWith``) even
    though slider drags produce many — the develop panel debounces at the
    input level, so by the time a command reaches here it represents a
    committed edit the user will want to step through individually.
    """

    def __init__(
        self,
        main_gui: GPUImageView,
        path: str,
        old_recipe: Recipe,
        new_recipe: Recipe,
        text: str = "Edit recipe",
    ):
        super().__init__(text)
        self._main_gui = main_gui
        self._path = path
        # Deep copy via dict round-trip so later in-place mutation of the
        # caller's recipe can't corrupt the undo state.
        self._old: dict[str, Any] = old_recipe.to_dict()
        self._new: dict[str, Any] = new_recipe.to_dict()

    @property
    def path(self) -> str:
        """The file whose recipe this command changes."""
        return self._path

    def _apply(self, recipe_dict: dict[str, Any]) -> None:
        recipe = Recipe.from_dict(recipe_dict)
        recipe_store.set_for_path(self._path, recipe)
        # Notify the view to reload with the new recipe. Keep the call
        # optional so tests that don't need a full GUI can still exercise
        # the command's state logic.
        reload = getattr(self._main_gui, "reload_current_image_with_recipe", None)
        if callable(reload):
            reload(self._path)

    def redo(self) -> None:
        self._apply(self._new)

    def undo(self) -> None:
        self._apply(self._old)


def commit_recipe(
    main_gui: object | None, path: str, new_recipe: Recipe, text: str,
) -> bool:
    """Store *new_recipe* for *path* as one undoable step; return whether anything changed.

    Every dialog that edits the recipe goes through here, so its edit lands on
    the viewer's undo stack (Ctrl+Z takes it back) and the Modify panel picks
    it up instead of committing its stale copy over it later. Without an undo
    stack (a bare viewer in a test) the recipe is stored and the view reloaded.
    """
    old = recipe_store.get_for_path(path) or Recipe()
    if old.to_dict() == new_recipe.to_dict():
        return False
    command = EditRecipeCommand(main_gui, path, old, new_recipe, text=text)  # type: ignore[arg-type]
    stack = getattr(main_gui, "undo_manager", None)
    if stack is not None:
        stack.push(command)
    else:
        command.redo()
    return True


def working_recipe(path: str) -> Recipe:
    """Return an independent copy of *path*'s stored recipe (a blank one when none is stored).

    Edit the copy, then hand it to :func:`commit_recipe`. Editing the store's
    own object in place would make the undo step's "before" equal its "after".
    """
    return Recipe.from_dict((recipe_store.get_for_path(path) or Recipe()).to_dict())

