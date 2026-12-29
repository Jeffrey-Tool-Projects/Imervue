"""Relocate missing images and retry failed deep-zoom or thumbnail loads."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMenu
from shiboken6 import isValid

from Imervue.gui.file_filters import viewer_filter
from Imervue.image.browser_state_repair import is_missing_path
from Imervue.menu.right_click_target import menu_target
from Imervue.multi_language.language_wrapper import language_wrapper

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView


def _relocate_missing_action(main_gui: GPUImageView, menu: QMenu) -> None:
    target = menu_target(main_gui, menu)
    path = target.path
    if not path or not is_missing_path(path):
        return
    lang = language_wrapper.language_word_dict
    action = menu.addAction(
        lang.get("missing_relocate", "Relocate Missing File..."),
    )
    window = getattr(main_gui, "main_window", None)

    def still_targeted() -> bool:
        return (isValid(menu) and getattr(main_gui, "main_window", None) is window
                and target.is_current(main_gui))

    action.triggered.connect(
        lambda: _relocate_missing(main_gui, path, still_targeted=still_targeted))


def _relocate_missing(main_gui: GPUImageView, old_path: str, *,
                      still_targeted: Callable[[], bool] | None = None) -> None:
    from PySide6.QtWidgets import QFileDialog

    window = getattr(main_gui, "main_window", None)
    model = getattr(main_gui, "model", None)

    def active() -> bool:
        return (isValid(main_gui) and model is not None and main_gui.model is model
                and (window is None or isValid(window))
                and (still_targeted is None or still_targeted()))

    if not active():
        return
    had_row = old_path in model.images
    lang = language_wrapper.language_word_dict
    new_path, _ = QFileDialog.getOpenFileName(
        main_gui,
        lang.get("missing_relocate", "Relocate Missing File..."),
        str(Path(old_path).parent),
        viewer_filter(),
    )
    if not new_path or not active() or getattr(main_gui, "main_window", None) is not window:
        return
    if had_row and old_path not in model.images:
        return
    if window is not None:
        if getattr(window, "viewer", None) is main_gui:
            window._apply_missing_replacements({old_path: new_path}, open_replacement_for=old_path)
        return

    # A standalone viewer can reopen a failed load with no folder row or library.
    if old_path in model.images:
        main_gui.current_index = model.images.index(old_path)
        model.images[main_gui.current_index] = new_path
    main_gui.offline_paths.discard(old_path)
    main_gui.tile_errors.pop(old_path, None)
    main_gui._deep_zoom_error = None
    main_gui.tile_grid_mode = False
    main_gui.load_deep_zoom_image(new_path)


def _retry_load_action(main_gui: GPUImageView, menu: QMenu) -> None:
    target = menu_target(main_gui, menu)
    path = target.path
    if not path:
        return
    error = getattr(main_gui, "_deep_zoom_error", None)
    zoom_error = target.source == "zoom" and error and error[0] == path
    if not zoom_error and path not in getattr(main_gui, "tile_errors", {}):
        return
    lang = language_wrapper.language_word_dict
    action = menu.addAction(lang.get("image_retry_load", "Retry Load"))
    action.triggered.connect(lambda: target.is_current(main_gui) and _retry_load(main_gui, path))


def _retry_load(main_gui: GPUImageView, path: str) -> None:
    error = getattr(main_gui, "_deep_zoom_error", None)
    if not getattr(main_gui, "tile_grid_mode", False) and error and error[0] == path:
        main_gui._deep_zoom_error = None
        main_gui.load_deep_zoom_image(path)
        return
    if path in getattr(main_gui, "tile_errors", {}):
        from Imervue.gpu_image_view.tile_loader import _retry_thumbnail

        main_gui.tile_errors.pop(path, None)
        _retry_thumbnail(main_gui, path, main_gui._load_generation)
