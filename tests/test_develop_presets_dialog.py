"""Qt smoke tests for the develop-preset browser dialog.

Plain QDialog (no QOpenGLWidget), so no headless-CI skip. The dialogs are
monkeypatched and any actual store writes go to a temporary directory.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QInputDialog, QMessageBox

from Imervue.gui import develop_presets_dialog as mod
from Imervue.gui.develop_presets_dialog import DevelopPresetsDialog
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore
from Imervue.user_settings.user_setting_dict import user_setting_dict


def _viewer(reload_calls):
    return SimpleNamespace(
        model=SimpleNamespace(images=["a.png", "b.png"]),
        current_index=0,
        selected_tiles=set(),
        main_window=None,
        reload_current_image_with_recipe=lambda: reload_calls.append(True),
    )


def _seed(name="Existing", exposure=0.5):
    user_setting_dict["develop_presets"] = {name: Recipe(exposure=exposure).to_dict()}


def test_list_shows_existing_presets(qapp):
    _seed()
    dlg = DevelopPresetsDialog(_viewer([]))
    assert [dlg._list.item(i).text() for i in range(dlg._list.count())] == ["Existing"]


def test_save_current_as_adds_a_preset(qapp, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Warm", True))
    monkeypatch.setattr(mod.recipe_store, "get_for_path", lambda _p: Recipe(exposure=1.0))
    dlg = DevelopPresetsDialog(_viewer([]))
    dlg._save_current_as()
    assert "Warm" in user_setting_dict["develop_presets"]


def test_save_cancelled_adds_nothing(qapp, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("", False))
    dlg = DevelopPresetsDialog(_viewer([]))
    dlg._save_current_as()
    assert user_setting_dict.get("develop_presets", {}) == {}


def test_delete_removes_selected_preset(qapp, monkeypatch):
    _seed()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    dlg = DevelopPresetsDialog(_viewer([]))
    dlg._list.setCurrentRow(0)
    dlg._delete()
    assert user_setting_dict["develop_presets"] == {}


def test_apply_to_current_writes_recipe_and_reloads(qapp, monkeypatch):
    _seed(exposure=0.7)
    writes: list[tuple] = []
    reloads: list[bool] = []
    store = SimpleNamespace(set_for_path=lambda path, recipe: writes.append((path, recipe.exposure)))
    monkeypatch.setattr(mod, "recipe_store", store)
    dlg = DevelopPresetsDialog(_viewer(reloads))
    dlg._list.setCurrentRow(0)
    dlg._apply_current()
    assert writes == [("a.png", 0.7)]
    assert reloads == [True]


def test_apply_to_selection_targets_selected_tiles(qapp, monkeypatch):
    _seed(exposure=0.2)
    writes: list[str] = []
    store = SimpleNamespace(set_for_path=lambda path, recipe: writes.append(path))
    monkeypatch.setattr(mod, "recipe_store", store)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    viewer = _viewer([])
    viewer.selected_tiles = {"b.png", "c.png"}
    dlg = DevelopPresetsDialog(viewer)
    dlg._list.setCurrentRow(0)
    dlg._apply_selection()
    assert sorted(writes) == ["b.png", "c.png"]


@pytest.mark.parametrize("action", ["_apply_current", "_apply_selection", "_merge_selection"])
def test_only_committed_preset_paths_refresh_once(qapp, tmp_path, monkeypatch, action):
    _seed()
    legacy, refreshed = [], []
    viewer = _viewer(legacy)
    first, second, missing = (tmp_path / name for name in ("one.png", "two.png", "gone.png"))
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    viewer.model.images = [str(first)]
    viewer.selected_tiles = [second, missing, first]
    viewer.reload_images_with_recipes = refreshed.append
    monkeypatch.setattr(mod, "recipe_store", RecipeStore(tmp_path / "recipes.json"))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    dlg = DevelopPresetsDialog(viewer)
    try:
        dlg._list.setCurrentRow(0)
        getattr(dlg, action)()
        expected = [str(first)] if action == "_apply_current" else [str(second), str(first)]
        viewer.model.images = viewer.selected_tiles = [str(missing)]
        getattr(dlg, action)()
        assert refreshed == [expected] and not legacy
    finally:
        dlg.deleteLater()


@pytest.mark.parametrize("action", ["_apply_current", "_apply_selection", "_merge_selection"])
@pytest.mark.parametrize("failure", ["locked", "invalid"])
def test_failed_apply_warns_and_keeps_the_selection(qapp, tmp_path, monkeypatch, action, failure):
    _seed()
    if failure == "invalid":
        user_setting_dict["develop_presets"]["Existing"]["extra"] = {"invalid": object()}
    reloads, notices = [], []
    viewer = _viewer(reloads)
    files = [tmp_path / name for name in viewer.model.images]
    for path in files:
        path.write_bytes(path.name.encode())
    viewer.model.images = list(map(str, files))
    viewer.selected_tiles = set(viewer.model.images)
    store = RecipeStore(tmp_path / "recipes.json")
    monkeypatch.setattr(mod, "recipe_store", store)
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", {"annotation_save_failed": "儲存失敗"})
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: notices.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: notices.append("success"))

    def refuse(*_args):
        raise PermissionError("locked")

    dlg = DevelopPresetsDialog(viewer)
    try:
        dlg._list.setCurrentRow(0)
        with monkeypatch.context() as patch:
            if failure == "locked":
                patch.setattr(os, "replace", refuse)
            getattr(dlg, action)()
        assert not reloads and len(store) == 0
        diagnostic = "locked" if failure == "locked" else "serializable"
        assert len(notices) == 1 and "儲存失敗" in notices[0] and diagnostic in notices[0]
        assert dlg._list.currentRow() == 0 and viewer.selected_tiles == set(viewer.model.images)
    finally:
        dlg.deleteLater()


def test_failed_selection_read_warns_before_applying(qapp, monkeypatch):
    _seed()
    warnings, reloads = [], []
    viewer = _viewer(reloads)
    viewer.selected_tiles = {"a.png", "b.png"}

    def fail():
        raise RuntimeError("selection unavailable")

    dlg = DevelopPresetsDialog(viewer)
    try:
        dlg._list.setCurrentRow(0)
        monkeypatch.setattr(dlg, "_target_paths", fail)
        monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
        monkeypatch.setattr(QMessageBox, "information", lambda *args: pytest.fail("false success"))
        dlg._apply_selection()
        assert len(warnings) == 1 and "selection unavailable" in warnings[0]
        assert not reloads and dlg._list.currentRow() == 0
        assert viewer.selected_tiles == {"a.png", "b.png"}
    finally:
        dlg.deleteLater()


def test_no_selection_apply_is_noop(qapp):
    _seed()
    dlg = DevelopPresetsDialog(_viewer([]))
    # Nothing selected in the list → no recipe → apply does nothing, no raise.
    dlg._apply_current()


def test_delete_confirmation_is_translated(qapp, monkeypatch):
    from Imervue.multi_language.language_wrapper import language_wrapper
    from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict

    _seed()
    monkeypatch.setattr(language_wrapper, "language_word_dict", traditional_chinese_word_dict)
    asked: list = []
    monkeypatch.setattr(QMessageBox, "question",
                        lambda _parent, title, text, *_buttons: asked.append((title, text))
                        or QMessageBox.StandardButton.No)
    dlg = DevelopPresetsDialog(_viewer([]))
    dlg._list.setCurrentRow(0)
    name = dlg._selected_name()
    dlg._delete()
    assert asked == [("刪除預設集", f"要刪除「{name}」嗎？")]

