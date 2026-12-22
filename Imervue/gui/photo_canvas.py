"""One background for every place that shows a picture.

Compare views, previews and reference panels each painted a dark grey of their
own, which stayed dark in the light themes. A widget marked here takes the
theme's ``canvas`` colour, the one behind the thumbnail wall and Deep Zoom,
from the application style sheet, so a theme switch reaches it at once.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget

# Matched by ``QWidget[photoCanvas="true"]`` in ``Imervue.system.modern_theme``.
PHOTO_CANVAS_PROPERTY = "photoCanvas"


def on_photo_canvas(widget: QWidget) -> None:
    """Give *widget* the theme's colour for the space around a picture."""
    widget.setProperty(PHOTO_CANVAS_PROPERTY, True)
