"""Only visible list columns should cause file or image reads."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image, PngImagePlugin
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView

from Imervue.gui import image_list_sort_worker, image_list_worker
from Imervue.gui.image_list_view import ImageListModel, ImageListView
from Imervue.image import dimensions
from Imervue.image.browser_state_index import ImageMetadataIndex

_RES = ImageListModel.COL_RES
_SIZE = ImageListModel.COL_SIZE
_DATE = ImageListModel.COL_MTIME
_PREVIEW = ImageListModel.COL_THUMB
_ICON = Qt.ItemDataRole.DecorationRole


@pytest.fixture
def gallery(qapp, tmp_path, monkeypatch):
    table = ImageListView(None)
    table.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    table.resize(1100, 200)
    table.show()
    model = table.model()
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append, maxThreadCount=lambda: 1)
    path = str(tmp_path / "photo.png")
    source = Image.new("RGB", (125, 40))
    source.getexif()[274] = 6
    source.save(path, exif=source.getexif())
    stat = Mock(wraps=os.stat)
    opened = Mock(wraps=Image.open)
    decoded = []
    load = PngImagePlugin.PngImageFile.load

    def pixels(image, *args, **kwargs):
        if image.tile:
            decoded.append(image.size)
        return load(image, *args, **kwargs)

    monkeypatch.setattr(image_list_worker, "os", SimpleNamespace(stat=stat))
    monkeypatch.setattr(Image, "open", opened)
    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", pixels)
    try:
        yield table, model, path, jobs, stat, opened, decoded
    finally:
        table.hide()
        table.deleteLater()


def _paint(table, pump_until):
    table.viewport().grab()
    turn = Event()
    QTimer.singleShot(0, turn.set)
    assert pump_until(turn.is_set)


def _drain(jobs):
    for _ in range(12):
        if not jobs:
            return
        jobs.pop(0).run()
    pytest.fail("list read did not settle")


def test_horizontal_scroll_reads_only_the_exposed_columns(gallery, pump_until):
    table, model, path, jobs, stat, opened, decoded = gallery
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.horizontalHeader().setStretchLastSection(False)
    table.setColumnWidth(_DATE, 180)
    table.resize(245, 160)
    table.set_paths([path])
    bar = table.horizontalScrollBar()
    bar.setValue(table.columnViewportPosition(_SIZE))
    assert table.columnAt(0) == _SIZE
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, _SIZE).data() and model.index(0, _DATE).data()
    stat.assert_called_once_with(path)
    opened.assert_not_called()
    assert not decoded and model._rows[0].icon is None

    bar.setValue(bar.value() + table.columnViewportPosition(_RES))
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, _RES).data() == "40×125"
    stat.assert_called_once_with(path)
    opened.assert_called_once_with(path)
    assert not decoded and model._rows[0].icon is None

    bar.setValue(table.columnWidth(_PREVIEW) - 1)
    assert table.columnAt(0) == _PREVIEW
    _paint(table, pump_until)
    _drain(jobs)
    assert decoded == [(125, 40)]
    assert not model.index(0, _PREVIEW).data(_ICON).isNull()
    assert not jobs and not model._reads


@pytest.mark.parametrize("preview", [True, False])
def test_moved_size_column_shares_one_read_with_later_columns(gallery, pump_until, preview):
    table, model, path, jobs, stat, opened, decoded = gallery
    table.horizontalHeader().moveSection(_SIZE, 0)
    table.setColumnHidden(_PREVIEW, not preview)
    table.set_paths([path, path])
    _paint(table, pump_until)
    _drain(jobs)
    _paint(table, pump_until)
    stat.assert_called_once_with(path)
    opened.assert_called_once_with(path)
    assert len(decoded) == int(preview)
    for i in range(2):
        assert model.index(i, _RES).data() == "40×125"
        assert model.index(i, _SIZE).data() and model.index(i, _DATE).data()
        assert (model._rows[i].icon is not None) == preview
    assert not jobs and not model._reads


def test_primed_raw_dimensions_need_no_second_stat_or_embedded_preview(
        gallery, monkeypatch, pump_until):
    table, model, path, jobs, stat, opened, _ = gallery
    raw = str(Path(path).with_suffix(".CR2"))
    Path(path).rename(raw)
    index = ImageMetadataIndex()
    index.prime([raw])
    stat.side_effect = PermissionError
    probe = Mock(return_value=(6000, 4000))
    monkeypatch.setattr(dimensions, "raw_dimensions", probe)
    table.hideColumn(_PREVIEW)
    table.set_paths([raw], index)
    cached = [model.index(0, col).data() for col in (_SIZE, _DATE)]
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, _RES).data() == "6000×4000"
    assert [model.index(0, col).data() for col in (_SIZE, _DATE)] == cached
    probe.assert_called_once_with(raw)
    stat.assert_not_called()
    opened.assert_not_called()
    assert not model._reads


@pytest.mark.parametrize("failure", ["missing", "damaged", "denied"])
def test_unavailable_details_settle_and_still_allow_an_explicit_preview(
        gallery, pump_until, failure):
    table, model, path, jobs, stat, opened, decoded = gallery
    if failure == "missing":
        Path(path).unlink()
    elif failure == "damaged":
        Path(path).write_bytes(b"broken")
    else:
        stat.side_effect = PermissionError
    table.hideColumn(_PREVIEW)
    table.set_paths([path])
    _paint(table, pump_until)
    _drain(jobs)
    _paint(table, pump_until)
    assert model.index(0, _RES).data() == ""
    assert bool(model.index(0, _SIZE).data()) == (failure == "damaged")
    assert model._rows[0].missing is {"damaged": False, "missing": True, "denied": None}[failure]
    assert not jobs and not model._reads and model._rows[0].icon is None
    stat.assert_called_once_with(path)
    assert opened.call_count == int(failure == "damaged")

    stat.side_effect = None
    Image.new("RGB", (80, 36)).save(path)
    icon = model.index(0, _PREVIEW)
    assert icon.data(_ICON) is None
    _drain(jobs)
    assert not icon.data(_ICON).isNull() and decoded == [(80, 36)]
    assert model.index(0, _RES).data() == "80×36" and not jobs


def test_stale_header_read_does_not_replace_an_old_icon_or_a_new_size(gallery, pump_until):
    table, model, path, jobs, _, _, _ = gallery
    table.set_paths([path])
    _paint(table, pump_until)
    _drain(jobs)
    old = model.index(0, _PREVIEW).data(_ICON).cacheKey()
    table.hideColumn(_PREVIEW)
    table.refetch([path])
    _paint(table, pump_until)
    sender = Thread(target=jobs.pop().run)
    sender.start()
    sender.join()
    Image.new("RGB", (15, 24)).save(path)
    table.refetch([path])
    table.refetch([path])
    assert not jobs
    assert pump_until(lambda: len(jobs) == 1)
    _drain(jobs)
    assert model.index(0, _RES).data() == "15×24"
    assert model._rows[0].icon.cacheKey() == old and not model._reads
    table.showColumn(_PREVIEW)
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, _PREVIEW).data(_ICON).cacheKey() != old


@pytest.mark.parametrize("column", [_SIZE, _DATE, _RES])
def test_active_sort_provides_its_own_details(gallery, pump_until, column):
    table, model, path, jobs, stat, opened, decoded = gallery
    table.hideColumn(_PREVIEW)
    table.set_paths([path])
    model.sort(column)
    scan = jobs.pop()
    _paint(table, pump_until)
    _drain(jobs)
    scan.run()
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, _RES).data() == "40×125"
    assert model.index(0, _SIZE).data() and model.index(0, _DATE).data()
    assert stat.call_count == int(column == _RES)
    opened.assert_called_once_with(path)
    assert not decoded and not model._reads


@pytest.mark.parametrize("column", [_SIZE, _RES])
def test_failed_sort_key_is_not_requested_again_on_repaint(
        gallery, pump_until, monkeypatch, column):
    table, model, path, jobs, stat, opened, _ = gallery
    table.hideColumn(_PREVIEW)
    if column == _SIZE:
        table.hideColumn(_RES)
        stat.side_effect = PermissionError
        monkeypatch.setattr(image_list_sort_worker, "os", image_list_worker.os)
    else:
        Path(path).write_bytes(b"damaged")
    table.set_paths([path])
    model.sort(column)
    _paint(table, pump_until)
    _drain(jobs)
    _paint(table, pump_until)
    _drain(jobs)
    assert model.index(0, column).data() == ""
    stat.assert_called_once_with(path)
    assert opened.call_count == int(column == _RES)
    assert not jobs and not model._reads


@pytest.mark.parametrize("before, after", [
    (_PREVIEW, _SIZE), (_PREVIEW, _RES), (_RES, _SIZE),
    (_SIZE, _RES), (_SIZE, _PREVIEW), (_RES, _PREVIEW),
])
def test_switch_columns_while_one_file_is_blocked_and_another_waits(
        gallery, pump_until, before, after):
    table, model, path, jobs, stat, opened, decoded = gallery
    other = str(Path(path).with_name("other.png"))
    Path(other).write_bytes(Path(path).read_bytes())
    entered, release = Event(), Event()

    def blocked(file):
        result = os.stat(file)
        entered.set()
        release.wait(5)
        return result

    def show(column):
        table.setColumnHidden(_PREVIEW, column != _PREVIEW)
        table.setColumnHidden(_RES, column == _SIZE)
        _paint(table, pump_until)

    stat.side_effect = blocked
    table.set_paths([path, other, path])
    show(before)
    sender = Thread(target=jobs.pop().run)
    sender.start()
    try:
        assert pump_until(entered.is_set)
        show(after)
        assert not jobs
    finally:
        release.set()
        sender.join()
    assert pump_until(lambda: bool(jobs))
    _drain(jobs)
    _paint(table, pump_until)
    assert opened.call_count == (0 if after == _SIZE else 2)
    assert len(decoded) == (2 if after == _PREVIEW else 0)
    for i in range(3):
        assert model.index(i, _SIZE).data() and model.index(i, _DATE).data()
        if after != _SIZE:
            assert model.index(i, _RES).data() == "40×125"
        assert (model._rows[i].icon is not None) == (after == _PREVIEW)
    assert not jobs and not model._reads
