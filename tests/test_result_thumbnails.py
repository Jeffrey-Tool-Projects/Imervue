"""Tests for the thumbnails beside search results."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from Imervue.gui import result_thumbnails
from Imervue.gui.result_thumbnails import ResultThumbnails, row_path


def _photo(tmp_path, name="a.png", colour=(200, 10, 10)):
    path = tmp_path / name
    Image.new("RGB", (40, 20), colour).save(path)
    return str(path)


def test_row_path_prefers_the_role_then_the_text(qapp):
    item = QListWidgetItem("C:/x/shown.png")
    assert row_path(item, 256) == "C:/x/shown.png"
    item.setData(256, "C:/x/real.png")
    assert row_path(item, 256) == "C:/x/real.png"
    assert row_path(QListWidgetItem(""), 256) is None


def test_each_row_gets_its_photo_as_an_icon(qapp, tmp_path, pump_until):
    widget = QListWidget()
    try:
        thumbs = ResultThumbnails(widget)
        assert widget.iconSize().width() >= result_thumbnails.THUMB_PX
        widget.addItem(_photo(tmp_path))
        item = QListWidgetItem("labelled")
        item.setData(256, _photo(tmp_path, "b.png", (0, 0, 200)))
        widget.addItem(item)
        assert thumbs.fill() == 2
        assert pump_until(lambda: all(not widget.item(r).icon().isNull() for r in range(2)))
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        widget.deleteLater()


def test_a_refill_drops_the_previews_of_the_old_rows(qapp, tmp_path):
    widget = QListWidget()
    try:
        thumbs = ResultThumbnails(widget)
        widget.addItem(_photo(tmp_path))
        thumbs.fill()
        stale = thumbs.generation
        thumbs.fill()
        image = QImage(8, 8, QImage.Format.Format_RGBA8888)
        image.fill(0xFF0000FF)
        thumbs._on_done(stale, 0, image)            # a late preview from the first fill
        assert widget.item(0).icon().isNull()
        thumbs._on_done(thumbs.generation, 5, image)    # a row that is gone
        thumbs._on_done(thumbs.generation, 0, None)     # an unreadable photo
        assert widget.item(0).icon().isNull()
        thumbs._on_done(thumbs.generation, 0, image)
        assert not widget.item(0).icon().isNull()
    finally:
        QThreadPool.globalInstance().waitForDone(5000)
        widget.deleteLater()


def test_an_unreadable_photo_or_empty_row_gets_no_icon(qapp, tmp_path):
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not a png")
    widget = QListWidget()
    try:
        thumbs = ResultThumbnails(widget)
        widget.addItem(str(broken))
        widget.addItem("")
        assert thumbs.fill() == 1
        QThreadPool.globalInstance().waitForDone(5000)
        qapp.processEvents()
        assert widget.item(0).icon().isNull()
    finally:
        widget.deleteLater()


def test_a_crashing_decoder_is_logged_and_reported(qapp, monkeypatch, caplog):
    from Imervue.gui import hover_preview

    def boom(*_args, **_kwargs):
        raise RuntimeError("decoder crashed")

    monkeypatch.setattr(hover_preview, "load_preview_image", boom)
    signals = result_thumbnails._Signals()
    seen = []
    signals.done.connect(lambda *args: seen.append(args))
    job = result_thumbnails._ThumbJob(1, 0, "x.png", 32, signals)
    with caplog.at_level("ERROR", logger="Imervue.result_thumbnails"):
        job.run()
    assert seen == [(1, 0, None)]
    assert "Result thumbnail of x.png failed" in caplog.text
