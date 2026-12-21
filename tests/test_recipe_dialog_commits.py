"""Recipe dialogs commit through ``recipe_commands.commit_recipe``.

Split Toning and Masks used to call a viewer method that does not exist
(``reload_current_image``), so their edits never showed until the image was
reopened, and none of the recipe dialogs could be undone.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QUndoStack

from Imervue.gpu_image_view.actions import recipe_commands
from Imervue.gui import masks_dialog, split_toning_dialog
from Imervue.image.masks import Mask
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore


@pytest.fixture
def store(tmp_path, monkeypatch):
    fresh = RecipeStore(store_path=tmp_path / "recipes.json")
    monkeypatch.setattr(recipe_commands, "recipe_store", fresh)
    return fresh


@pytest.fixture
def path(tmp_path):
    image = tmp_path / "a.png"
    Image.fromarray(np.zeros((4, 4, 3), dtype=np.uint8)).save(image)
    return str(image)


@pytest.fixture
def viewer(qapp):
    reloads: list[str] = []
    stack = QUndoStack()
    yield SimpleNamespace(
        undo_manager=stack, reloads=reloads,
        reload_current_image_with_recipe=reloads.append,
    )
    stack.deleteLater()


def _slider(value: int) -> SimpleNamespace:
    return SimpleNamespace(value=lambda: value)


def test_split_toning_reloads_and_can_be_undone(store, viewer, path):
    store.set_for_path(path, Recipe(exposure=0.5))
    accepted: list[bool] = []
    fake = SimpleNamespace(
        _path=path, _viewer=viewer,
        _shadow_hue=_slider(200), _shadow_sat=_slider(30),
        _highlight_hue=_slider(40), _highlight_sat=_slider(20), _balance=_slider(0),
        accept=lambda: accepted.append(True),
    )
    split_toning_dialog.SplitToningDialog._save(fake)
    stored = store.get_for_path(path)
    assert stored.extra["split_toning"]["shadow_hue"] == pytest.approx(200.0)
    assert stored.exposure == pytest.approx(0.5)
    assert viewer.reloads == [path]
    assert accepted == [True]
    viewer.undo_manager.undo()
    assert "split_toning" not in store.get_for_path(path).extra


def test_masks_reloads_and_can_be_undone(store, viewer, path):
    radial = Mask(mask_type="radial", params={"cx": 2.0, "cy": 2.0})
    fake = SimpleNamespace(_path=path, _viewer=viewer, _masks=[radial], accept=lambda: None)
    masks_dialog.MasksDialog._save(fake)
    assert store.get_for_path(path).extra["masks"][0]["type"] == "radial"
    assert viewer.reloads == [path]
    assert viewer.undo_manager.undoText() == "Masks"
