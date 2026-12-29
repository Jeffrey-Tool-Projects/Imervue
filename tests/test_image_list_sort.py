"""Ordering by file metadata before the table has requested any thumbnails."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Event, Thread, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QItemSelectionModel, QPersistentModelIndex, Qt, QThreadPool, QTimer
from PySide6.QtGui import QImage
from shiboken6 import isValid

from Imervue.gui import image_list_sort_worker
from Imervue.gui.image_list_view import ImageListModel, ImageListView
from Imervue.image.browser_state_index import ImageMetadataIndex

_ASC = Qt.SortOrder.AscendingOrder
_DESC = Qt.SortOrder.DescendingOrder
_RES = ImageListModel.COL_RES
_SIZE = ImageListModel.COL_SIZE
_MTIME = ImageListModel.COL_MTIME


@pytest.fixture
def photos(tmp_path):
    paths = []
    for name, width, height, size, age in [
        ("a", 8, 4, 600, 1),
        ("b", 5, 2, 800, 3),
        ("c", 7, 8, 400, 2),
    ]:
        path = tmp_path / f"{name}.png"
        Image.new("RGB", (width, height)).save(path)
        with path.open("ab") as output:
            output.truncate(size)
        timestamp = 1_700_000_000 - age * 3600
        os.utime(path, (timestamp, timestamp))
        paths.append(str(path))
    return paths


@pytest.fixture
def gallery(qapp):
    table = ImageListView(None)
    jobs = []
    table.model()._pool = SimpleNamespace(start=jobs.append)
    try:
        yield table, jobs
    finally:
        table.deleteLater()


def _order(model):
    return "".join(Path(model.path_at(i)).stem for i in range(model.rowCount()))


def _header(model, column):
    return model.headerData(column, Qt.Orientation.Horizontal)


@pytest.mark.parametrize(("column", "ascending"), [(_SIZE, "cab"), (_MTIME, "bca"), (_RES, "bac")])
@pytest.mark.parametrize("order", [_ASC, _DESC])
@pytest.mark.parametrize("cached", [0, 1, 3])
def test_one_header_sort_orders_every_row_and_keeps_the_selection(
        gallery, photos, column, ascending, order, cached):
    table, jobs = gallery
    index = ImageMetadataIndex()
    for path in photos[:cached]:
        index.get(path)
    table.set_paths(photos, index)
    model = table.model()
    current = model.index(0, model.COL_NAME)
    cursor = QPersistentModelIndex(current)
    flags = QItemSelectionModel.SelectionFlag
    table.selectionModel().setCurrentIndex(current, flags.ClearAndSelect | flags.Rows)
    assert not jobs

    table.sortByColumn(column, order)
    for job in jobs:
        job.run()

    assert _order(model) == (ascending if order == _ASC else ascending[::-1])
    assert cursor == table.currentIndex() and table.selected_paths() == photos[:1]
    assert len(jobs) == (0 if cached == len(photos) else 1)
    assert not any(row.fetched for row in model._rows)
    assert all(index.peek(path) is None for path in photos[cached:])


def test_long_scan_keeps_gui_responsive_and_reuses_header_reads(
        qapp, photos, monkeypatch, pump_until):
    index = ImageMetadataIndex()
    index.get(photos[0])
    model = ImageListModel([*photos, photos[1]], index)
    pool = model._pool = QThreadPool()
    entered, release, tick = Event(), Event(), Event()
    gui = get_ident()
    probe = image_list_sort_worker.image_dimensions
    reads, changes, headers = [], [], []

    def delayed_probe(path):
        reads.append((path, get_ident()))
        entered.set()
        if get_ident() != gui:
            release.wait(5)
        return probe(path)

    monkeypatch.setattr(image_list_sort_worker, "image_dimensions", delayed_probe)
    model.layoutChanged.connect(lambda: changes.append((_order(model), get_ident())))
    model.headerDataChanged.connect(lambda _, a, b: headers.append((a, b, _header(model, a))))
    label = _header(model, _RES)
    try:
        model.sort(_RES, _ASC)
        assert pump_until(entered.is_set)
        QTimer.singleShot(0, tick.set)
        assert pump_until(tick.is_set)
        assert _header(model, _RES) == label + "…"
        assert _order(model) == "abcb" and not changes
        model.sort(_RES, _DESC)
        release.set()
        assert pump_until(lambda: _header(model, _RES) == label)
        assert changes == [("cabb", gui)]
        assert [path for path, _ in reads] == photos[1:]
        assert all(thread != gui for _, thread in reads)
        assert headers == [(_RES, _RES, label + "…"), (_RES, _RES, label)]
    finally:
        release.set()
        pool.waitForDone()
        model.deleteLater()


def test_queued_sort_switches_only_scan_the_last_column(gallery, photos, monkeypatch):
    table, jobs = gallery
    model = table.model()
    table.set_paths(photos)
    opened = Mock(wraps=Image.open)
    monkeypatch.setattr(Image, "open", opened)
    for column in (_RES, _SIZE, _RES, _MTIME):
        table.sortByColumn(column, _ASC)
    assert len(jobs) == 1
    assert _header(model, _MTIME).endswith("…")
    assert not _header(model, _RES).endswith("…")
    assert not _header(model, _SIZE).endswith("…")
    jobs.pop().run()
    assert len(jobs) == 1 and _order(model) == "abc"
    jobs.pop().run()
    assert _order(model) == "bca"
    assert not _header(model, _MTIME).endswith("…")
    table.sortByColumn(_SIZE, _ASC)
    assert _order(model) == "cab" and not jobs
    opened.assert_not_called()


@pytest.mark.parametrize("primed", [False, True])
def test_zero_byte_and_damaged_images_keep_stat_keys_and_missing_sorts_last(
        gallery, photos, tmp_path, primed):
    table, jobs = gallery
    broken, empty, missing = [tmp_path / f"{stem}.png" for stem in "xzm"]
    broken.write_bytes(b"corrupt")
    empty.touch()
    os.utime(empty, (0, 0))
    paths = [str(missing), photos[0], str(broken), str(empty)]
    index = ImageMetadataIndex()
    if primed:
        index.prime(paths)
    table.set_paths(paths, index)
    model = table.model()
    model.sort(_SIZE)
    for job in jobs:
        job.run()
    assert _order(model) == "zxam"
    jobs.clear()
    for i in range(2):
        model.data(model.index(i, model.COL_THUMB), Qt.ItemDataRole.DecorationRole)
    for job in jobs:
        job.run()
    assert model.data(model.index(0, _SIZE)) == "0.0 KB"
    assert model.data(model.index(0, _MTIME))
    assert model._rows[1].size_kb == len(b"corrupt") / 1024
    assert not model.is_missing_at(1) and model.is_missing_at(3)
    jobs.clear()
    model.sort(_SIZE, _DESC)
    assert _order(model) == "axzm" and not jobs
    model.sort(_MTIME, _ASC)
    assert _order(model) == "zaxm" and not jobs


@pytest.mark.parametrize("order", [_ASC, _DESC])
def test_unreadable_resolution_is_last_and_ties_are_stable(gallery, photos, tmp_path, order):
    table, jobs = gallery
    bad, same = tmp_path / "x.png", tmp_path / "s.png"
    bad.write_bytes(b"corrupt")
    Image.new("RGB", (2, 16)).save(same)
    table.set_paths([str(bad), photos[0], str(same), photos[1], photos[0]])
    model = table.model()
    first, second = [QPersistentModelIndex(model.index(i, 0)) for i in (1, 4)]
    model.sort(_RES, order)
    jobs.pop().run()
    assert _order(model) == ("basax" if order == _ASC else "asabx")
    assert first.isValid() and second.isValid() and first.row() < second.row()


def _queue_completion(job):
    sender = Thread(target=job.run)
    sender.start()
    sender.join()


@pytest.mark.parametrize("column", [-1, ImageListModel.COL_NAME, None])
def test_a_queued_result_cannot_write_after_reset_or_sort_change(
        gallery, photos, qapp, column):
    table, jobs = gallery
    model = table.model()
    table.set_paths(photos)
    model.sort(_SIZE)
    _queue_completion(jobs.pop())
    assert _order(model) == "abc"
    if column is None:
        model.set_paths(photos)
    else:
        model.sort(column, _DESC)
    qapp.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert _order(model) == ("cba" if column == model.COL_NAME else "abc")
    assert all(row.size_kb is None for row in model._rows)
    assert not _header(model, _SIZE).endswith("…") and not jobs


def test_refetch_replaces_a_queued_result_for_the_same_path(gallery, photos, pump_until):
    table, jobs = gallery
    table.set_paths(photos)
    model = table.model()
    model.sort(_SIZE)
    _queue_completion(jobs.pop())
    Path(photos[2]).write_bytes(b"x" * 1000)
    for _ in range(4):
        table.refetch(photos[2:])
    assert not jobs
    assert pump_until(lambda: len(jobs) == 1)
    assert all(row.size_kb is None for row in model._rows)
    jobs.pop().run()
    assert _order(model) == "abc" and not jobs
    Path(photos[1]).write_bytes(b"x")
    table.refetch(photos[1:2])
    jobs.pop().run()
    assert _order(model) == "bac" and not jobs


def test_membership_changes_preserve_pending_sort_and_occurrences(gallery, photos):
    table, jobs = gallery
    table.set_paths(photos[:2])
    model = table.model()
    table.sortByColumn(_SIZE, _DESC)
    cursor = QPersistentModelIndex(model.index(0, 0))
    table.remove_paths(photos[1:2])
    updated = [photos[2], photos[0], photos[0]]
    table.set_paths(updated, incremental=True)
    table.set_paths(updated, incremental=True)
    assert len(jobs) == 1
    jobs.pop().run()
    jobs.pop().run()
    assert _order(model) == "aac" and cursor.row() == 0 and not jobs
    table.set_paths(photos, incremental=True)
    jobs.pop().run()
    assert _order(model) == "bac" and cursor.row() == 1


def test_hidden_view_drains_without_scanning_then_resumes_latest_files(gallery, photos, monkeypatch):
    table, jobs = gallery
    model = table.model()
    table.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    table.set_paths(photos)
    table.show()
    table.sortByColumn(_RES, _ASC)
    table.hide()
    probe = Mock(wraps=image_list_sort_worker.image_dimensions)
    monkeypatch.setattr(image_list_sort_worker, "image_dimensions", probe)
    jobs.pop().run()
    table.refetch(photos)
    table.set_paths(photos, incremental=True)
    probe.assert_not_called()
    assert not jobs
    table.show()
    jobs.pop().run()
    assert _order(model) == "bac"
    table.hide()
    Image.new("RGB", (2, 1)).save(photos[2])
    table.refetch(photos[2:])
    assert not jobs
    table.show()
    jobs.pop().run()
    assert _order(model) == "cba" and not jobs


@pytest.mark.parametrize("queued", [False, True])
def test_deleted_model_ignores_the_result_and_releases_its_sender(
        qapp, photos, queued, monkeypatch):
    jobs = []
    model = ImageListModel(photos)
    model._pool = SimpleNamespace(start=jobs.append)
    probe = Mock(wraps=image_list_sort_worker.image_dimensions)
    monkeypatch.setattr(image_list_sort_worker, "image_dimensions", probe)
    model.sort(_RES)
    job = jobs.pop()
    if queued:
        _queue_completion(job)
    model.deleteLater()
    qapp.sendPostedEvents(model, QEvent.Type.DeferredDelete)
    assert not isValid(model)
    if not queued:
        job.run()
        probe.assert_not_called()
    qapp.sendPostedEvents(None, QEvent.Type.MetaCall)
    qapp.sendPostedEvents(job.signals, QEvent.Type.DeferredDelete)
    assert not isValid(job.signals)
    assert _order(model) == "abc" and not jobs


def test_a_busy_pool_can_queue_then_cancel_a_job_before_it_runs(
        qapp, photos, pump_until, monkeypatch):
    pool = QThreadPool()
    pool.setMaxThreadCount(1)
    entered, release = Event(), Event()
    model = ImageListModel(photos)
    model._pool = pool
    probe = Mock(wraps=image_list_sort_worker.image_dimensions)
    monkeypatch.setattr(image_list_sort_worker, "image_dimensions", probe)

    def occupy_pool():
        entered.set()
        release.wait(5)

    try:
        pool.start(occupy_pool)
        assert pump_until(entered.is_set)
        model.sort(_RES)
        model.sort(_SIZE)
        release.set()
        assert pump_until(lambda: _order(model) == "cab")
        assert not _header(model, _SIZE).endswith("…")
        probe.assert_not_called()
    finally:
        release.set()
        pool.waitForDone()
        model.deleteLater()


def test_pool_start_failure_clears_busy_header_and_allows_retry(gallery, photos, qapp, caplog):
    table, jobs = gallery
    model = table.model()
    table.set_paths(photos)
    signals = []

    def reject(job):
        signals.append(job.signals)
        raise RuntimeError("pool is unavailable")

    model._pool.start = reject
    model.sort(_SIZE)
    assert not _header(model, _SIZE).endswith("…") and "pool is unavailable" in caplog.text
    qapp.sendPostedEvents(signals[0], QEvent.Type.DeferredDelete)
    assert not isValid(signals[0])
    model._pool.start = jobs.append
    model.sort(_SIZE)
    jobs.pop().run()
    assert _order(model) == "cab"


@pytest.mark.parametrize("error", [PermissionError, RuntimeError])
def test_one_unreadable_file_does_not_strand_the_scan(gallery, photos, monkeypatch, caplog, error):
    table, jobs = gallery
    model = table.model()
    table.set_paths(photos)

    def stat(path):
        if path == photos[0]:
            raise error("failed to read metadata")
        return os.stat(path)

    monkeypatch.setattr(image_list_sort_worker, "os", SimpleNamespace(stat=stat))
    model.sort(_SIZE)
    jobs.pop().run()
    assert _order(model) == "cba" and not _header(model, _SIZE).endswith("…")
    assert ("failed to read metadata" in caplog.text) == (error is RuntimeError)


@pytest.mark.parametrize("reaction", ["reset", "unsort", "name", "resolution", "none"])
def test_thumbnail_sort_key_change_respects_a_data_changed_observer(gallery, photos, reaction):
    table, jobs = gallery
    model = table.model()
    table.set_paths(photos)
    model.sort(_SIZE)
    jobs.pop().run()

    def observe(*_args):
        if reaction == "reset":
            model.set_paths(photos)
        elif reaction == "unsort":
            model.sort(-1)
        elif reaction == "name":
            model.sort(model.COL_NAME, _ASC)
        elif reaction == "resolution":
            model.sort(_RES, _ASC)

    model.dataChanged.connect(observe)
    model._on_fetched(photos[0], QImage(), 3, 4, 2.0, 1.0, True)
    if reaction == "resolution":
        model.dataChanged.disconnect(observe)
        assert _header(model, _RES).endswith("…")
        jobs.pop().run()
    expected = {"reset": "abc", "unsort": "cab", "name": "abc", "none": "cba", "resolution": "bac"}
    assert _order(model) == expected[reaction]
    assert not jobs


def test_disposing_an_unshown_table_stops_its_model_scan(qapp, photos, monkeypatch):
    table = ImageListView(None)
    model = table.model()
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append)
    probe = Mock(wraps=image_list_sort_worker.image_dimensions)
    monkeypatch.setattr(image_list_sort_worker, "image_dimensions", probe)
    table.set_paths(photos)
    table.sortByColumn(_RES, _ASC)
    table.deleteLater()
    qapp.sendPostedEvents(table, QEvent.Type.DeferredDelete)
    assert not isValid(table) and not isValid(model)
    jobs.pop().run()
    probe.assert_not_called()


def test_displaying_scanned_keys_does_not_request_thumbnails(gallery, photos):
    table, jobs = gallery
    table.set_paths(photos)
    model = table.model()
    model.sort(_RES)
    jobs.pop().run()
    assert [model.data(model.index(i, _RES)) for i in range(3)] == ["5×2", "8×4", "7×8"]
    assert not jobs


def test_a_new_duplicate_reuses_the_existing_rows_metadata(gallery, photos):
    table, jobs = gallery
    table.set_paths(photos)
    model = table.model()
    table.sortByColumn(_SIZE, _ASC)
    jobs.pop().run()
    table.set_paths([*photos, photos[0]], incremental=True)
    assert not jobs
    assert _order(model) == "caab"
    assert model.data(model.index(1, _SIZE)) == model.data(model.index(2, _SIZE))
    assert not jobs
