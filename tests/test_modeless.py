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
