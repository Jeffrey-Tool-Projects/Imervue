"""Shared helpers for the "load current image → apply → save a copy" dialogs.

Many single-image tool dialogs (clarity/dehaze, CLAHE, flatten, dither, HSL,
frame, scale bar, ID sheet …) follow the same shape: load the current image as
RGBA, run a pure transform off the UI thread, save a sibling file and toast the
result. These helpers hold that shared boilerplate in one place so each dialog
only carries its own widgets and transform call.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.retranslation import mnemonic_safe
from Imervue.system.free_names import free_names
from Imervue.system.job_state import JobState
from Imervue.plugin.status import status_registry
from Imervue.image.in_place_save import in_place_format
from Imervue.image.output_policy import OutputPolicy, write_output
from Imervue.image.save_formats import save_image

logger = logging.getLogger("Imervue.apply_save")

_LABEL_WIDTH = 40
# JPEG / WebP quality of a tool's copy: visually lossless, unlike Pillow's default 75.
_COPY_QUALITY = 95


class EffectWorker(QThread):
    """Run a pure ``RGBA -> RGBA`` transform off the UI thread and save the result.

    Each apply-and-save dialog passes a ``transform`` closure that already binds
    its slider values, so this one worker replaces the near-identical per-effect
    worker each dialog used to carry.
    """

    done = Signal(bool, str)

    def __init__(self, path: str, transform: Callable[[np.ndarray], np.ndarray], out_path: str):
        super().__init__()
        self._path = path
        self._transform = transform
        self._out = out_path
        self.job_state = JobState([path])
        self.resource_key = self.resource_name = self.resource_details = ""

    def run(self) -> None:
        try:
            self._resource_status("running")
            result = self._transform(load_rgba(self._path))
            if self.isInterruptionRequested() or self.job_state.cancelled:
                self.job_state.request_cancel()
                return
            output = write_output(
                self._path, self._out,
                lambda stage: save_rgba(result, stage, format_from=self._out,
                                        metadata_from=self._path),
                OutputPolicy("rename"),
                cancelled=lambda: self.isInterruptionRequested() or self.job_state.cancelled,
            )
            if output.status == "cancelled":
                self.job_state.request_cancel()
                return
            self._out = output.path
            self._resource_status("available")
            self.job_state.record(self._path, output=self._out)
            self.done.emit(True, self._out)
        except Exception as exc:  # a worker must always report
            # The transform can raise anything: ImportError for an optional
            # backend (opencv isn't a default dependency), cv2.error, MemoryError,
            # or PIL's DecompressionBombError. Narrowing the except let those
            # escape, so ``done`` never fired and the calling dialog hung with its
            # Apply button disabled forever. Always report the failure instead.
            self._resource_status("failed", str(exc) or type(exc).__name__)
            logger.exception("Effect failed: %s", exc)
            self.job_state.record(self._path, error=str(exc) or type(exc).__name__)
            self.done.emit(False, str(exc))
        finally:
            if self.job_state.cancelled:
                self._resource_status("cancelled")
            self.job_state.finish()

    def _resource_status(self, state: str, error: str = "") -> None:
        if self.resource_key:
            details = self.resource_details + ("; " + error if error else "")
            status_registry.publish(self.resource_key, self.resource_name, state, details)


def finalize_worker(dialog) -> None:
    """Retain a real worker until thread exit without waiting in its UI result slot.

    A custom done signal can precede actual thread/TLS cleanup. WorkerHostMixin
    keeps that worker and defers dialog completion; non-Qt adapters retain their
    existing synchronous wait contract. Cancellation hooks are not run here.
    """
    worker = getattr(dialog, "_worker", None)
    if worker is not None:
        retire = getattr(dialog, "_retire_workers", None)
        if isinstance(worker, QThread) and callable(retire):
            if not worker.wait(0):
                dialog._worker = None
                retire([worker], cancel=False)
                return
        else:
            worker.wait()
    dialog._worker = None


def make_slider(minimum: int, maximum: int, value: int) -> QSlider:
    """Return a horizontal :class:`QSlider` over ``[minimum, maximum]`` set to *value*."""
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(minimum, maximum)
    slider.setValue(value)
    return slider


def slider_row(slider: QSlider, label: QLabel) -> QWidget:
    """Pack *slider* and its live value *label* into one stretchable row widget."""
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(slider, stretch=1)
    label.setMinimumWidth(_LABEL_WIDTH)
    row.addWidget(label)
    return container


def labeled_slider(
    minimum: int, maximum: int, value: int, fmt: Callable[[int], str] = str,
) -> tuple[QSlider, QLabel, QWidget]:
    """Return a slider, a value label that tracks it via *fmt*, and their packed row."""
    slider = make_slider(minimum, maximum, value)
    label = QLabel(fmt(value))
    slider.valueChanged.connect(lambda v: label.setText(fmt(v)))
    return slider, label, slider_row(slider, label)


def output_paths(source: str, suffixes: list[str], ext: str = ".png") -> list[str]:
    """Sibling paths of *source* tagged with each of *suffixes*, none of which exists yet.

    ``photo_clahe.png``; if that is taken, ``photo_clahe_1.png`` and on — a
    second run of a tool used to save over the first one's result, and over
    any retouching done to it since. A group (frequency separation's low and
    high layers) shares one number so the pair stays recognisable. Names are
    compared the way the file system does.
    """
    path = Path(source)
    stems = [f"{path.stem}_{suffix}" for suffix in suffixes]
    return [str(name) for name in free_names(path.parent, stems, ext)]


def copy_suffix(source: str) -> str:
    """Extension for a tool's copy of *source*: its own when Pillow writes it, else ``.png``.

    A camera RAW, HEIC or SVG source used to give its copy the same extension,
    which Pillow cannot write, so the tool failed after all its work.
    """
    return Path(source).suffix.lower() if in_place_format(source) else ".png"


def save_rgba(array: np.ndarray, path: str, *, format_from: str | None = None,
              metadata_from: str | None = None) -> None:
    """Save an RGB(A) array in the format *path*'s extension names, replacing it in one step.

    JPEG and BMP cannot hold alpha, so it is dropped there; saving RGBA as JPEG
    used to raise ``cannot write mode RGBA as JPEG``. *format_from* names the
    real target when *path* is a staging file. With *metadata_from* the copy
    keeps that photo's descriptive EXIF (camera, capture date, GPS) and DPI —
    a tool's copy used to lose them, so it sorted as a photo without a date;
    the orientation tag is left off, as the pixels are already upright. An
    extension Pillow cannot write raises ``ValueError`` with a message for the user.
    """
    target = format_from or path
    pil_format = in_place_format(target)
    if pil_format is None:
        suffix = Path(target).suffix or "?"
        raise ValueError(f"Cannot save {suffix} files: choose PNG, JPEG, TIFF or WebP.")
    format_name = "WebP" if pil_format == "WEBP" else pil_format
    image = Image.fromarray(np.ascontiguousarray(array))
    if metadata_from:
        from Imervue.image.in_place_save import save_edited_copy
        save_edited_copy(metadata_from, image, path, format_from=target)
        return
    save_image(image, path, format_name, quality=_COPY_QUALITY)


def output_path(source: str, suffix: str, ext: str = ".png") -> str:
    """A free sibling path of *source* tagged with *suffix*: ``photo_emboss.png``, then ``_1``."""
    return output_paths(source, [suffix], ext)[0]


def load_rgba(path: str) -> np.ndarray:
    """Load *path* as an HxWx4 RGBA uint8 array, closing the file before returning.

    The pixels are as the viewer shows them: camera RAW developed at full size,
    converted from an embedded colour profile to sRGB and turned upright by
    the EXIF orientation. The tools save
    their result in sRGB without an orientation tag (``save_rgba``), so anything
    else would be saved wrong for good. Plugins in Imervue_Plugins import this
    (``architecture.md`` §6).
    """
    from Imervue.gpu_image_view.images.image_loader import decode_image_file
    return decode_image_file(path)   # RAW developed at full size, SVG rasterised


def current_image_path(viewer) -> str | None:
    """Return the viewer's current deep-zoom image path, or None."""
    images = list(getattr(getattr(viewer, "model", None), "images", []) or [])
    idx = getattr(viewer, "current_index", -1)
    if 0 <= idx < len(images):
        return str(images[idx])
    return None


