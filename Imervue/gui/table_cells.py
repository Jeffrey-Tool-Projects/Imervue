"""Room for the widgets a table shows in its cells."""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize
from PySide6.QtWidgets import QHeaderView, QStyleOptionViewItem, QTableWidget

_GRID = 1
_PROBE = 1000


def _cell_margin(table: QTableWidget, row: int, column: int) -> QSize:
    """What the table's delegate keeps free around a widget in a cell."""
    widget = table.cellWidget(row, column)
    option = QStyleOptionViewItem()
    table.initViewItemOption(option)
    option.rect = QRect(0, 0, _PROBE, _PROBE)
    before = widget.geometry()
    table.itemDelegate().updateEditorGeometry(widget, option, table.model().index(row, column))
    margin = QSize(_PROBE, _PROBE) - widget.size()
    widget.setGeometry(before)
    return margin


def fit_cell_widgets(table: QTableWidget, column: int) -> None:
    """Make every row, and *column*, large enough for the widgets in the cells.

    Qt leaves the item margin out of its own column hint and never grows a row
    with the font, so buttons lost the ends of their text and, at a larger
    interface scale, fields the top and bottom of theirs.
    """
    table.ensurePolished()          # the item padding comes from the stylesheet
    width = height = 0
    for row in range(table.rowCount()):
        for col in range(table.columnCount()):
            widget = table.cellWidget(row, col)
            if widget is None:
                continue
            widget.ensurePolished()
            room = widget.sizeHint().expandedTo(widget.minimumSizeHint())
            room += _cell_margin(table, row, col)
            height = max(height, room.height() + _GRID)
            if col == column:
                width = max(width, room.width() + _GRID)
    rows = table.verticalHeader()
    rows.setDefaultSectionSize(max(rows.defaultSectionSize(), height))
    table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
    table.setColumnWidth(column, width)
