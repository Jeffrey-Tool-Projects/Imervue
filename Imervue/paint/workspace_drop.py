"""Drag-and-drop file open for the Paint workspace.

Split out of :mod:`paint_workspace` to keep the coordinator small.
:class:`FileDropMixin` is composed into
:class:`Imervue.paint.paint_workspace.PaintWorkspace` ahead of
``QMainWindow`` so its Qt drag / drop overrides are the ones Qt dispatches.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from Imervue.image.formats import COMMON_RASTER_EXTENSIONS
from Imervue.image.read_errors import IMAGE_READ_ERRORS
from Imervue.multi_language.language_wrapper import language_wrapper

logger = logging.getLogger("Imervue.paint.workspace")


def _highlight(workspace, active: bool) -> None:
    canvas = getattr(workspace, "_canvas", None)
    if hasattr(canvas, "set_drag_overlay_active"):
        canvas.set_drag_overlay_active(active)


def _can_copy(event) -> bool:
    return not hasattr(event, "possibleActions") or bool(
        event.possibleActions() & Qt.DropAction.CopyAction)


def _accept_file(event) -> None:
    if hasattr(event, "possibleActions"):
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
    else:
        event.acceptProposedAction()


def _choose_target(workspace, count: int) -> Literal["tabs", "layers", "cancel"]:
    canvas = getattr(workspace, "_canvas", None)
    if not hasattr(canvas, "document") or canvas.document().shape is None:
        return "tabs"
    lang = language_wrapper.language_word_dict
    box = QMessageBox(workspace)
    box.setWindowTitle(lang.get("paint_file_open_document", "Open Document…"))
    box.setText(lang.get("paint_drop_target", "How should these files open? ({n})").format(n=count))
    box.setInformativeText(lang.get(
        "paint_drop_layers_hint",
        "Each file becomes one centered layer. Large images shrink to fit the canvas.",
    ))
    tabs = box.addButton(lang.get("paint_drop_tabs", "Open in new tabs"),
                         QMessageBox.ButtonRole.AcceptRole)
    layers = box.addButton(lang.get("paint_drop_layers", "Add as layers"),
                           QMessageBox.ButtonRole.ActionRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(tabs)
    box.exec()
    if box.clickedButton() is layers:
        return "layers"
    return "tabs" if box.clickedButton() is tabs else "cancel"


def _layer_pixels(path: str, width: int, height: int):
    import numpy as np
    from PIL import Image
    from Imervue.paint import document_io

    suffix = Path(path).suffix.lower()
    if suffix == document_io.FILE_EXTENSION:
        pixels = document_io.load_document(path).composite()
    elif suffix == ".psd":
        from Imervue.paint.psd_io import load_psd
        pixels = load_psd(path).composite()
    else:
        from Imervue.gpu_image_view.images.image_loader import decode_image_file
        pixels = decode_image_file(path)
    if pixels is None:
        raise ValueError(path)
    if pixels.shape[0] > height or pixels.shape[1] > width:
        image = Image.fromarray(pixels)
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        pixels = np.asarray(image)
    return pixels


class FileDropMixin:
    """Accept file-URL drops and open each supported file.

    Expects the host to provide ``_canvas``, ``_tab_dirty``, ``new_tab``,
    ``load_image`` and (optionally) ``_file_menu_bridge``.
    """

    SUPPORTED_DROP_EXTS = tuple(sorted(
        {".imervue", ".psd"} | COMMON_RASTER_EXTENSIONS))

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt override
        """Accept file URL drops the workspace knows how to open."""
        mime = event.mimeData()
        if mime is None or not mime.hasUrls() or not _can_copy(event):
            event.ignore()
            return
        for url in mime.urls():
            if url.isLocalFile() and self._is_supported_drop(url.toLocalFile()):
                _highlight(self, True)
                _accept_file(event)
                return
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        # Mirror dragEnter — Qt requires both for a clean drop visual.
        self.dragEnterEvent(event)

    def dragLeaveEvent(self, event) -> None:  # noqa: N802 - Qt override
        _highlight(self, False)
        event.accept()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt override
        """Ask once for the whole drop, including files dropped on a canvas."""
        _highlight(self, False)
        mime = event.mimeData()
        if mime is None or not mime.hasUrls() or not _can_copy(event):
            event.ignore()
            return
        paths = [url.toLocalFile() for url in mime.urls()
                 if url.isLocalFile() and self._is_supported_drop(url.toLocalFile())]
        target = _choose_target(self, len(paths)) if paths else "cancel"
        if target == "cancel":
            event.ignore()
            return
        if target == "layers":
            if not self._add_dropped_layers(paths):
                event.ignore()
                return
        else:
            for path in paths:
                self._open_dropped_path(path)
        _accept_file(event)

    def _add_dropped_layers(self, paths: list[str]) -> bool:
        from Imervue.paint.material_drop import commit_material_to_document
        from Imervue.paint.workspace_history import commit_document_edit

        canvas = self.canvas()
        document = canvas.document()
        height, width = document.shape
        added = False
        for path in paths:
            try:
                pixels = _layer_pixels(path, width, height)
                commit_material_to_document(document, pixels, drop_x=width // 2,
                                            drop_y=height // 2, name=Path(path).name)
                added = True
            except (*IMAGE_READ_ERRORS, MemoryError) as exc:
                self._file_menu_bridge._warn("paint_file_open_document", exc)
        if added:
            commit_document_edit(self)
            canvas.document_changed.emit()
        return added

    def _is_supported_drop(self, path: str) -> bool:
        lowered = path.lower()
        return any(lowered.endswith(ext) for ext in self.SUPPORTED_DROP_EXTS)

    def _open_dropped_path(self, path: str) -> None:
        bridge = getattr(self, "_file_menu_bridge", None)
        if bridge is not None and hasattr(bridge, "open_document_at"):
            bridge.open_document_at(path)
            return
        if path.lower().endswith(".psd") and hasattr(bridge, "open_psd_at"):
            bridge.open_psd_at(path)
            return
        # Plain raster: load via Pillow, push into the active canvas.
        try:
            from Imervue.gpu_image_view.images.image_loader import decode_image_file
            rgba = decode_image_file(path)   # RAW developed, sRGB, upright, like the viewer
            # Route through the wrapper (not self._canvas.load_image) so the layer
            # dock is rebound to the new document; the bare canvas call left the
            # dock showing / mutating the replaced document.
            if self._tab_dirty.get(self._canvas, False):
                self.new_tab(width=1, height=1)
            self.load_image(rgba, source_path=path)
            from Imervue.paint import recent_files
            recent_files.add(path)
            if bridge is not None and hasattr(bridge, "refresh_recent_menu"):
                bridge.refresh_recent_menu()
        except IMAGE_READ_ERRORS as exc:
            logger.warning("dropped file %r could not be opened: %s", path, exc)