def apply_save_buttons(reject: Callable[[], None], apply_: Callable[[], None], *,
                       remember: QWidget | None = None) -> QHBoxLayout:
    """Build the standard right-aligned Cancel / Apply & Save button row.

    With *remember* (the dialog, once its inputs exist) the dialog opens with
    the settings it was last run with, and Apply keeps the new ones
    (``gui/remembered_options``).
    """
    on_apply = apply_
    if remember is not None:
        from Imervue.gui.remembered_options import remember_options, restore_options
        key = type(remember).__name__
        restore_options(remember, key)

        def remember_and_apply() -> None:     # no parameter: clicked() would pass `checked` into it
            remember_options(remember, key)
            apply_()
        on_apply = remember_and_apply
    lang = language_wrapper.language_word_dict
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = QPushButton(lang.get("export_cancel", "Cancel"))
    cancel.clicked.connect(reject)
    apply_btn = QPushButton(mnemonic_safe(lang.get("local_contrast_apply", "Apply & Save")))
    apply_btn.clicked.connect(on_apply)
    row.addWidget(cancel)
    row.addWidget(apply_btn)
    return row


def output_row(parent: QWidget, source: str, suffix: str):
    """``Save to: [path] Browse…`` for an effect's copy, filled with the name it will get.

    The effects named their copy themselves (``photo_velvia.png``) and never
    said so before Apply; the row shows it and lets another place or name be
    picked. Returns the row and its edit.
    """
    from Imervue.gui.dialog_rows import folder_picker_row, image_save_filter, save_path_into
    lang = language_wrapper.language_word_dict
    holder: dict = {}

    def browse() -> None:  # pragma: no cover - opens a file dialog
        save_path_into(parent, holder["edit"], lang.get("output_save_as", "Save the copy as"),
                       image_save_filter())

    row, edit = folder_picker_row(lang.get("output_save_to", "Save to:"), browse)
    holder["edit"] = edit
    edit.setText(output_path(source, suffix))
    return row, edit


