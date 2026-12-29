"""Qt smoke tests for the develop-preset browser dialog.

Plain QDialog (no QOpenGLWidget), so no headless-CI skip. The dialogs are
monkeypatched and any actual store writes go to a temporary directory.
"""
from __future__ import annotations

import json
import os
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QInputDialog, QMessageBox, QPushButton

from Imervue.gui import develop_presets_dialog as mod
from Imervue.gui.develop_presets_dialog import DevelopPresetsDialog
from Imervue.image import file_stat, recipe_file_identity
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore
from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict as zh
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


@pytest.fixture
def source_viewer(qapp, tmp_path, monkeypatch):
    viewer = _viewer([])
    source = tmp_path / "photo.png"
    source.write_bytes(b"original")
    viewer.model.images[0] = str(source)
    store = RecipeStore(tmp_path / "edits.json")
    monkeypatch.setattr(mod, "recipe_store", store)
    monkeypatch.setattr(QMessageBox, "warning", lambda *_: pytest.fail("unexpected warning"))
    monkeypatch.setattr(QMessageBox, "question", lambda *_: pytest.fail("unexpected question"))
    return viewer


@pytest.mark.parametrize("exposure", [0.0, 1.0])
def test_save_current_as_adds_a_preset(source_viewer, monkeypatch, exposure):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Warm", True))
    if exposure:
        mod.recipe_store.set_for_path(source_viewer.model.images[0], Recipe(exposure=exposure))
    dlg = DevelopPresetsDialog(source_viewer)
    dlg._save_current_as()
    assert dlg._store.get("Warm").exposure == exposure
    dlg.deleteLater()


@pytest.mark.parametrize("source", [
    "masks", "layers", "curve", "current", "legacy", "unreadable", "neutral",
    "valid_legacy", "cancel",
])
def test_save_from_damaged_or_legacy_recipe_never_rewrites_the_source(
        source_viewer, monkeypatch, source):
    _seed()
    store = mod.recipe_store
    current, legacy = recipe_file_identity.file_identities(source_viewer.model.images[0])
    entries = {"unrelated": {"recipe": "broken"}}
    if source in {"masks", "layers"}:
        entries[current] = {"recipe": {"extra": {source: True}}}
    elif source == "curve":
        entries[current] = {"recipe": {"tone_curve_rgb": None}}
    elif source in {"current", "legacy"}:
        entries[current if source == "current" else legacy] = {"recipe": {"crop": ["bad"]}}
    elif source in {"valid_legacy", "cancel"}:
        entries[legacy] = {"recipe": {"exposure": 1.25}}
    original = b"invalid" if source == "unreadable" else json.dumps(entries).encode()
    store.path.write_bytes(original)
    warnings, saves = [], []
    name = "New" if source == "layers" else "Existing"
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict",
                        {"develop_preset_invalid_source": "無法儲存這項調整"})
    monkeypatch.setattr(mod, "schedule_save", lambda: saves.append(True))
    monkeypatch.setattr(QInputDialog, "getText", lambda *_: (name, True))
    answer = QMessageBox.StandardButton.No if source == "cancel" else QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *_: answer)
    monkeypatch.setattr(QMessageBox, "warning", lambda _, __, text: warnings.append(text))
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        dlg._list.setCurrentRow(0)
        success = source in {"neutral", "valid_legacy"}
        if not success:
            monkeypatch.setattr(dlg, "_refresh", lambda *_: pytest.fail("unexpected refresh"))
        dlg._save_current_as()
        expected = {"neutral": 0, "valid_legacy": 1.25}.get(source, 0.5)
        assert dlg._store.get("Existing").exposure == expected
        assert dlg._store.names() == ["Existing"] and dlg._selected_name() == "Existing"
        assert saves == ([True] if success else [])
        assert warnings == ([] if success or source == "cancel" else ["無法儲存這項調整"])
        assert store.path.read_bytes() == original
    finally:
        dlg.deleteLater()


def test_save_cancelled_adds_nothing(source_viewer, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("", False))
    dlg = DevelopPresetsDialog(source_viewer)
    dlg._save_current_as()
    assert user_setting_dict.get("develop_presets", {}) == {}
    dlg.deleteLater()


