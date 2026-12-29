"""The Modify tab's crop (into the recipe) and annotation saves, and their toasts.

:class:`DevelopCanvasSaveMixin` turns a drawn crop into the recipe's crop, and
writes the annotated full-resolution image over its source on the owning
:class:`~Imervue.gui.develop_panel.DevelopPanel` (or to a chosen copy when the
format cannot be rewritten in place), reporting the result on a toast parented
to the visible canvas.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image

from Imervue.gui.develop_annotation_drafts import annotation_signature
from Imervue.image.in_place_save import can_rewrite_in_place, save_over_source
from Imervue.image.read_errors import IMAGE_READ_ERRORS
from Imervue.image.recipe import Recipe, file_identity
from Imervue.multi_language.language_wrapper import language_wrapper

# The "Don't ask again" key of the confirmation before writing over the original.
OVERWRITE_CONFIRMATION = "modify_overwrite_original"

# Shares the panel's logger so save failures keep reporting under it.
logger = logging.getLogger("Imervue.develop_panel")


def composed_crop(current: tuple[int, int, int, int] | None,
                  rect: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """The recipe crop after cropping *rect* out of what the canvas shows.

    The canvas shows the photo after the recipe's rotation, flips and crop,
    which are applied in that order, so a rectangle drawn on it is offset by
    the crop already in the recipe.
    """
    x, y, w, h = (int(v) for v in rect)
    if current is None:
        return (x, y, w, h)
    return (int(current[0]) + x, int(current[1]) + y, w, h)


class DevelopCanvasSaveMixin:
    """Crop and annotation saves of :class:`DevelopPanel`."""

    def _confirm_overwrite(self, path: str) -> bool:
        """Ask once before writing over the original; the user may turn the question off."""
        from Imervue.gui.dialog_rows import confirm_once
        lang = language_wrapper.language_word_dict
        return confirm_once(
            self._canvas, OVERWRITE_CONFIRMATION,
            lang.get("modify_confirm_overwrite_title", "Overwrite the original?"),
            lang.get("modify_confirm_overwrite_text",
                     "{name} will be replaced by the edited image. The adjustments are "
                     "baked into its pixels and the original can't be restored.").format(
                         name=Path(path).name))

    @staticmethod
    def _write_over_source(path: str, img: Image.Image) -> bool:
        """Save edited *img* over *path*, keeping its metadata; False when the save failed."""
        try:
            save_over_source(path, img)
        except IMAGE_READ_ERRORS:
            logger.exception("Failed to save the edit over %s", path)
            return False
        return True

    def _can_edit_source(self, path: str, canvas) -> bool:
        if (self._canvas is canvas and self._path == self._canvas_source_path == path
                and self._bound_master and file_identity(path) == self._bound_master):
            return True
        self._show_save_failure(path)
        return False

    def _apply_crop(self) -> None:
        """Crop through the recipe: the photo on disk is left as it is.

        Apply Crop used to write the cropped (and developed) pixels over the
        original after a confirmation. It now becomes the recipe's crop,
        composed with any crop already there, so Ctrl+Z, Reset or a wider
        crop later brings the rest back; Save still writes the result.
        """
        if self._canvas is None or self._canvas_source_path is None:
            return
        path, canvas = self._canvas_source_path, self._canvas
        if not self._can_edit_source(path, canvas):
            return
        # The rectangle is in the canvas's pixels: they must be full size, not
        # the reduced drag preview, to map onto the photo.
        if not self._ensure_full_canvas():
            return
        crop_rect = self._canvas.get_crop_rect()
        if crop_rect is None:
            return
        if crop_rect[2] < 2 or crop_rect[3] < 2:
            return
        if not self._can_edit_source(path, canvas):
            return
        recipe = Recipe.from_dict(self._current.to_dict())
        recipe.crop = composed_crop(recipe.crop, crop_rect)
        self._canvas.clear_crop()
        # The crop moves every pixel: annotations drawn before it no longer fit.
        self._forget_annotations(path)
        self._current = recipe
        self._commit_recipe()
        self._refresh_canvas_base()
        lang = language_wrapper.language_word_dict
        self._toast(lang.get("modify_crop_in_recipe",
                             "Cropped without touching the file — Ctrl+Z or Reset brings it back"))

    def _toast(self, message: str, level: str = "info") -> None:
        """Show a status toast where the user is looking.

        The window's toast stack sits over every tab; a panel without a window
        (a test, a detached host) falls back to a toast on its own canvas.
        """
        window_toast = getattr(getattr(self._main_gui, "main_window", None), "toast", None)
        if window_toast is not None and hasattr(window_toast, "show"):
            window_toast.show(message, level)
            return
        canvas = self._canvas
        if canvas is None:
            return
        from Imervue.gui.toast import ToastWidget
        if self._canvas_toast is None:
            self._canvas_toast = ToastWidget(canvas)
        self._canvas_toast.show_message(message, level)

    def _save_annotation(self) -> None:
        """Bake annotations into the image and save back to the source file."""
        if self._canvas is None or self._canvas_source_path is None:
            return
        path, canvas = self._canvas_source_path, self._canvas
        if not self._can_edit_source(path, canvas):
            return
        if not self._ensure_full_canvas():
            return
        from Imervue.gui.annotation_models import bake

        annotations = canvas.get_annotations()
        img = bake(canvas.get_base_pil(), annotations)
        if not can_rewrite_in_place(path):
            # RAW, HEIC, animated or multi-page: a save over it would destroy
            # it, so the annotated image goes to a new file instead.
            self._save_annotation_copy(path, img)
            return
        signature = annotation_signature(annotations)
        recipe = Recipe.from_stored_dict(self._current.to_dict())
        if not self._confirm_overwrite(path):
            return
        if not self._can_edit_source(path, canvas):
            return
        if self._current != recipe or annotation_signature(self._canvas_annotations()) != signature:
            self._show_save_failure(path)
            return
        if not self._write_over_source(path, img):
            self._show_save_failure(path)
            return

        # The annotations are in the pixels now; nothing is left unsaved.
        self._forget_annotations(path)
        self._reload_after_overwrite(path, "Viewer reload after annotation save failed")
        self._show_save_result(path)

    def _save_annotation_copy(self, source_path: str, img: Image.Image) -> None:
        """Save the annotated *img* to a file the user picks, leaving the source as it is."""
        from Imervue.gui.annotation_file_actions import ask_save_as_path, write_annotated
        from Imervue.gui.develop_save_controls import is_source_destination

        key = (source_path, self._bound_master)
        signature = annotation_signature(self._canvas_annotations())
        target = ask_save_as_path(self, source_path)
        if not target:
            return
        lang = language_wrapper.language_word_dict
        try:
            if is_source_destination(target, source_path):
                self._toast(lang.get("modify_copy_same_source",
                    "Choose a different file for the copy. The original was not changed."),
                    "warning")
                return
            write_annotated(img, target, source_path)
        except IMAGE_READ_ERRORS:
            logger.exception("Failed to save the annotated copy to %s", target)
            self._show_save_failure(target)
            return
        self._mark_annotations_saved(key, signature)
        self._show_save_result(target)
