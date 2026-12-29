"""Central recipe store.

On Windows, recipes live in a single JSON file under ``%LOCALAPPDATA%/Imervue/recipes/``.
The content key returned by ``file_identity`` keeps edits with a renamed photo.

Concurrency model
-----------------
Writes take an in-process lock and atomically replace the on-disk file via
``os.replace`` after writing to a ``.tmp`` sibling. Multiple Imervue instances
sharing the same store are not supported — the last writer wins. That's
acceptable for a viewer running on a single user's machine.

Disk format
-----------
The JSON object maps each content identity to its recipe, last known path
and saved variants.
"""
from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Callable, Iterable, Set
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from Imervue.image.recipe import Recipe, file_identities, file_identity
from Imervue.image.recipe_diff import changed_fields, selective_merge
from Imervue.image.recipe_file_identity import observed_file_identities
from Imervue.image.recipe_store_identity import RecipeStoreIdentityMixin, _migrate_entry
from Imervue.image.recipe_store_persistence import (
    _RECIPE_DECODE_ERRORS,
    RecipeStorePersistenceMixin,
)
from Imervue.image.recipe_store_variants import RecipeStoreVariantsMixin
from Imervue.system.unreadable_guard import UnreadableFileGuard

logger = logging.getLogger("Imervue.recipe_store")

_STORE_FILENAME = "recipes.json"


@dataclass
class RecipeChanges:
    """Accepted edits, the merge mask, and retry paths resolved by earlier edits."""

    paths: list[str] = field(default_factory=list)
    identities: set[str] = field(default_factory=set)
    merge_fields: frozenset[str] | None = None
    already_applied: set[str] = field(default_factory=set)

    @classmethod
    def for_preset(cls, recipe: Recipe, merge: bool) -> RecipeChanges:
        """Derive the field mask from the same snapshot as the saved values."""
        return cls(merge_fields=frozenset(changed_fields(Recipe(), recipe)) if merge else None)


def _default_store_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        return base / "Imervue" / "recipes" / _STORE_FILENAME
    return Path.home() / ".config" / "imervue" / "recipes" / _STORE_FILENAME


def _set_master(
    entries: dict[str, dict[str, Any]], identity: str, recipe: Recipe, last_path: str,
) -> bool:
    variants = entries.get(identity, {}).get("variants") or {}
    reset = recipe.is_identity()
    if reset and not variants:
        return entries.pop(identity, None) is not None
    entries[identity] = {
        "recipe": (Recipe() if reset else recipe.normalized()).to_dict(),
        "last_path": last_path,
        "variants": variants,
    }
    return True


