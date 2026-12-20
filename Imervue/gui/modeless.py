"""Open a tool panel beside the window instead of in front of it.

Tags & Albums, the Staging Tray and Auto-Tag opened as modal dialogs, so the
wall behind them could not be scrolled, selected or opened while they were
up: tagging a set of photos meant closing the panel to look at the next one.
They now open modeless, one of each per window: asking again brings the open
one forward, and closing one deletes it.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid

_PANELS_ATTRIBUTE = "_modeless_panels"


def show_modeless(owner: QObject, key: str, factory: Callable[[], QDialog]) -> QDialog:
    """Show *owner*'s *key* panel, building it with *factory* unless one is still open."""
    panels: dict[str, QDialog] = owner.__dict__.setdefault(_PANELS_ATTRIBUTE, {})
    panel = panels.get(key)
    if panel is not None and isValid(panel):
        panel.show()
        panel.raise_()
        panel.activateWindow()
        return panel
    panel = factory()
    panel.setModal(False)
    panel.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    panels[key] = panel
    panel.destroyed.connect(lambda *_: panels.pop(key, None))
    panel.show()
    return panel
