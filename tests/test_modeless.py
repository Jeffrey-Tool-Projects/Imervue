"""Tool panels open beside the window, one of each, and go away when closed."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QWidget

from Imervue.gui.modeless import show_modeless


def test_one_modeless_panel_per_key(qapp, pump_until):
    owner = QWidget()
    built: list = []

    def factory():
        dialog = QDialog(owner)
        built.append(dialog)
        return dialog

    try:
        first = show_modeless(owner, "tags", factory)
        assert not first.isModal() and first.isVisible()
        assert show_modeless(owner, "tags", factory) is first        # brought forward, not rebuilt
        other = show_modeless(owner, "tray", factory)
        assert other is not first and len(built) == 2
        first.close()                                                 # deleted on close
        assert pump_until(lambda: "tags" not in owner._modeless_panels)
        again = show_modeless(owner, "tags", factory)
        assert again is not first and len(built) == 3
    finally:
        owner.deleteLater()


def test_tool_dialogs_open_modeless_one_per_tool_and_photo(qapp):
    from Imervue.gui.modeless import show_tool_dialog

    class _Tool(QDialog):
        def __init__(self, viewer, path):
            super().__init__(viewer)
            self.path = path

    viewer = QWidget()
    try:
        first = show_tool_dialog(viewer, "a.png", _Tool)
        assert not first.isModal() and first.isVisible() and first.path == "a.png"
        assert show_tool_dialog(viewer, "a.png", _Tool) is first
        other = show_tool_dialog(viewer, "b.png", _Tool)
        assert other is not first and other.path == "b.png"
        first.close()
        other.close()
    finally:
        viewer.deleteLater()


def test_a_tool_opener_no_longer_blocks(qapp, monkeypatch):
    from Imervue.gui import clahe_dialog
    seen = []
    monkeypatch.setattr(clahe_dialog, "current_image_path", lambda viewer: "photo.png")
    monkeypatch.setattr("Imervue.gui.modeless.show_tool_dialog",
                        lambda viewer, path, cls: seen.append((path, cls.__name__)))
    clahe_dialog.open_clahe(object())
    assert seen == [("photo.png", "ClaheDialog")]
