"""Paint's Edit > Cut / Copy / Paste / Select All / Deselect, on the system clipboard.

The pixel rules live in :mod:`Imervue.paint.clipboard_ops`; this module moves
them between the workspace's document and ``QApplication.clipboard()``. A
paste becomes a new layer with its pixels selected, so Ctrl+T can place it.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint.clipboard_ops import as_rgba, copy_pixels, cut_pixels, paste_centre
from Imervue.system.qimage_convert import pil_to_qimage, qimage_to_pil

# The workspace attribute holding the last copy made in Paint (a ``Clip``).
_LAST_CLIP = "_paint_last_clip"


def _document(workspace):
    return workspace.canvas().document()


def _commit(workspace, key: str, fallback: str) -> None:
    from Imervue.paint.workspace_history import commit_document_edit
    commit_document_edit(workspace, language_wrapper.language_word_dict.get(key, fallback))


def copy_selection(workspace) -> bool:
    """Ctrl+C: the active layer's selected pixels to the clipboard."""
    layer = _document(workspace).active_layer()
    if layer is None:
        return False
    clip = copy_pixels(layer.image, _document(workspace).selection())
    if clip is None:
        return False
    setattr(workspace, _LAST_CLIP, clip)
    QApplication.clipboard().setImage(pil_to_qimage(Image.fromarray(clip.pixels, "RGBA")))
    return True


def cut_selection(workspace) -> bool:
    """Ctrl+X: copy, then clear those pixels as one undo step."""
    from Imervue.paint.pixel_target import pixels_changed
    from Imervue.paint.pixel_target_notice import layer_to_change
    document = _document(workspace)
    layer = layer_to_change(
        workspace, language_wrapper.language_word_dict.get("paint_edit_cut", "Cut"))
    if layer is None:
        return False
    clip = cut_pixels(layer.image, document.selection())
    if clip is None:
        return False
    pixels_changed(layer)
    setattr(workspace, _LAST_CLIP, clip)
    QApplication.clipboard().setImage(pil_to_qimage(Image.fromarray(clip.pixels, "RGBA")))
    _commit(workspace, "paint_edit_cut", "Cut")
    return True


def clipboard_pixels() -> np.ndarray | None:
    """The clipboard's image as HxWx4 uint8, or ``None`` when it holds none."""
    image = QApplication.clipboard().image()
    if image.isNull():
        return None
    return as_rgba(np.array(qimage_to_pil(image)))


def paste_as_layer(workspace) -> bool:
    """Ctrl+V: the clipboard image on a new layer, selected, where it was copied from."""
    from Imervue.paint.material_drop import commit_material_to_document
    pixels = clipboard_pixels()
    document = _document(workspace)
    shape = document.shape
    if pixels is None or shape is None:
        return False
    cx, cy = paste_centre(pixels.shape[:2], shape, getattr(workspace, _LAST_CLIP, None))
    name = language_wrapper.language_word_dict.get("paint_pasted_layer", "Pasted")
    layer = commit_material_to_document(document, pixels, drop_x=cx, drop_y=cy, name=name)
    if layer is None:
        return False
    pasted = layer.image[:, :, 3] > 0
    document.set_selection(pasted if pasted.any() else None)
    _commit(workspace, "paint_edit_paste", "Paste")
    return True


def select_all(workspace) -> None:
    """Ctrl+A: select the whole canvas."""
    workspace._select_all_canvas()  # noqa: SLF001


def deselect(workspace) -> None:
    """Ctrl+D: drop the selection."""
    workspace._deselect_canvas()  # noqa: SLF001
