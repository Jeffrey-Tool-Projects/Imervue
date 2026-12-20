"""Tests for the live preview of the apply-and-save effect dialogs."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QSlider, QSpinBox, QVBoxLayout

from Imervue.gui import live_preview
from Imervue.gui.live_preview import LivePreview, downscaled, to_qimage


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGB", (800, 400), (20, 40, 60)).save(path)
    return str(path)


def test_downscaled_keeps_small_images_and_shrinks_big_ones():
    small = np.zeros((10, 20, 4), dtype=np.uint8)
    assert downscaled(small) is not None and downscaled(small).shape == (10, 20, 4)
    big = np.zeros((400, 800, 4), dtype=np.uint8)
    assert downscaled(big, 200).shape == (100, 200, 4)


def test_to_qimage_takes_rgb_and_rgba():
    assert to_qimage(np.zeros((3, 4, 3), dtype=np.uint8)).size().width() == 4
    image = to_qimage(np.full((2, 2, 4), 200, dtype=np.uint8))
    assert image.format() == QImage.Format.Format_RGBA8888


def test_the_preview_shows_the_transform_of_the_photo(qapp, photo, pump_until):
    seen = []

    def transform():
        def invert(arr):
            seen.append(arr.shape)
            arr[..., :3] = 255 - arr[..., :3]
            return arr
        return invert

    preview = LivePreview(photo, transform)
    try:
        preview.render_now()
        assert pump_until(lambda: preview.pixmap() is not None and not preview.pixmap().isNull())
        assert seen and max(seen[0][:2]) <= live_preview.MAX_EDGE
        assert preview.pixmap().toImage().pixelColor(5, 5).red() == 255 - 20
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        preview.deleteLater()


def test_watch_rerenders_on_any_control_change(qapp, photo, pump_until):
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    slider, spin, combo, check = QSlider(), QSpinBox(), QComboBox(), QCheckBox()
    combo.addItems(["a", "b"])
    for widget in (slider, spin, combo, check):
        layout.addWidget(widget)
    preview = LivePreview(photo, lambda: (lambda arr: arr), dialog)
    try:
        assert preview.watch(dialog) == 4
        pump_until(lambda: preview.generation >= 1)
        before = preview.generation
        slider.setValue(5)
        assert pump_until(lambda: preview.generation > before)
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        dialog.deleteLater()


def test_a_stale_or_failed_render_is_ignored(qapp, photo):
    preview = LivePreview(photo, lambda: (lambda arr: arr))
    try:
        preview.render_now()                     # before the source loads: wait for it
        preview._on_rendered(preview.generation - 1, QImage(2, 2, QImage.Format.Format_RGBA8888))
        assert preview.pixmap() is None or preview.pixmap().isNull()
        preview._on_rendered(preview.generation, None)
        assert preview.text() == "No preview"
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        preview.deleteLater()


def test_an_unreadable_photo_shows_no_preview(qapp, tmp_path, pump_until):
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"nope")
    preview = LivePreview(str(broken), lambda: (lambda arr: arr))
    try:
        assert pump_until(lambda: preview.text() == "No preview")
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        preview.deleteLater()


def test_bad_settings_or_a_crashing_effect_do_not_raise(qapp, photo, caplog):
    def broken_settings():
        raise ValueError("bad")

    preview = LivePreview(photo, broken_settings)
    try:
        preview._source = np.zeros((4, 4, 4), dtype=np.uint8)
        with caplog.at_level("ERROR", logger="Imervue.live_preview"):
            preview.render_now()
        assert "not usable" in caplog.text
        signals = live_preview._Signals()
        got = []
        signals.rendered.connect(lambda g, img: got.append(img))
        live_preview._RenderJob(1, np.zeros((2, 2, 4), dtype=np.uint8),
                                lambda arr: 1 / 0, signals).run()
        assert got == [None]
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        preview.deleteLater()


def test_an_effect_dialog_previews_with_the_same_transform_as_apply(qapp, photo):
    from Imervue.gui.velvia_dialog import VelviaDialog
    dialog = VelviaDialog(None, photo)
    try:
        assert isinstance(dialog._live, LivePreview)
        arr = np.full((2, 2, 4), 100, dtype=np.uint8)
        expected = dialog._transform()(arr.copy())
        from Imervue.image.velvia import apply_velvia
        assert np.array_equal(expected, apply_velvia(arr.copy(), 1.0, 0.5))
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        dialog.deleteLater()
