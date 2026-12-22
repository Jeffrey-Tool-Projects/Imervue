"""Every place that shows a picture takes the theme's canvas colour."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QLabel, QWidget

from Imervue.gui.photo_canvas import PHOTO_CANVAS_PROPERTY, on_photo_canvas
from Imervue.system.modern_theme import MODERN_DARK, MODERN_LIGHT, build_stylesheet


@pytest.mark.parametrize("colours", [MODERN_DARK, MODERN_LIGHT])
def test_a_marked_widget_takes_the_canvas_colour(qapp, colours):
    host = QWidget()
    try:
        host.setStyleSheet(build_stylesheet(colours))
        marked, plain = QLabel("", host), QLabel("", host)
        on_photo_canvas(marked)
        for label in (marked, plain):
            label.resize(40, 40)
            label.ensurePolished()
        assert marked.property(PHOTO_CANVAS_PROPERTY) is True
        assert marked.grab().toImage().pixelColor(20, 20) == QColor(colours.canvas)
        assert plain.grab().toImage().pixelColor(20, 20) != QColor(colours.canvas)
    finally:
        host.deleteLater()


def test_the_views_that_show_pictures_are_marked(qapp):
    from Imervue.gpu_image_view.actions.compare_dialog_image_label import _ImageLabel
    from Imervue.gui.dual_image_view import _Panel
    from Imervue.gui.reference_panel_dialog import ReferencePanelDialog
    preview = ReferencePanelDialog._build_preview({})          # noqa: SLF001
    for widget in (_Panel(), _ImageLabel(), preview):
        assert widget.property(PHOTO_CANVAS_PROPERTY) is True
        assert "#" not in widget.styleSheet()
        widget.deleteLater()


def test_before_and_after_are_named_on_a_dark_chip(qapp, monkeypatch):
    """White on the picture itself vanished over a bright one, and was always English."""
    from Imervue.gui import before_after_dialog as mod
    lang = {"before_after_before": "原圖", "before_after_after": "結果"}
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", lang)
    white = QImage(400, 300, QImage.Format.Format_RGB32)
    white.fill(QColor("white"))
    dialog = mod.BeforeAfterDialog(white, white, "t")
    try:
        view = next(w for w in dialog.findChildren(QWidget) if hasattr(w, "_display_rect"))
        view.resize(400, 300)
        image = view.grab().toImage()
        x, y, width, _height = view._display_rect()            # noqa: SLF001
        for left in (x, x + width // 2):
            assert image.pixelColor(left + 9, y + 9).lightness() < 120
    finally:
        dialog.deleteLater()
