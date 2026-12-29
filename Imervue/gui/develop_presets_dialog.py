"""Develop-preset browser: save the current recipe as a named preset and apply
presets to the current image or a tile selection (batch sync).

The CRUD and apply logic live in :mod:`Imervue.image.develop_presets`; this
dialog is the thin Qt front-end over them.
"""
from __future__ import annotations

import logging
import os

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from Imervue.gpu_image_view.actions.recipe_commands import notify_recipe_changes
from Imervue.gui.dialog_rows import confirm
from Imervue.gui.live_language import literal_text, preserve_item_names
from Imervue.image.develop_presets import DevelopPresetStore, write_preset
from Imervue.image.file_stat import reconcile_file_stats
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_file_identity import RecipeSourceChangedError, observed_file_identities
from Imervue.image.recipe_store import recipe_store
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict

logger = logging.getLogger("Imervue.gui.develop_presets_dialog")


class DevelopPresetsDialog(QDialog):
    """Save / apply / rename / delete named develop presets."""

    def __init__(self, viewer, parent=None) -> None:
        super().__init__(parent)
        self._viewer = viewer
        self._store = DevelopPresetStore(user_setting_dict)
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("develop_presets_dialog_title", "Develop Presets"))
        self.resize(360, 420)
        self._list = QListWidget(self)
        preserve_item_names(self._list)
        layout = QVBoxLayout(self)
        layout.addWidget(self._list)
        layout.addLayout(self._build_buttons())
        self._refresh()

    def _build_buttons(self) -> QVBoxLayout:
        lang = language_wrapper.language_word_dict
        outer = QVBoxLayout()
        manage = QHBoxLayout()
        self._add_button(manage, lang.get("develop_preset_save_as", "Save Current As…"),
                         self._save_current_as)
        self._add_button(manage, lang.get("workspace_rename", "Rename"), self._rename)
        self._add_button(manage, lang.get("workspace_delete", "Delete"), self._delete)
        apply_row = QHBoxLayout()
        self._add_button(apply_row, lang.get("develop_preset_apply_current", "Apply to Current"),
                         self._apply_current)
        self._add_button(apply_row,
                         lang.get("develop_preset_apply_selection", "Apply to Selection"),
                         self._apply_selection)
        self._add_button(apply_row, lang.get("develop_preset_merge", "Merge Adjustments"),
                         self._merge_selection)
        outer.addLayout(manage)
        outer.addLayout(apply_row)
        return outer

    def _add_button(self, row: QHBoxLayout, text: str, slot) -> None:
        button = QPushButton(text, self)
        button.clicked.connect(slot)
        row.addWidget(button)

    def _refresh(self, selected: str | None = None) -> None:
        names = self._store.names()
        self._list.clear()
        self._list.addItems(names)
        if selected is not None:
            self._list.setCurrentRow(names.index(selected))
            self._list.scrollToItem(self._list.currentItem())

    # -- helpers ------------------------------------------------------

    def _selected_name(self) -> str | None:
        item = self._list.currentItem()
        return item.text() if item is not None else None

    def _current_path(self) -> str | None:
        images = getattr(self._viewer.model, "images", [])
        idx = getattr(self._viewer, "current_index", -1)
        return str(images[idx]) if 0 <= idx < len(images) else None

    def _target_paths(self) -> list[str]:
        selected = getattr(self._viewer, "selected_tiles", None)
        if selected:
            return [str(p) for p in selected]
        path = self._current_path()
        return [path] if path else []

    def _unchanged(self, name: str, expected: tuple[bool, object]) -> bool:
        if self._store.snapshot(name) == expected:
            return True
        message = language_wrapper.language_word_dict.get(
            "develop_preset_changed",
            "The preset changed. Check the latest settings and try again.")
        QMessageBox.warning(self, self.windowTitle(), message)
        return False

    def _confirmed_recipe(
        self, path: str, identities: tuple[str, str], before: os.stat_result,
    ) -> Recipe | None:
        if path != self._current_path():
            raise RecipeSourceChangedError
        recipe = recipe_store.get_for_preset(*identities)
        current, after = observed_file_identities(path, refresh=True)
        if path != self._current_path() or current != identities:
            raise RecipeSourceChangedError
        if not reconcile_file_stats(before, after)[0]:
            raise RecipeSourceChangedError
        return recipe

    # -- actions ------------------------------------------------------

    def _save_current_as(self) -> None:
        path = self._current_path()
        if path is None:
            return
        lang = language_wrapper.language_word_dict
        try:
            identities, version = observed_file_identities(path, refresh=True)
            if not identities[0] or version is None or not version.st_size:
                raise RecipeSourceChangedError
            name, ok = QInputDialog.getText(
                self, lang.get("develop_preset_save_title", "Save Preset"),
                lang.get("paint_brush_presets_save_label", "Preset name:"))
            name = name.strip()
            if not ok or not name:
                return
            target = self._store.snapshot(name)
            if target[0]:
                question = lang.get("paint_brush_presets_overwrite_confirm",
                                    "A preset named '{name}' already exists. Overwrite it?")
                title = lang.get("develop_preset_overwrite_title", "Overwrite Preset?")
                if not confirm(self, title, literal_text(question.format(name=name))):
                    return
            recipe = self._confirmed_recipe(path, identities, version)
        except (OSError, RecipeSourceChangedError):
            message = lang.get(
                "develop_preset_source_changed",
                "The photo changed or is unavailable. Select the photo again and retry.")
            QMessageBox.warning(self, self.windowTitle(), message)
            return
        if not self._unchanged(name, target):
            return
        if recipe is None or not self._store.save(name, recipe):
            message = lang.get(
                "develop_preset_invalid_source",
                "Could not save the preset. Check this photo’s adjustments and try again.")
            QMessageBox.warning(self, self.windowTitle(), message)
            return
        schedule_save()
        self._refresh(name)

    def _rename(self) -> None:
        name = self._selected_name()
        if name is None:
            return
        lang = language_wrapper.language_word_dict
        title = lang.get("paint_brush_presets_rename_title", "Rename Preset")
        label = lang.get("paint_brush_presets_rename_label", "New name:")
        previous = self._store.snapshot(name)
        new, ok = QInputDialog.getText(self, title, label, text=name)
        new = new.strip()
        if not ok or not new or name == new:
            return
        if new in self._store.names():
            message = lang.get("develop_preset_rename_conflict",
                               "A preset named '{name}' already exists. Choose a different name.")
            QMessageBox.warning(self, title, literal_text(message.format(name=new)))
            return
        if self._unchanged(name, previous) and self._store.rename(name, new):
            schedule_save()
            self._refresh(new)

    def _delete(self) -> None:
        name = self._selected_name()
        if name is None:
            return
        lang = language_wrapper.language_word_dict
        previous = self._store.snapshot(name)
        title = lang.get("develop_preset_delete_title", "Delete Preset")
        question = lang.get("develop_preset_delete_confirm", "Delete '{name}'?").format(name=name)
        if confirm(self, title, literal_text(question)) and self._unchanged(name, previous):
            self._store.delete(name)
            schedule_save()
            self._refresh()

    def _apply_current(self) -> None:
        path = self._current_path()
        if path is not None:
            self._apply([path])

    def _apply_selection(self) -> None:
        self._apply(report=language_wrapper.language_word_dict.get(
            "develop_preset_applied", "Applied to {count} image(s)."))

    def _merge_selection(self) -> None:
        self._apply(merge=True, report=language_wrapper.language_word_dict.get(
            "develop_preset_merged", "Merged adjustments into {count} image(s)."))

    def _apply(
        self, paths: list[str] | None = None, *, merge: bool = False, report: str = "",
    ) -> None:
        recipe = self._selected_recipe()
        if recipe is None:
            if self._selected_name() is not None:
                message = language_wrapper.language_word_dict.get(
                    "develop_preset_unreadable",
                    "This preset cannot be read. Choose another preset or save it again.")
                QMessageBox.warning(self, self.windowTitle(), message)
            return
        try:
            if paths is None:
                paths = self._target_paths()
            changes = write_preset(recipe, paths, recipe_store, merge=merge)
        except (OSError, ValueError, RuntimeError) as exc:
            logger.exception("Could not apply develop preset")
            message = language_wrapper.language_word_dict.get(
                "annotation_save_failed", "Save failed")
            QMessageBox.warning(self, self.windowTitle(), f"{message}\n{exc}")
            return
        notify_recipe_changes(self._viewer, changes)
        if report:
            QMessageBox.information(
                self, self.windowTitle(), report.format(count=len(changes.paths)))

    def _selected_recipe(self) -> Recipe | None:
        name = self._selected_name()
        return self._store.get(name) if name is not None else None


def open_develop_presets_dialog(viewer) -> None:
    """Open the develop-preset browser for *viewer*."""
    parent = getattr(viewer, "main_window", viewer)
    DevelopPresetsDialog(viewer, parent).exec()