def chosen_output(edit, source: str, suffix: str) -> str:
    """The path in the output row, or the usual free name beside *source* when it is empty."""
    text = edit.text().strip() if edit is not None else ""
    return text or output_path(source, suffix)


def finish_save(dialog, ok: bool, message: str, failed_key: str, failed_fallback: str) -> None:
    """End a one-shot save: hide the progress bar, re-arm Run, toast the outcome, close on success.

    *dialog* carries ``_progress``, ``_run_btn`` and ``_viewer``; *message* is the
    written path on success, else the error (see :func:`notify_saved`).
    """
    dialog._progress.setVisible(False)
    dialog._run_btn.setEnabled(True)
    notify_saved(dialog._viewer, ok, message, failed_key, failed_fallback)
    if ok:
        dialog.accept()


def show_toast(viewer, text: str, *, error: bool = False, action=None) -> None:
    """Show *text* in the main window's toast (an error toast if *error*); no toast, no-op.

    *action* is an optional ``(label, callback)`` button on the toast. Plugins
    import this through ``Imervue.plugin.tool_dialog`` (plugin API 2).
    """
    toast = getattr(getattr(viewer, "main_window", None), "toast", None)
    if toast is None:
        return
    show = toast.error if error else toast.info
    if action is None:
        show(text)
    else:
        show(text, action=action)


def open_result(viewer, path: str) -> bool:
    """Show a tool's saved copy in the viewer (the "Open" button of its toast)."""
    window = getattr(viewer, "main_window", None)
    navigate = getattr(window, "navigate_to_path", None)
    if not callable(navigate) or not Path(path).is_file():
        return False
    navigate(str(path))
    return True


def notify_saved(
    viewer, ok: bool, message: str, failed_key: str, failed_fallback: str, *,
    done_key: str = "local_contrast_done", done_fallback: str = "Saved {path}",
) -> None:
    """Toast the outcome of a save: the saved filename, or a failure reason.

    *done_key* / *done_fallback* give the success text, which takes ``{path}``.
    """
    lang = language_wrapper.language_word_dict
    if ok:
        # The copy lands beside the original; the button shows it, so the user
        # does not have to go and find it in the folder.
        show_toast(viewer, lang.get(done_key, done_fallback).format(path=Path(message).name),
                   action=(lang.get("tool_open_result", "Open"),
                           lambda: open_result(viewer, message)))
    else:
        show_toast(viewer, f"{lang.get(failed_key, failed_fallback)}: {message}", error=True)
