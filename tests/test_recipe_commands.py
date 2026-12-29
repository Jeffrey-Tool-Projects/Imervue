"""Tests for EditRecipeCommand (non-destructive recipe undo/redo)."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from Imervue.gpu_image_view.actions import recipe_commands
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore
from Imervue.image import recipe_store as recipe_store_mod


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Swap the module-level singleton for a per-test RecipeStore."""
    fresh = RecipeStore(store_path=tmp_path / "recipes.json")
    monkeypatch.setattr(recipe_store_mod, "recipe_store", fresh)
    monkeypatch.setattr(recipe_commands, "recipe_store", fresh)
    return fresh


@pytest.fixture
def image_path(tmp_path):
    p = tmp_path / "sample.png"
    Image.fromarray(np.zeros((8, 8, 3), dtype=np.uint8)).save(str(p))
    return str(p)


class _FakeGui:
    def __init__(self):
        self.reloads: list[str] = []

    def reload_current_image_with_recipe(self, path: str) -> None:
        self.reloads.append(path)


class TestEditRecipeCommand:
    def test_redo_applies_new_recipe(self, store, image_path):
        gui = _FakeGui()
        cmd = recipe_commands.EditRecipeCommand(
            gui, image_path, Recipe(), Recipe(brightness=0.5),
        )
        cmd.redo()
        assert store.get_for_path(image_path).brightness == pytest.approx(0.5)

    def test_undo_restores_old_recipe(self, store, image_path):
        gui = _FakeGui()
        cmd = recipe_commands.EditRecipeCommand(
            gui, image_path,
            Recipe(brightness=0.1), Recipe(brightness=0.9),
        )
        cmd.redo()
        cmd.undo()
        assert store.get_for_path(image_path).brightness == pytest.approx(0.1)

    def test_redo_triggers_view_reload(self, store, image_path):
        gui = _FakeGui()
        cmd = recipe_commands.EditRecipeCommand(
            gui, image_path, Recipe(), Recipe(brightness=0.2),
        )
        cmd.redo()
        assert gui.reloads == [image_path]

    def test_reload_is_optional(self, store, image_path):
        class _Bare:
            pass
        cmd = recipe_commands.EditRecipeCommand(
            _Bare(), image_path, Recipe(), Recipe(brightness=0.3),
        )
        # Should not raise even without the reload hook.
        cmd.redo()

    def test_redo_undo_refresh_the_edited_photo_only(self, store, image_path):
        gui = _FakeGui()
        refreshed = []
        gui.reload_images_with_recipes = refreshed.append
        cmd = recipe_commands.EditRecipeCommand(gui, image_path, Recipe(), Recipe(contrast=.2))
        cmd.redo()
        cmd.undo()
        assert refreshed == [[image_path], [image_path]]
        assert not gui.reloads

    @pytest.mark.parametrize("step", ["undo", "redo"])
    @pytest.mark.parametrize("replacement", ["different", "same", "missing"])
    def test_history_only_updates_its_original_master(
            self, store, image_path, tmp_path, qapp, step, replacement):
        from pathlib import Path

        from PySide6.QtGui import QUndoStack

        gui, stack = _FakeGui(), QUndoStack()
        old, new, unrelated = Recipe(exposure=.5), Recipe(brightness=.6), Recipe(contrast=.4)
        other = tmp_path / "other.png"
        Image.new("RGB", (8, 8), (192, 0, 0)).save(other)
        store.set_for_path(str(other), unrelated)
        try:
            stack.push(recipe_commands.EditRecipeCommand(gui, image_path, old, new))
            if step == "redo":
                stack.undo()
            gui.reloads.clear()
            original = Path(image_path).rename(tmp_path / "original.png")
            if replacement != "missing":
                source = other if replacement == "different" else original
                Path(image_path).write_bytes(source.read_bytes())
            getattr(stack, step)()
            assert store.get_for_path(str(other)) == unrelated
            if replacement == "same":
                assert store.get_for_path(image_path) == (old if step == "undo" else new)
                assert gui.reloads == [image_path]
            else:
                assert not gui.reloads
                assert stack.count() == 0
        finally:
            stack.deleteLater()

    def test_text_defaults_to_edit_recipe(self, store, image_path):
        cmd = recipe_commands.EditRecipeCommand(
            _FakeGui(), image_path, Recipe(), Recipe(),
        )
        assert cmd.text() == "Edit recipe"

    def test_custom_text_is_preserved(self, store, image_path):
        cmd = recipe_commands.EditRecipeCommand(
            _FakeGui(), image_path, Recipe(), Recipe(), text="Brighten",
        )
        assert cmd.text() == "Brighten"

    def test_state_snapshot_is_deep_copy(self, store, image_path):
        """Mutating the caller's recipe after construction must not affect the command."""
        gui = _FakeGui()
        new = Recipe(brightness=0.5)
        cmd = recipe_commands.EditRecipeCommand(
            gui, image_path, Recipe(brightness=0.1), new,
        )
        new.brightness = 0.99  # mutate the caller's copy
        cmd.redo()
        # The stored recipe must reflect the snapshot, not the later mutation.
        assert store.get_for_path(image_path).brightness == pytest.approx(0.5)


class TestCommitRecipe:
    """Dialogs commit their recipe edits through ``commit_recipe``."""

    def test_pushes_one_undoable_step(self, store, image_path, qapp):
        from PySide6.QtGui import QUndoStack
        gui = _FakeGui()
        gui.undo_manager = QUndoStack()
        try:
            assert recipe_commands.commit_recipe(gui, image_path, Recipe(brightness=0.4), "Levels")
            assert store.get_for_path(image_path).brightness == pytest.approx(0.4)
            assert gui.undo_manager.count() == 1
            assert gui.undo_manager.undoText() == "Levels"
            gui.undo_manager.undo()
            assert (store.get_for_path(image_path) or Recipe()).brightness == pytest.approx(0.0)
            assert gui.reloads == [image_path, image_path]
        finally:
            gui.undo_manager.deleteLater()

    def test_unchanged_recipe_adds_no_step(self, store, image_path):
        gui = _FakeGui()
        assert recipe_commands.commit_recipe(gui, image_path, Recipe(), "Levels") is False
        assert gui.reloads == []

    def test_without_an_undo_stack_it_still_stores_and_reloads(self, store, image_path):
        gui = _FakeGui()
        assert recipe_commands.commit_recipe(gui, image_path, Recipe(contrast=0.2), "Curve")
        assert store.get_for_path(image_path).contrast == pytest.approx(0.2)
        assert gui.reloads == [image_path]

    def test_working_recipe_is_an_independent_copy(self, store, image_path):
        store.set_for_path(image_path, Recipe(brightness=0.1))
        copy = recipe_commands.working_recipe(image_path)
        copy.brightness = 0.9
        copy.extra["levels"] = {"enabled": True}
        stored = store.get_for_path(image_path)
        assert stored.brightness == pytest.approx(0.1)
        assert "levels" not in stored.extra

    def test_working_recipe_without_a_stored_one_is_blank(self, store, image_path):
        assert recipe_commands.working_recipe(image_path) == Recipe()
