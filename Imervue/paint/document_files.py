"""Paint file commands: save a specified tab, save all, and open safely."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from Imervue.gui.file_filters import image_filter, translated_filter
from Imervue.image.formats import COMMON_RASTER_EXTENSIONS
from Imervue.image.read_errors import IMAGE_READ_ERRORS
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint import document_io, recent_files
from Imervue.paint.document_status import document_status, refresh_document_status
from Imervue.paint.file_menu_transfer import IMAGE_FILTERS, IMAGE_FORMATS, write_export_image

PSD_FILTER = "Photoshop (*.psd)"
SAVE_FORMATS = {document_io.FILE_EXTENSION: "imervue", ".psd": "psd", **IMAGE_FORMATS}


def native_filter() -> str:
    """Build the native document picker filter using the current UI language."""
    return translated_filter("file_filter_imervue_document", "Imervue document", ("imervue",))


def default_open_filter() -> str:
    primary = (".png", ".jpg", ".jpeg")
    others = sorted(COMMON_RASTER_EXTENSIONS.difference(primary))
    return image_filter((*primary, *others, ".psd", document_io.FILE_EXTENSION))


def native_path(path: str) -> str:
    """Append the native suffix instead of overwriting a differently typed source file."""
    if Path(path).suffix.lower() == document_io.FILE_EXTENSION:
        return path
    return path + document_io.FILE_EXTENSION


def _needs_layers(document) -> bool:
    from Imervue.paint.psd_io_write import psd_loses_edits

    if document.layer_count != 1 or document.groups() or psd_loses_edits(document):
        return True
    layer = document.layer_at(0)
    return not layer.visible or layer.opacity < 1.0 or layer.blend_mode != "normal"



def suggested_save_path(state, tab_name: str) -> str:
    """Where Save As starts: the last save, else beside the photo it came from, else the name.

    The dialog opened in whatever folder Qt last used, so a photo brought in
    from the viewer had to be walked back to its own folder. Beside the
    source the name gains ``_edit``, so accepting it never replaces the photo.
    """
    if state.saved_path:
        saved = Path(state.saved_path)
        return str(saved.with_suffix(""))
    if state.source:
        source = Path(state.source)
        if source.parent.is_dir():
            return str(source.parent / f"{source.stem}_edit")
    return Path(tab_name).stem

class DocumentFiles:
    """Reuse the file-menu bridge's notices while preserving per-tab save targets."""

    def __init__(self, bridge):
        self.bridge = bridge
        self.workspace = bridge._workspace

    def _owner(self, path: str, *, writer=None):
        tabs = getattr(self.workspace, "_tabs", None)
        if tabs is None:
            return None
        key = os.path.normcase(os.path.realpath(path))
        for index in range(tabs.count()):
            canvas = tabs.widget(index)
            if canvas is writer:
                continue
            state = document_status(canvas)
            paths = (state.saved_path, state.source) if writer is not None else (state.saved_path,)
            if any(p and os.path.normcase(os.path.realpath(p)) == key for p in paths):
                return canvas
        return None

    def can_write(self, canvas, path: str) -> bool:
        """Keep another tab's source or save destination intact."""
        if self._owner(path, writer=canvas) is None:
            return True
        self.bridge._warn("paint_file_save_document", language_wrapper.language_word_dict.get(
            "paint_document_duplicate_target", "Another open document uses this save location",
        ))
        return False

    def append_suffix(self, path: str, suffix: str) -> str:
        """Qt only confirms replacement of the exact path returned by the dialog."""
        target = native_path(path) if suffix == document_io.FILE_EXTENSION else path + suffix
        if Path(target).exists():
            lang = language_wrapper.language_word_dict
            answer = QMessageBox.question(
                self.workspace, lang.get("export_replace_title", "Replace file?"),
                lang.get("export_replace", "“{name}” already exists. Replace it?").format(
                    name=Path(target).name,
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return ""
        return target

    def _pick_target(self, canvas, save_as, native_only) -> str:
        lang = language_wrapper.language_word_dict
        title = (lang.get("paint_file_save_document_as", "Save Document As…") if save_as
                 else lang.get("paint_file_save_document", "Save Document…"))
        tabs = getattr(self.workspace, "_tabs", None)
        index = tabs.indexOf(canvas) if tabs is not None else -1
        name = tabs.tabText(index).rstrip(" *") if index >= 0 else "Untitled"
        filters = {native_filter(): document_io.FILE_EXTENSION}
        if not native_only:
            filters.update(IMAGE_FILTERS)
            filters[PSD_FILTER] = ".psd"
        suggested = suggested_save_path(document_status(canvas), name)
        path, selected = QFileDialog.getSaveFileName(
            self.workspace, f"{title} — {name}", suggested, ";;".join(filters),
        )
        if not path:
            return ""
        ext = Path(path).suffix.lower()
        if ext == document_io.FILE_EXTENSION or (not native_only and ext in SAVE_FORMATS):
            return path
        return self.append_suffix(path, filters.get(selected, document_io.FILE_EXTENSION))

    def _save_target(self, canvas, state, save_as, native_only) -> str:
        if (not save_as
                and Path(state.saved_path).suffix.lower() in SAVE_FORMATS
                and (state.saved_format not in IMAGE_FORMATS.values()
                     or not _needs_layers(state.document))):
            return state.saved_path
        return self._pick_target(canvas, save_as, native_only)

    def save(self, canvas=None, *, save_as: bool = False, native_only: bool = False) -> bool:
        """Reuse the tab's save target unless it would flatten new layers."""
        canvas = self.workspace.canvas() if canvas is None else canvas
        state = document_status(canvas)
        if state.document.shape is None:
            return False
        path = self._save_target(canvas, state, save_as, native_only)
        if not path or not self.can_write(canvas, path):
            return False
        return self._write_target(canvas, state, path)

    def _write_target(self, canvas, state, path: str) -> bool:
        fmt = SAVE_FORMATS[Path(path).suffix.lower()]
        copy_only = False
        try:
            if fmt == "imervue":
                document_io.save_document(state.document, path)
            elif fmt == "psd":
                from Imervue.paint.psd_io import save_psd
                from Imervue.paint.psd_io_write import psd_loses_edits
                copy_only = psd_loses_edits(state.document)
                if copy_only:
                    choice = self.bridge._confirm_psd_copy()
                    if choice == "native":
                        return self.save(canvas, save_as=True, native_only=True)
                    if choice != "copy":
                        return False
                save_psd(state.document, path)
            else:
                copy_only = _needs_layers(state.document)
                write_export_image(state.document.composite(), path, fmt)
        except (OSError, ValueError, MemoryError) as exc:
            self.bridge._warn("paint_file_save_document", exc)
            return False
        if copy_only:
            state.exported_path = path
            refresh_document_status(self.workspace, canvas)
            self.bridge._notify_success("paint_file_save_copy_done", "Copy saved", path)
            return True
        state.saved_path, state.saved_format = path, fmt
        self.workspace._set_tab_dirty(canvas, False)
        self.name_tab(canvas, path)
        refresh_document_status(self.workspace, canvas)
        self.bridge._notify_success("paint_file_save_document", "Saved document", path)
        return True

    def save_all(self) -> bool:
        """Save dirty tabs in tab order; stop on the first cancellation or failure."""
        tabs = self.workspace._tabs
        canvases = [tabs.widget(i) for i in range(tabs.count())]
        dirty = self.workspace._tab_dirty
        return all(self.save(canvas) for canvas in canvases if dirty.get(canvas, False))

    def focus_saved(self, path: str) -> bool:
        """Reopen a saved document by focusing its tab, preserving unsaved changes."""
        canvas = self._owner(path)
        if canvas is None:
            return False
        self.workspace._tabs.setCurrentWidget(canvas)
        return True

    def open(self, path: str = "") -> bool:
        """Decode before creating a tab, preserving every existing document on failure."""
        if not path:
            title = language_wrapper.language_word_dict.get(
                "paint_file_open_document", "Open Document…",
            )
            default = default_open_filter()
            filters = ";;".join((default, native_filter(), PSD_FILTER))
            path, _ = QFileDialog.getOpenFileName(self.workspace, title, "", filters, default)
        if not path:
            return False
        suffix = Path(path).suffix.lower()
        if suffix == ".psd":
            return self.bridge.open_psd_at(path)
        if self.focus_saved(path):
            return True
        raster = suffix in COMMON_RASTER_EXTENSIONS
        try:
            if raster:
                from Imervue.gpu_image_view.images.image_loader import decode_image_file
                from Imervue.paint.document import PaintDocument

                document = PaintDocument()
                document.load_image(decode_image_file(path))
            else:
                document = document_io.load_document(path)
        except (*IMAGE_READ_ERRORS, MemoryError) as exc:
            self.bridge._warn("paint_file_open_document", exc)
            return False
        canvas = self.workspace.new_tab(width=1, height=1)
        canvas.set_document(document)
        state = document_status(canvas)
        state.source = str(path)
        canvas.reset_view()
        if not raster:
            state.saved_path, state.saved_format = str(path), "imervue"
        self.workspace._set_tab_dirty(canvas, False)
        self.workspace._ensure_undo_stack()
        dock = getattr(self.workspace, "_layer_dock", None)
        if dock is not None:
            dock.set_document(document)
        self.name_tab(canvas, path)
        refresh_document_status(self.workspace, canvas)
        recent_files.add(str(path))
        self.bridge.refresh_recent_menu()
        return True

    def name_tab(self, canvas, path: str) -> None:
        tabs = getattr(self.workspace, "_tabs", None)
        index = tabs.indexOf(canvas) if tabs is not None else -1
        if index >= 0:
            tabs.setTabText(index, Path(path).name)
