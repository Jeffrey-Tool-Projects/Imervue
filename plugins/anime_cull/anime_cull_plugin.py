"""Anime Quality Cull plugin — thin ImervuePlugin shell.

Adds an entry under the shared "AI Tools" submenu and context menu that opens
:class:`anime_cull._dialog.AnimeCullDialog`.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.plugin.plugin_base import ImervuePlugin

from anime_cull._dialog import AnimeCullDialog
from anime_cull._translations import _TRANSLATIONS

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

logger = logging.getLogger("Imervue.plugin.anime_cull")


class AnimeCullPlugin(ImervuePlugin):
    """Two-stage AI anime defect, pose & person-count screening plugin."""

    plugin_name = "Anime Quality Cull"
    plugin_version = "1.0.0"
    plugin_description = (
        "Two-stage AI screening for anime illustrations: Layer-1 local body-part "
        "YOLO (person count, extra limbs, missing head) + optional Layer-2 local VL "
        "(broken poses & artifacts)."
    )
    plugin_author = "Imervue"

    def on_build_menu_bar(self, plugin_menu) -> None:
        lang = language_wrapper.language_word_dict
        title = lang.get("bg_remove_menu", "AI Tools")
        ai_menu = next(
            (m for m in plugin_menu.findChildren(
                QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly)
             if m.title().replace("&", "") == title),
            None,
        )
        if ai_menu is None:
            ai_menu = plugin_menu.addMenu(title)

        action = ai_menu.addAction(lang.get(
            "anime_cull_menu", "Anime Quality Cull (Pose & Defect Filter)"))
        action.triggered.connect(self._open_dialog)

    def on_build_context_menu(self, menu: QMenu, viewer: GPUImageView) -> None:
        if not viewer.model.images:
            return
        lang = language_wrapper.language_word_dict
        action = menu.addAction(lang.get(
            "anime_cull_menu", "Anime Quality Cull (Pose & Defect Filter)"))
        action.triggered.connect(self._open_dialog)

    def _open_dialog(self) -> None:
        initial = list(self.viewer.model.images) if self.viewer.model.images else None
        try:
            dlg = AnimeCullDialog(self.viewer, initial_paths=initial)
            dlg.exec()
        except Exception:  # noqa: BLE001 - isolate plugin UI failure from host viewer
            logger.error("Anime cull dialog failed", exc_info=True)

    def get_translations(self) -> dict[str, dict[str, str]]:
        return _TRANSLATIONS
