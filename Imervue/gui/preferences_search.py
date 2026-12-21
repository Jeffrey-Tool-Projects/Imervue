"""Find a setting in Preferences by typing part of its name.

The dialog grew into a column of unrelated forms with nothing to say where a
setting was. Each form is now a titled section, and the search field hides
every row whose words (label, check box, choices, hint) do not contain the
text; a section whose title matches keeps all its rows, and a section with
nothing left is hidden.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractButton, QComboBox, QFormLayout, QGroupBox, QLabel, QWidget,
)


def text_matches(query: str, texts: list[str]) -> bool:
    """Whether *query* (case- and accelerator-blind) appears in any of *texts*."""
    needle = query.strip().casefold()
    if not needle:
        return True
    return any(needle in text.replace("&", "").casefold() for text in texts)


def widget_texts(widget: QWidget | None) -> list[str]:
    """The words a row shows: a label, a button or check box, or a combo box's choices."""
    if widget is None:
        return []
    if isinstance(widget, QLabel):
        return [widget.text()]
    if isinstance(widget, QAbstractButton):
        return [widget.text(), widget.toolTip()]
    if isinstance(widget, QComboBox):
        return [widget.itemText(i) for i in range(widget.count())]
    return [widget.toolTip()]


def _row_texts(form: QFormLayout, row: int) -> list[str]:
    texts: list[str] = []
    for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.FieldRole,
                 QFormLayout.ItemRole.SpanningRole):
        item = form.itemAt(row, role)
        if item is not None:
            texts += widget_texts(item.widget())
    return texts


def filter_section(box: QGroupBox, form: QFormLayout, query: str) -> bool:
    """Show *box*'s matching rows (all when its title matches); return whether any show."""
    title_hit = bool(query.strip()) and text_matches(query, [box.title()])
    shown = False
    for row in range(form.rowCount()):
        visible = title_hit or text_matches(query, _row_texts(form, row))
        form.setRowVisible(row, visible)
        shown = shown or visible
    box.setVisible(shown)
    return shown
