"""Unsaved Modify annotations survive an image switch; closing asks before dropping them.

:class:`DevelopAnnotationDraftsMixin` keeps, per image path, the annotations
drawn on the Modify canvas that were neither baked into the original nor
saved to a copy. Switching to another image used to clear them without a
word; now they come back when the user returns to that image, and the main
window's close asks before they are lost (:meth:`unsaved_annotation_paths`).
It also writes a develop edit still waiting for its debounce when the window
closes (:meth:`flush_pending_recipe`).
"""
from __future__ import annotations

import json
import logging

logger = logging.getLogger("Imervue.develop_panel")


def annotation_signature(annotations) -> str:
    """A stable text form of *annotations*, to tell whether they changed since a save."""
    return json.dumps([annotation.to_dict() for annotation in annotations],
                      sort_keys=True, default=str)


class DevelopAnnotationDraftsMixin:
    """Per-image annotation drafts of :class:`~Imervue.gui.develop_panel.DevelopPanel`."""

    def _init_annotation_drafts(self) -> None:
        self._annotation_drafts: dict[tuple[str, str], list] = {}
        self._saved_annotations: dict[tuple[str, str], str] = {}

    def _canvas_annotations(self) -> list:
        canvas = getattr(self, "_canvas", None)
        return list(canvas.get_annotations()) if canvas is not None else []

    def _current_annotations_unsaved(self) -> bool:
        path = getattr(self, "_canvas_source_path", None)
        annotations = self._canvas_annotations()
        if not path or not annotations:
            return False
        saved = self._saved_annotations.get((path, self._bound_master))
        return annotation_signature(annotations) != saved

    def _stash_annotation_draft(self) -> None:
        """Keep the canvas's unsaved annotations for its image before the canvas goes away."""
        path = getattr(self, "_canvas_source_path", None)
        if not path:
            return
        key = (path, self._bound_master)
        if self._current_annotations_unsaved():
            self._annotation_drafts[key] = self._canvas_annotations()
        else:
            self._annotation_drafts.pop(key, None)

    def _restore_annotation_draft(self, path: str) -> None:
        """Put back the annotations left unsaved on *path* when the user returns to it."""
        draft = self._annotation_drafts.pop((path, self._bound_master), None)
        if draft and self._canvas is not None:
            self._canvas.set_annotations(draft)

    def _forget_annotations(self, path: str, master: str | None = None) -> None:
        """The annotations are baked into *path* (or dropped with it): nothing is left unsaved."""
        key = (path, self._bound_master if master is None else master)
        self._annotation_drafts.pop(key, None)
        self._saved_annotations.pop(key, None)
        if self._canvas is not None and (self._canvas_source_path, self._bound_master) == key:
            self._canvas.set_annotations([])

    def _mark_annotations_saved(self, key: tuple[str, str], signature: str) -> None:
        draft = self._annotation_drafts.get(key)
        if draft and annotation_signature(draft) == signature:
            del self._annotation_drafts[key]
        self._saved_annotations[key] = signature

    def unsaved_annotation_paths(self) -> list[str]:
        """Images whose Modify annotations would be lost: the stashed drafts and the open canvas."""
        paths = list(dict.fromkeys(path for path, _master in self._annotation_drafts))
        current = getattr(self, "_canvas_source_path", None)
        if current and current not in paths and self._current_annotations_unsaved():
            paths.append(current)
        return paths

    def flush_pending_recipe(self) -> None:
        """Store a develop edit still waiting for its debounce, without reloading anything.

        The window's close stopped the debounce and dropped the last slider
        move; the edit is written straight to the store instead, since the
        viewer is about to go away.
        """
        self._debounce.stop()
        path = self._path
        if path is None or self._current == self._committed:
            return
        from Imervue.gui.develop_panel import recipe_store
        from Imervue.image.recipe import Recipe, file_identity
        from Imervue.image.recipe_store import RecipeStore
        if self._bound_master and file_identity(path) != self._bound_master:
            return
        if type(recipe_store) is RecipeStore:
            if not self._bound_master:
                return
            recipe_store.set(self._bound_master, self._current, last_path=path)
        else:
            recipe_store.set_for_path(path, self._current)
        self._committed = Recipe.from_dict(self._current.to_dict())