@pytest.mark.parametrize("existing", [Recipe(exposure=-1).to_dict(), "unreadable"])
def test_save_confirms_the_full_trimmed_name_with_default_no(source_viewer, monkeypatch, existing):
    _seed()
    name = "Night & Stars " + "夜" * 64
    presets = user_setting_dict["develop_presets"]
    presets[name] = existing
    prompts, saves, reads = [], [], []
    buttons = QMessageBox.StandardButton
    answers = iter([buttons.No, buttons.Yes])
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", zh)
    monkeypatch.setattr(mod, "schedule_save", lambda: saves.append(True))
    path = source_viewer.model.images[0]
    mod.recipe_store.set_for_path(path, Recipe(exposure=2))
    get = mod.recipe_store.get
    monkeypatch.setattr(mod.recipe_store, "get", lambda key: reads.append(key) or get(key))
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("  " + name + "  ", True))
    monkeypatch.setattr(QMessageBox, "question",
                        lambda _, *args: prompts.append(args) or next(answers))
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        dlg._list.setCurrentRow(0)
        dlg._save_current_as()
        assert prompts == [(
            zh["develop_preset_overwrite_title"],
            zh["paint_brush_presets_overwrite_confirm"].format(name=name),
            buttons.Yes | buttons.No, buttons.No,
        )]
        assert presets[name] == existing and dlg._selected_name() == "Existing"
        assert not saves and not reads
        dlg._save_current_as()
        assert prompts[0] == prompts[1] and saves == [True]
        assert reads == [mod.recipe_store.identity_for(path)]
        assert dlg._selected_name() == name and dlg._store.get(name).exposure == 2
        assert set(presets) == {"Existing", name}
    finally:
        dlg.deleteLater()


def test_localized_save_and_rename_preserve_selection_until_success(source_viewer, monkeypatch):
    _seed()
    presets = user_setting_dict["develop_presets"]
    presets["existing"] = Recipe(exposure=1).to_dict()
    prompts, warnings, saves, scrolled = [], [], [], []
    answers = iter([("New", False), (" ", True), (" Other ", True), ("Other", False),
                    (" ", True), (" Other ", True), (" existing ", True), (" OTHER ", True)])
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", zh)
    monkeypatch.setattr(mod, "schedule_save", lambda: saves.append(True))
    mod.recipe_store.set_for_path(source_viewer.model.images[0], Recipe(exposure=2))
    monkeypatch.setattr(QInputDialog, "getText",
                        lambda _, *args, **kw: prompts.append((args, kw)) or next(answers))
    monkeypatch.setattr(QMessageBox, "warning", lambda _, *args: warnings.append(args))
    monkeypatch.setattr(QMessageBox, "question", lambda *_: pytest.fail("unexpected overwrite"))
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        assert dlg.windowTitle() == zh["develop_presets_title"].removesuffix("…")
        assert [b.text() for b in dlg.findChildren(QPushButton)] == [
            zh[key] for key in ("develop_preset_save_as", "workspace_rename", "workspace_delete",
                                "develop_preset_apply_current", "develop_preset_apply_selection",
                                "develop_preset_merge")
        ]
        dlg._list.setCurrentRow(0)
        monkeypatch.setattr(dlg._list, "scrollToItem", lambda item: scrolled.append(item.text()))
        for _ in range(2):
            dlg._save_current_as()
            assert dlg._selected_name() == "Existing" and not saves
        dlg._save_current_as()
        assert prompts[-1] == ((zh["develop_preset_save_title"],
                                zh["paint_brush_presets_save_label"]), {})
        assert dlg._selected_name() == "Other" and scrolled == ["Other"]
        for _ in range(4):
            dlg._rename()
            assert dlg._selected_name() == "Other" and saves == [True]
        assert prompts[-1] == ((zh["paint_brush_presets_rename_title"],
                                zh["paint_brush_presets_rename_label"]), {"text": "Other"})
        assert warnings == [(zh["paint_brush_presets_rename_title"],
                             zh["develop_preset_rename_conflict"].format(name="existing"))]
        assert dlg._store.get("existing").exposure == 1
        dlg._rename()
        assert saves == [True, True] and scrolled == ["Other", "OTHER"]
        assert set(presets) == {"Existing", "existing", "OTHER"}
        assert dlg._selected_name() == "OTHER" and dlg._store.get("OTHER").exposure == 2
    finally:
        dlg.deleteLater()


