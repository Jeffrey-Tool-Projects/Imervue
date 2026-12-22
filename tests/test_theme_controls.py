"""Theme-coloured check boxes, combo boxes, spin boxes and close buttons."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtGui import QIcon

from Imervue.system import theme_controls as mod
from Imervue.system.modern_theme import MODERN_DARK, MODERN_LIGHT
from Imervue.system.theme_controls import (
    control_stylesheet,
    themed_controls,
    write_control_icons,
)

_real_icon_folder = mod.icon_folder       # the conftest points the module at a test folder


def test_every_icon_is_written_and_drawable(qapp, tmp_path):
    icons = write_control_icons(MODERN_DARK, tmp_path / "theme")
    assert set(icons) == set(mod._GLYPHS)  # noqa: SLF001
    for name, path in icons.items():
        image = QIcon(path).pixmap(32, 32).toImage()
        assert not image.isNull(), name
        assert any(image.pixelColor(x, y).alpha() for x in range(32) for y in range(32)), name


def test_icons_are_reused_and_a_new_colour_is_a_new_file(tmp_path):
    first = write_control_icons(MODERN_DARK, tmp_path)
    marker = Path(first["check"])
    marker.write_text("already here", encoding="utf-8")
    assert write_control_icons(MODERN_DARK, tmp_path) == first
    assert marker.read_text(encoding="utf-8") == "already here"
    assert write_control_icons(MODERN_LIGHT, tmp_path)["check"] != first["check"]


@pytest.mark.parametrize("colours", [MODERN_DARK, MODERN_LIGHT])
def test_the_sheet_is_complete_and_points_at_the_icons(tmp_path, colours):
    icons = write_control_icons(colours, tmp_path)
    sheet = control_stylesheet(colours, icons)
    assert not re.search(r"\{[a-z_]+\}", sheet)
    assert sheet.count("{") == sheet.count("}")
    used = set(re.findall(r'url\("([^"]+)"\)', sheet))
    assert used == set(icons.values())
    for selector in ("QCheckBox::indicator:checked", "QRadioButton::indicator:checked",
                     "QComboBox::down-arrow", "QAbstractSpinBox::up-arrow",
                     "QTabBar::close-button", "QDockWidget"):
        assert selector in sheet


def test_a_folder_that_cannot_be_written_keeps_the_plain_controls(tmp_path, monkeypatch, caplog):
    blocker = tmp_path / "file"
    blocker.write_bytes(b"")
    monkeypatch.setattr(mod, "icon_folder", lambda: blocker / "theme")
    with caplog.at_level("WARNING", logger="Imervue"):
        assert themed_controls(MODERN_DARK) == ""
    assert any(record.exc_info for record in caplog.records)


def test_icons_go_to_the_user_data_folder(monkeypatch, tmp_path):
    from Imervue.system import overwrite_journal
    monkeypatch.setattr(overwrite_journal, "user_data_dir", lambda: tmp_path)
    assert _real_icon_folder() == tmp_path / "theme"