class RecipeStore(
    RecipeStorePersistenceMixin,
    RecipeStoreVariantsMixin,
    RecipeStoreIdentityMixin,
):
    """In-memory recipe index backed by a single JSON file.

    The public API is path-oriented (``get_for_path``, ``set_for_path``) —
    callers never deal with file identities directly. A bounded cache reuses
    content identities for recently accessed paths when size, modification
    time and the available file ID match. Loading and saving, virtual copies and
    re-keying live in the mixins of ``recipe_store_persistence``,
    ``recipe_store_variants`` and ``recipe_store_identity``.
    """

    def __init__(self, store_path: Path | None = None):
        self._path = Path(store_path) if store_path is not None else _default_store_path()
        self._lock = threading.RLock()
        self._rekey_revision = 0
        # identity -> {"recipe": {...}, "last_path": str}
        # "last_path" is informational — helps humans poke at the file.
        self._entries: dict[str, dict[str, Any]] = {}
        # Entries this version can't decode, written back untouched: dropping
        # them on the next save lost them for good, even for a newer Imervue.
        self._undecodable: dict[str, Any] = {}
        # A store file that could not be read is copied aside before a save
        # replaces it (and every photo's edits in it) with what this session has.
        self._guard = UnreadableFileGuard(logger)
        self._loaded = False

    @property
    def path(self) -> Path:
        return self._path

    # ------------------------------------------------------------------
    # Public API — identity-based
    # ------------------------------------------------------------------

    def get(self, identity: str) -> Recipe | None:
        if not identity:
            return None
        self._ensure_loaded()
        with self._lock:
            entry = self._entries.get(identity)
            if entry is None:
                return None
            try:
                return Recipe.from_stored_dict(entry["recipe"])
            except _RECIPE_DECODE_ERRORS:
                logger.debug("Recipe store entry for %s failed to decode", identity,
                             exc_info=True)
                return None

    def get_for_preset(self, identity: str, legacy: str) -> Recipe | None:
        """Read without migrating. Only a known absence of edits gives a neutral preset."""
        if not identity:
            return None
        self._ensure_loaded()
        with self._lock:
            for key in (identity, legacy):
                if key in self._entries:
                    return self.get(key)
                if key in self._undecodable:
                    return None
            return Recipe() if self._guard.unreadable_path is None else None

    def set(self, identity: str, recipe: Recipe, last_path: str = "") -> None:
        if not identity:
            return
        self._ensure_loaded()
        with self._lock:
            if _set_master(self._entries, identity, recipe, last_path):
                self._save_locked()

    def delete(self, identity: str) -> None:
        if not identity:
            return
        self._ensure_loaded()
        with self._lock:
            if identity in self._entries:
                del self._entries[identity]
                self._save_locked()

    # ------------------------------------------------------------------
    # Public API — path-based convenience wrappers
    # ------------------------------------------------------------------

    def get_for_path(self, path: str) -> Recipe | None:
        return self.get(self.identity_for(path))

    def get_for_decode(
        self, path: str, *, on_identity: Callable[[str], None] | None = None,
    ) -> tuple[Recipe | None, os.stat_result | None]:
        """Return the recipe and the source version used to look it up."""
        identities, observed = observed_file_identities(path)
        if on_identity is not None:
            on_identity(identities[0])
        return self.get(self._migrate_identity(*identities)), observed

    def set_for_path(self, path: str, recipe: Recipe) -> None:
        self.set_for_edit(path, recipe)

    def set_for_edit(self, path: str, recipe: Recipe) -> str:
        """Write a single edit and return the exact master it modified."""
        identity = self.identity_for(path)
        if identity:
            self.set(identity, recipe, last_path=str(path))
        return identity

    def apply_preset(
        self, paths: Iterable[str | Path], recipe: Recipe, *, merge: bool = False,
    ) -> list[str]:
        """Apply a preset atomically and return the accepted paths in selection order."""
        return self.apply_preset_changes(paths, recipe, merge=merge).paths

    def apply_preset_changes(
        self, paths: Iterable[str | Path], recipe: Recipe, *, merge: bool = False,
        completed_identities: Set[str] = frozenset(),
    ) -> RecipeChanges:
        """Write each target except masters already handled by an earlier attempt."""
        try:
            snapshot = deepcopy(recipe)
            selection = list(map(str, paths))
            if not selection:
                return RecipeChanges()
            for _ in range(2):
                with self._lock:
                    revision = self._rekey_revision
                targets = []
                already_applied = set()
                for path in selection:
                    identity, legacy = file_identities(path)
                    if not identity:
                        continue
                    if identity in completed_identities:
                        already_applied.add(path)
                    else:
                        targets.append((path, identity, legacy))
                with self._lock:
                    if revision != self._rekey_revision:
                        continue
                    if not targets:
                        return RecipeChanges(already_applied=already_applied)
                    self._ensure_loaded()
                    changes = self._apply_preset_locked(targets, snapshot, merge)
                    changes.already_applied = already_applied
                    return changes
        except (TypeError, IndexError) as exc:
            raise ValueError(f"Invalid recipe data: {exc}") from exc
        raise RuntimeError("Photos changed while applying the preset. Please try again.")

    def _apply_preset_locked(
        self, targets: list[tuple[str, str, str]], recipe: Recipe, merge: bool,
    ) -> RecipeChanges:
        staged = self._entries.copy()
        changes = RecipeChanges.for_preset(recipe, merge)
        changed = False
        for path, identity, legacy in targets:
            if identity not in staged and (
                identity in self._undecodable or legacy in self._undecodable
            ):
                continue
            _migrate_entry(staged, identity, legacy)
            updated = recipe
            if changes.merge_fields is not None:
                entry = staged.get(identity)
                current = Recipe.from_dict(entry["recipe"]) if entry else Recipe()
                updated = selective_merge(current, recipe, changes.merge_fields)
            changed |= _set_master(staged, identity, updated, path)
            changes.paths.append(path)
            changes.identities.add(identity)
        if changed:
            self._write_entries_locked(staged)
            self._entries = staged
        return changes

    def delete_for_path(self, path: str) -> None:
        identity = self.identity_for(path)
        if identity:
            self.delete(identity)

    # ------------------------------------------------------------------
    # Test helpers
    # ------------------------------------------------------------------

    def _reset_for_tests(self) -> None:
        """Discard cached state so the next call re-reads from disk."""
        with self._lock:
            self._entries = {}
            self._undecodable = {}
            self._guard = UnreadableFileGuard(logger)
            self._loaded = False

    def __len__(self) -> int:
        self._ensure_loaded()
        with self._lock:
            return len(self._entries)


# Module-level singleton. Tests that need an isolated store should instantiate
# RecipeStore directly with a tmp path instead of poking at this global.
recipe_store = RecipeStore()


class _RecipeWorker(Protocol):
    path: str
    recipe_identity: str


def recipe_for_worker(
    store: RecipeStore, worker: _RecipeWorker,
) -> tuple[Recipe | None, os.stat_result | None]:
    """Publish the worker's master before reading settings a concurrent edit can change."""
    def remember(identity: str) -> None:
        worker.recipe_identity = identity

    if type(store) is RecipeStore:
        return store.get_for_decode(worker.path, on_identity=remember)
    return store.get_for_decode(worker.path)


def carry_recipe(path: str | Path, change: Callable[[], bool],
                 transform: Callable[[Recipe], Recipe | None] | None = None) -> bool:
    """Run *change*, which rewrites *path* in place, and keep *path*'s recipe with the file.

    The identity is the file's first bytes, where EXIF lives, so a metadata
    rewrite or a lossless quarter turn used to orphan the photo's Modify
    edits and virtual copies. After a *change* that returns True the recipe
    is re-keyed to the file's new identity (see :meth:`RecipeStore.rekey`).
    Returns what *change* returned; its exceptions propagate untouched.
    """
    old = recipe_store.identity_for(path)   # a pre-2 entry moves first, or it would be left behind
    done = change()
    if done and old:
        recipe_store.rekey(old, file_identity(path), transform)
    return done