@pytest.mark.parametrize("change", [
    "missing", "navigated", "removed", "replaced", "after_read", "gone_after_read",
    "preset_changed", "new_target",
])
def test_nested_prompt_changes_cannot_publish_unconfirmed_presets(
        source_viewer, tmp_path, monkeypatch, change):
    _seed()
    source = tmp_path / "photo.png"
    mod.recipe_store.set_for_path(str(source), Recipe(exposure=1.25))
    presets = user_setting_dict["develop_presets"]
    name = "Later" if change == "new_target" else "Existing"
    warnings, saves = [], []
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", {
        "develop_preset_source_changed": "來源已變更", "develop_preset_changed": "預設已變更",
    })
    monkeypatch.setattr(QMessageBox, "warning", lambda _, __, text: warnings.append(text))
    monkeypatch.setattr(mod, "schedule_save", lambda: saves.append(True))
    monkeypatch.setattr(QInputDialog, "getText", lambda *_: (name, True))
    if change == "missing":
        source.rename(tmp_path / "gone.png")

    def replace():
        replacement = tmp_path / "other.png"
        replacement.write_bytes(b"replaced")
        stamp = source.stat().st_mtime_ns
        os.utime(replacement, ns=(stamp, stamp))
        os.replace(replacement, source)

    def ask(*_args):
        if change == "navigated":
            source_viewer.current_index = 1
        elif change == "removed":
            source.rename(tmp_path / "removed.png")
        elif change == "replaced":
            replace()
        elif change == "preset_changed":
            presets[name]["exposure"] = -1
        return QMessageBox.StandardButton.Yes

    get = mod.recipe_store.get

    def read(key):
        result = get(key)
        if change == "after_read":
            replace()
        elif change == "gone_after_read":
            source.rename(tmp_path / "removed.png")
        elif change == "new_target":
            presets[name] = {"exposure": -1}
        return result

    monkeypatch.setattr(QMessageBox, "question", ask)
    monkeypatch.setattr(mod.recipe_store, "get", read)
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        dlg._list.setCurrentRow(0)
        dlg._save_current_as()
        target_changed = change in {"preset_changed", "new_target"}
        assert not saves and dlg._selected_name() == "Existing"
        assert presets[name]["exposure"] == (-1 if target_changed else 0.5)
        assert warnings == ["預設已變更" if target_changed else "來源已變更"]
    finally:
        dlg.deleteLater()


@pytest.mark.parametrize("replacement", [False, True], ids=["in_place", "no_file_id"])
@pytest.mark.parametrize("when", ["unchanged", "before_open", "during_prompt", "after_lookup"])
def test_save_resamples_when_size_and_time_cannot_distinguish_the_photo(
        source_viewer, tmp_path, monkeypatch, replacement, when):
    _seed()
    source, other = tmp_path / "photo.png", tmp_path / "other.png"
    other.write_bytes(b"replaced")
    before = source.stat()
    for module in (file_stat, recipe_file_identity):
        monkeypatch.setattr(module, "file_id_from_stat", lambda _: None if replacement else (1, 7))
    mod.recipe_store.set_for_path(str(source), Recipe(exposure=1.25))
    mod.recipe_store.set_for_path(str(other), Recipe(exposure=-1))
    warnings, saves = [], []

    def change_photo():
        if replacement:
            os.replace(other, source)
        else:
            source.write_bytes(other.read_bytes())
        os.utime(source, ns=(before.st_mtime_ns, before.st_mtime_ns))
        after = source.stat()
        assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)

    def confirm(*_args):
        if when == "during_prompt":
            change_photo()
        return QMessageBox.StandardButton.Yes

    get = mod.recipe_store.get

    def read(key):
        result = get(key)
        if when == "after_lookup":
            change_photo()
        return result

    if when == "before_open":
        change_photo()
    monkeypatch.setattr(mod, "schedule_save", lambda: saves.append(True))
    monkeypatch.setattr(mod.recipe_store, "get", read)
    monkeypatch.setattr(QInputDialog, "getText", lambda *_: ("Existing", True))
    monkeypatch.setattr(QMessageBox, "question", confirm)
    monkeypatch.setattr(QMessageBox, "warning", lambda _, __, text: warnings.append(text))
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        dlg._save_current_as()
        stale = when in {"during_prompt", "after_lookup"}
        expected = {"unchanged": 1.25, "before_open": -1}.get(when, 0.5)
        assert dlg._store.get("Existing").exposure == expected
        assert len(warnings) == int(stale) and len(saves) == int(not stale)
    finally:
        dlg.deleteLater()


