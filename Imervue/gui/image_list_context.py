"""Build list context actions and relocate missing images."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPersistentModelIndex, Qt
from PySide6.QtGui import QContextMenuEvent
from shiboken6 import isValid

from Imervue.gui.file_filters import viewer_filter
from Imervue.multi_language.language_wrapper import language_wrapper


def _is_missing(path: str) -> bool:
    """Treat only a confirmed absence as a reason to move saved photo data."""
    try:
        Path(path).stat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


class ImageListContextMixin:
    """Build list context actions and relocate missing images."""

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt override
        """Open or reveal the targeted row and copy the selected rows in display order."""
        from PySide6.QtWidgets import QApplication, QMenu

        keyboard = event.reason() == QContextMenuEvent.Reason.Keyboard
        index = self.currentIndex() if keyboard else self.indexAt(event.pos())
        if not index.isValid():
            return
        selected = self.selectionModel().isRowSelected(index.row(), index.parent())
        path = index.data(Qt.ItemDataRole.UserRole)
        if not path or (keyboard and not selected):
            return
        target = QPersistentModelIndex(index)
        paths = self.selected_paths() if selected else [path]
        lang = language_wrapper.language_word_dict
        menu = QMenu(self)
        try:
            open_action = menu.addAction(lang.get("image_list_action_open", "Open"))
            relocate_action = None
            if _is_missing(path):
                relocate_action = menu.addAction(
                    lang.get("missing_relocate", "Relocate Missing File..."),
                )
            copy_action = menu.addAction(lang.get("image_list_action_copy_path", "Copy path"))
            reveal_action = menu.addAction(lang.get("image_list_action_reveal", "Reveal in folder"))
            chosen = menu.exec(event.globalPos())
        finally:
            if isValid(menu):
                menu.deleteLater()
        if chosen is None or not self._same_target(target, path):
            return
        if chosen is open_action:
            self.image_activated.emit(path)
        elif chosen is relocate_action:
            self._relocate_missing(target, path)
        elif chosen is copy_action:
            QApplication.clipboard().setText("\n".join(paths))
        elif chosen is reveal_action:
            self._reveal_path(path)

    def _same_target(self, target: QPersistentModelIndex, path: str) -> bool:
        return (isValid(self) and target.isValid() and target.model() is self.model()
                and target.data(Qt.ItemDataRole.UserRole) == path)

    def _can_relocate(self, path: str) -> bool:
        """The viewer may drop a photo a frame before the table catches up."""
        viewer = getattr(self._main_window, "viewer", None)
        images = getattr(getattr(viewer, "model", None), "images", None)
        return images is not None and path in images and _is_missing(path)

    def _relocate_missing(self, target: QPersistentModelIndex, old_path: str) -> None:
        from PySide6.QtWidgets import QFileDialog

        if not self._can_relocate(old_path):
            return
        lang = language_wrapper.language_word_dict
        new_path, _ = QFileDialog.getOpenFileName(
            self,
            lang.get("missing_relocate", "Relocate Missing File..."),
            str(Path(old_path).parent),
            viewer_filter(),
        )
        if not new_path or not self._same_target(target, old_path):
            return
        try:
            if not Path(new_path).is_file():
                return
        except OSError:
            return
        apply = getattr(self._main_window, "_apply_missing_replacements", None)
        if apply is not None and self._can_relocate(old_path):
            apply({old_path: new_path})
