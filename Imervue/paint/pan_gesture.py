"""Which button pans the Paint canvas, and which release ends the pan.

The canvas used to pan on middle-drag and Alt+left-drag, and to end the pan
only when the release looked like a pan button again. A Hand-tool drag, or an
Alt+drag whose Alt came up first, never matched on release: the canvas kept
following the cursor and later brush strokes panned instead of painting. Alt
also belonged to the eyedropper, Clone Stamp's source pick and the Zoom tool's
zoom-out, which never saw it.

:class:`PanGesture` keeps the button that started the pan and ends it on that
button's release. Middle-drag pans, the Hand tool pans with the left button,
and holding Space turns the left button into a temporary hand.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt

_LEFT = Qt.MouseButton.LeftButton
_MIDDLE = Qt.MouseButton.MiddleButton


@dataclass
class PanGesture:
    """Pan state of one canvas: the held Space key and the button that started a pan."""

    space_held: bool = False
    button: Qt.MouseButton | None = None

    @property
    def active(self) -> bool:
        """Whether a pan is in progress."""
        return self.button is not None

    def starts_pan(self, button: Qt.MouseButton, tool: str | None) -> bool:
        """Whether pressing *button* with *tool* active starts a pan."""
        if button == _MIDDLE:
            return True
        return button == _LEFT and (self.space_held or tool == "hand")

    def begin(self, button: Qt.MouseButton) -> None:
        self.button = button

    def ends_with(self, button: Qt.MouseButton) -> bool:
        """Whether releasing *button* ends the pan in progress (the button that started it)."""
        return self.button is not None and button == self.button

    def end(self) -> None:
        self.button = None

    def reset(self) -> None:
        """Forget the held Space and any pan, e.g. when the canvas loses focus."""
        self.space_held = False
        self.button = None
