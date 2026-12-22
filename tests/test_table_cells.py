"""The widgets in a table's cells are shown whole, at any interface scale."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QPushButton, QTableWidget

from Imervue.gui.shortcut_settings_dialog import ShortcutSettingsDialog
from Imervue.gui.table_cells import fit_cell_widgets
from Imervue.paint.shortcut_dialog import ShortcutDialog
from Imervue.paint.shortcut_registry import ShortcutRegistry
from Imervue.system.modern_theme import MODERN_LIGHT, build_stylesheet


@pytest.fixture(params=[10, 20])
def styled_app(qapp, request):
    """The app in its own style at a normal and at a doubled text size."""
    font, sheet = qapp.font(), qapp.styleSheet()
    large = qapp.font()
    large.setPointSize(request.param)
    qapp.setFont(large)
    qapp.setStyleSheet(build_stylesheet(MODERN_LIGHT))
    yield qapp
    qapp.setStyleSheet(sheet)
    qapp.setFont(font)


@pytest.mark.parametrize(("make", "button_column"), [
    (lambda: ShortcutSettingsDialog(None), 3),
    (lambda: ShortcutDialog(ShortcutRegistry()), 2),
])
def test_the_shortcut_tables_show_their_fields_and_buttons_whole(styled_app, make, button_column):
    dialog = make()
    try:
        dialog.show()
        styled_app.processEvents()
        table = dialog.findChild(QTableWidget)
        button = table.cellWidget(0, button_column)
        assert isinstance(button, QPushButton)
        assert button.width() >= button.sizeHint().width()
        for widget in (button, table.cellWidget(0, 1)):
            assert widget.height() >= widget.sizeHint().height()
    finally:
        dialog.close()
        dialog.deleteLater()


def test_a_table_without_widgets_keeps_its_row_height(qapp):
    table = QTableWidget(2, 2)
    try:
        before = table.rowHeight(0)
        fit_cell_widgets(table, 1)
        assert table.rowHeight(0) == before
    finally:
        table.deleteLater()
