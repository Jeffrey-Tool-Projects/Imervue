"""Hint text keeps WCAG AA contrast on every theme instead of a fixed grey."""
from __future__ import annotations

import pytest

from Imervue.gui import muted_text as mt

WHITE, BLACK = (255, 255, 255), (0, 0, 0)


def test_contrast_ratio_endpoints():
    assert mt.contrast_ratio(WHITE, BLACK) == pytest.approx(21.0)
    assert mt.contrast_ratio(WHITE, WHITE) == pytest.approx(1.0)
    assert mt.contrast_ratio((0x88,) * 3, WHITE) < mt.MIN_CONTRAST   # the old grey on light


@pytest.mark.parametrize(("text", "background"), [
    (BLACK, WHITE), (WHITE, BLACK), ((30, 30, 30), (245, 245, 245)),
    ((220, 220, 220), (40, 40, 46)), ((20, 20, 60), (200, 200, 210)),
])
def test_faded_text_is_muted_but_readable(text, background):
    hint = mt.faded_text(text, background)
    assert mt.contrast_ratio(hint, background) >= mt.MIN_CONTRAST
    assert hint != text                                       # visibly secondary


def test_low_contrast_text_is_left_as_it_is():
    grey = (120, 120, 120)
    assert mt.faded_text(grey, (130, 130, 130)) == grey       # nothing to fade into


def test_hint_style_uses_the_palette(qapp):
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    before = app.palette()
    palette = QPalette(before)
    palette.setColor(QPalette.ColorRole.Window, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(0, 0, 0))
    app.setPalette(palette)
    try:
        color = mt.muted_text_color()
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        assert mt.contrast_ratio(rgb, WHITE) >= mt.MIN_CONTRAST
        assert mt.hint_style(11).startswith(f"color: {color}; font-size:")
        assert mt.hint_style() == f"color: {color};"
    finally:
        app.setPalette(before)
