"""Named develop presets and batch recipe sync.

A develop preset is a :class:`~Imervue.image.recipe.Recipe` saved under a
user-chosen name; applying one writes that recipe to one or more images through
the recipe store. The CRUD layer is Qt-free — it mutates the user-settings dict
and round-trips through ``Recipe.to_dict`` / ``Recipe.from_dict`` — so it is
unit-testable without any UI.
"""
from __future__ import annotations

from collections.abc import Iterable, Set
from copy import deepcopy
from typing import Any

from Imervue.image.recipe import Recipe
from Imervue.image.recipe_diff import selective_merge
from Imervue.image.recipe_store import RecipeChanges, RecipeStore

PRESETS_KEY = "develop_presets"


class DevelopPresetStore:
    """CRUD over the named-preset table stored in a settings dict.

    The dict is mutated in place (the app passes the live ``user_setting_dict``;
    tests pass a throwaway dict), so callers persist by their usual settings
    save path. A corrupt / missing table is replaced with an empty one rather
    than raising, so a hand-edited settings file can't break the dialog.
    """

    def __init__(self, settings: dict) -> None:
        self._settings = settings

    def _table(self) -> dict:
        table = self._settings.get(PRESETS_KEY)
        if not isinstance(table, dict):
            table = {}
            self._settings[PRESETS_KEY] = table
        return table

    def names(self) -> list[str]:
        """Preset names, sorted for a stable list order."""
        return sorted(self._table())

    def save(self, name: str, recipe: Recipe) -> bool:
        """Store *recipe* under *name* (overwriting). Empty names are rejected."""
        name = (name or "").strip()
        if not name:
            return False
        self._table()[name] = recipe.to_dict()
        return True

    def get(self, name: str) -> Recipe | None:
        """Return the preset's recipe, or None if absent / unreadable."""
        data = self._table().get(name)
        if not isinstance(data, dict):
            return None
        try:
            return Recipe.from_stored_dict(data)
        except (TypeError, ValueError, KeyError):
            return None

    def delete(self, name: str) -> bool:
        """Remove *name*; returns True if it existed."""
        return self._table().pop(name, None) is not None

    def rename(self, old: str, new: str) -> bool:
        """Rename *old* to *new*. Rejects empty / duplicate / missing names."""
        new = (new or "").strip()
        table = self._table()
        if not new or old == new or old not in table or new in table:
            return False
        table[new] = table.pop(old)
        return True


def write_preset(
    recipe: Recipe, paths: Iterable[str], store: Any, *, merge: bool = False,
    completed_identities: Set[str] = frozenset(),
) -> RecipeChanges:
    """Write the preset, preserving completed masters on a native store retry."""
    if type(store) is RecipeStore:
        return store.apply_preset_changes(paths, recipe, merge=merge,
                                          completed_identities=completed_identities)

    snapshot = deepcopy(recipe)
    changes = RecipeChanges.for_preset(snapshot, merge)
    for path in map(str, paths):
        updated = snapshot
        if changes.merge_fields is not None:
            current = store.get_for_path(path) or Recipe()
            updated = selective_merge(current, snapshot, changes.merge_fields)
        store.set_for_path(path, deepcopy(updated))
        changes.paths.append(path)
    return changes


def apply_recipe_to_paths(recipe: Recipe, paths: Iterable[str], store) -> int:
    """Replace each recipe independently and return the number of accepted paths."""
    return len(write_preset(recipe, paths, store).paths)


def merge_recipe_into_paths(recipe: Recipe, paths: Iterable[str], store) -> int:
    """Overlay only *recipe*'s active fields onto each path's existing recipe.

    Unlike :func:`apply_recipe_to_paths` (which replaces the whole recipe), this
    keeps each image's own settings (crop, and any field the preset leaves at
    its default) and copies over just the fields the preset sets away from
    default. Returns the count.
    """
    return len(write_preset(recipe, paths, store, merge=True).paths)
