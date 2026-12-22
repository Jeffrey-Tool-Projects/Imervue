"""The interface typeface per language and its base size."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QFont

from Imervue.system.ui_font import (
    BASE_POINT_SIZE,
    apply_ui_font,
    set_font_families,
    ui_font_families,
)


class _App:
    def __init__(self, point_size: float):
        self._font = QFont("Arial")
        self._font.setPointSizeF(point_size)

    def font(self) -> QFont:
        return QFont(self._font)

    def setFont(self, font) -> None:  # noqa: N802 - mirrors Qt's camelCase API
        self._font = QFont(font)


@pytest.mark.parametrize(("language", "face"), [
    ("Traditional_Chinese", "Microsoft JhengHei UI"), ("Chinese", "Microsoft YaHei UI"),
    ("Japanese", "Yu Gothic UI"), ("Korean", "Malgun Gothic"),
])
def test_a_cjk_language_puts_its_own_face_before_the_others(language, face):
    families = ui_font_families(language, "win32")
    assert families[:3] == ["Segoe UI Variable Text", "Segoe UI", face]
    assert len(families) == len(set(families)) == 6


def test_other_languages_still_have_a_face_for_cjk_file_names():
    for language in ("English", "Spanish", ""):
        assert len(ui_font_families(language, "win32")) == 6


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_other_systems_keep_the_desktop_font(qapp, platform):
    app = _App(11.0)
    assert ui_font_families("Japanese", platform) == []
    assert apply_ui_font(app, "Japanese", platform=platform) is False
    assert app.font().family() == "Arial" and app.font().pointSizeF() == 11.0


@pytest.mark.parametrize(("before", "after"), [
    (9.0, BASE_POINT_SIZE), (BASE_POINT_SIZE, BASE_POINT_SIZE), (12.0, 12.0)])
def test_a_small_system_font_is_raised_and_a_larger_one_kept(qapp, before, after):
    app = _App(before)
    assert apply_ui_font(app, "English", platform="win32") is True
    assert app.font().pointSizeF() == pytest.approx(after)
    assert app.font().families()[0] == "Segoe UI Variable Text"


def test_switching_language_changes_the_face_and_not_the_size(qapp):
    app = _App(14.0)                       # already enlarged by the UI scale
    assert set_font_families(app, "Korean", platform="win32") is True
    assert app.font().families()[2] == "Malgun Gothic"
    assert app.font().pointSizeF() == 14.0
