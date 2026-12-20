"""Tests for the Modify tab's one Undo order across strokes and develop edits."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from PIL import Image
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import QMainWindow, QSplitter

from Imervue.gui.edit_history import ANNOTATION, RECIPE, EditHistory
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore


# ---------------------------------------------------------------------------
# EditHistory — the pure order
# ---------------------------------------------------------------------------

def test_undo_and_redo_follow_the_order_of_edits():
    history = EditHistory()
    assert history.next_undo() is None and history.next_redo() is None
    history.pushed(ANNOTATION)
    history.pushed(RECIPE)
    assert history.next_undo() == RECIPE
    history.undone(RECIPE)
    assert history.next_undo() == ANNOTATION and history.next_redo() == RECIPE
    history.undone(ANNOTATION)
    assert history.next_redo() == ANNOTATION
    history.redone(ANNOTATION)
    assert history.next_redo() == RECIPE


def test_a_new_edit_drops_the_redo_list_and_reset_clears_all():
    history = EditHistory()
    history.pushed(RECIPE)
    history.undone(RECIPE)
    history.pushed(ANNOTATION)
    assert history.next_redo() is None
    history.reset()
    assert history.next_undo() is None


def test_an_undo_of_a_kind_takes_its_latest_entry():
    history = EditHistory()
    for kind in (ANNOTATION, RECIPE, ANNOTATION, RECIPE):
        history.pushed(kind)
    history.undone(ANNOTATION)                  # e.g. the Annotate section's own Undo
    assert history.next_undo() == RECIPE
    history.undone(RECIPE)
    history.undone(RECIPE)
    assert history.next_undo() == ANNOTATION


# ---------------------------------------------------------------------------
# Through the Modify panel
# ---------------------------------------------------------------------------

class _RecipeCommand(QUndoCommand):
    """What the viewer pushes for a committed develop edit (EditRecipeCommand)."""

    def __init__(self, store, path, old, new):
        super().__init__("recipe")
        self.path, self._store, self._old, self._new = path, store, old, new

    def redo(self):
        self._store.set_for_path(self.path, self._new)

    def undo(self):
        self._store.set_for_path(self.path, self._old)


class _Stroke(QUndoCommand):
    def __init__(self, log):
        super().__init__("stroke")
        self._log = log

    def redo(self):
        self._log.append("stroke+")

    def undo(self):
        self._log.append("stroke-")


@pytest.fixture
def panel(qapp, monkeypatch, tmp_path):
    from Imervue.gui import develop_panel as develop_panel_mod
    store = RecipeStore(store_path=tmp_path / "recipes.json")
    monkeypatch.setattr(develop_panel_mod, "recipe_store", store)
    window = QMainWindow()
    stub = MagicMock()
    stub.main_window = window
    from Imervue.gui.develop_panel import DevelopPanel
    p = DevelopPanel(stub)
    p.recipe_committed.connect(
        lambda path, old, new: p._undo_stack.push(_RecipeCommand(store, path, old, new)))
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.addWidget(p.build_left_panel())
    splitter.addWidget(p.build_right_panel())
    image = tmp_path / "photo.png"
    Image.new("RGB", (40, 30), (90, 90, 90)).save(image)
    p.bind_to_path(str(image))
    yield p, store, str(image)
    splitter.setParent(None)
    splitter.deleteLater()
    p.setParent(None)
    p.deleteLater()
    window.close()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_ctrl_z_takes_back_the_latest_edit_whichever_kind(panel):
    p, store, path = panel
    log = []
    p._canvas_undo_stack.push(_Stroke(log))            # a stroke
    p._current = Recipe(brightness=0.4)                  # then a slider
    p._commit_recipe()
    assert store.get_for_path(path).brightness == pytest.approx(0.4)
    assert p.undo_last_edit() is True                    # the slider first
    assert (store.get_for_path(path) or Recipe()).brightness == pytest.approx(0.0)
    assert log == ["stroke+"]
    assert p.undo_last_edit() is True                    # then the stroke
    assert log == ["stroke+", "stroke-"]
    assert p.undo_last_edit() is False                   # nothing left
    assert p.redo_last_edit() is True                    # the stroke comes back first
    assert log[-1] == "stroke+"
    assert p.redo_last_edit() is True
    assert store.get_for_path(path).brightness == pytest.approx(0.4)


def test_a_pending_slider_move_is_what_undo_takes_back(panel):
    p, store, path = panel
    p._debounce.setInterval(60_000)                      # still waiting to commit
    p._current = Recipe(contrast=0.3)
    assert p.undo_last_edit() is True
    assert (store.get_for_path(path) or Recipe()).contrast == pytest.approx(0.0)


def test_the_annotate_buttons_are_noticed(panel):
    p, _store, _path = panel
    log = []
    p._canvas_undo_stack.push(_Stroke(log))
    p._canvas_undo_stack.undo()                          # the section's own Undo button
    assert p._edit_history.next_undo() is None
    p._canvas_undo_stack.redo()                          # and its Redo
    assert p._edit_history.next_undo() == ANNOTATION


def test_the_canvas_keys_use_the_panel_order(panel):
    p, _store, _path = panel
    assert p._canvas.undo_handler == p.undo_last_edit
    assert p._canvas.redo_handler == p.redo_last_edit


def test_another_picture_starts_a_new_order(panel, tmp_path):
    p, _store, _path = panel
    p._canvas_undo_stack.push(_Stroke([]))
    other = tmp_path / "other.png"
    Image.new("RGB", (20, 20)).save(other)
    p.bind_to_path(str(other))
    assert p._edit_history.next_undo() is None


def test_ctrl_z_on_the_canvas_runs_the_panel_undo(panel):
    from PySide6.QtTest import QTest
    p, store, path = panel
    p._current = Recipe(brightness=0.2)
    p._commit_recipe()
    QTest.keyClick(p._canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert (store.get_for_path(path) or Recipe()).brightness == pytest.approx(0.0)
    QTest.keyClick(p._canvas, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert store.get_for_path(path).brightness == pytest.approx(0.2)