@pytest.mark.parametrize("action", ["_rename", "_delete"])
def test_late_changes_to_selected_preset_survive_confirmation(qapp, monkeypatch, action):
    _seed()
    warnings = []

    def change(*_args, **kwargs):
        user_setting_dict["develop_presets"]["Existing"]["exposure"] = 2
        return ("New", True) if action == "_rename" else QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QInputDialog, "getText", change)
    monkeypatch.setattr(QMessageBox, "question", change)
    monkeypatch.setattr(QMessageBox, "warning", lambda _, __, text: warnings.append(text))
    monkeypatch.setattr(mod, "schedule_save", lambda: pytest.fail("unexpected save"))
    dlg = DevelopPresetsDialog(_viewer([]))
    try:
        dlg._list.setCurrentRow(0)
        getattr(dlg, action)()
        assert len(warnings) == 1 and dlg._selected_name() == "Existing"
        assert dlg._store.get("Existing").exposure == 2
    finally:
        dlg.deleteLater()


def test_confirmations_and_conflicts_render_literal_names(source_viewer, monkeypatch):
    name = "Night<br>Print & <i>blue</i>"
    _seed(name)
    user_setting_dict["develop_presets"]["A"] = {}
    messages = []

    def capture(_parent, title, text, *_buttons):
        document = QTextDocument()
        document.setHtml(text)
        messages.append(document.toPlainText())
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", capture)
    monkeypatch.setattr(QMessageBox, "warning", capture)
    monkeypatch.setattr(QInputDialog, "getText", lambda *_, **kw: (name, True))
    dlg = DevelopPresetsDialog(source_viewer)
    try:
        dlg._save_current_as()
        dlg._list.setCurrentRow(0)
        dlg._rename()
        dlg._list.setCurrentRow(1)
        dlg._delete()
        assert len(messages) == 3 and all(name in message for message in messages)
    finally:
        dlg.deleteLater()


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
    reports = []
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", zh)
    monkeypatch.setattr(QMessageBox, "information", lambda _, *args: reports.append(args))
    dlg = DevelopPresetsDialog(viewer)
    try:
        dlg._list.setCurrentRow(0)
        getattr(dlg, action)()
        expected = [str(first)] if action == "_apply_current" else [str(second), str(first)]
        viewer.model.images = viewer.selected_tiles = [str(missing)]
        getattr(dlg, action)()
        assert refreshed == [expected] and not legacy
        if action == "_apply_current":
            assert not reports
        else:
            key = "develop_preset_merged" if action == "_merge_selection" else "develop_preset_applied"
            assert reports == [(dlg.windowTitle(), zh[key].format(count=n)) for n in (2, 0)]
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


@pytest.mark.parametrize("invalid", ["broken", {"tone_curve_rgb": [[0]]}])
def test_unreadable_selection_warns_instead_of_applying(qapp, monkeypatch, invalid):
    _seed()
    user_setting_dict["develop_presets"]["Existing"] = invalid
    warnings = []
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict",
                        {"develop_preset_unreadable": "請另選預設。"})
    monkeypatch.setattr(QMessageBox, "warning", lambda _, *args: warnings.append(args))
    monkeypatch.setattr(mod, "write_preset", lambda *_a, **_kw: pytest.fail("invalid write"))
    dlg = DevelopPresetsDialog(_viewer([]))
    try:
        dlg._apply_current()
        assert not warnings
        dlg._list.setCurrentRow(0)
        dlg._apply_current()
        assert warnings == [(dlg.windowTitle(), "請另選預設。")]
        assert dlg._selected_name() == "Existing"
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

