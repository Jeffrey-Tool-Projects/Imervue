"""Exercise the list's read backlog without timing disk operations."""
from __future__ import annotations

from collections import Counter
from threading import Event, get_ident
from types import SimpleNamespace

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, Qt, QThreadPool, QTimer
from PySide6.QtWidgets import QAbstractItemView
from shiboken6 import isValid

from Imervue.gpu_image_view.worker_pools import MAX_THUMBNAIL_WORKERS
from Imervue.gui import image_list_sort_worker, image_list_worker
from Imervue.gui.image_list_view import ImageListView


@pytest.fixture
def gallery(qapp, tmp_path, monkeypatch):
    table = ImageListView(None)
    table.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    table.resize(1100, 250)
    model = table.model()
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append, maxThreadCount=lambda: 2)
    sample = tmp_path / "photo.png"
    Image.new("RGB", (7, 5)).save(sample)
    stats, opened = [], []

    def stat(path):
        stats.append(path)
        return sample.stat()

    def read(path):
        opened.append(path)
        return Image.open(sample)

    monkeypatch.setattr(image_list_sort_worker, "os", SimpleNamespace(stat=lambda _: sample.stat()))
    monkeypatch.setattr(image_list_worker, "os", SimpleNamespace(stat=stat))
    monkeypatch.setattr(image_list_worker, "Image", SimpleNamespace(open=read, Resampling=Image.Resampling))
    try:
        yield table, model, jobs, stats, opened
    finally:
        if isValid(table):
            table.hide()
            table.deleteLater()


def _name_only(table):
    for column in range(table.model().columnCount()):
        table.setColumnHidden(column, column != table.model().COL_NAME)


def _paint(table, pump_until, position=0):
    index = table.model().index(position, table.columnAt(0))
    table.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtTop)
    table.viewport().grab()
    turn = Event()
    QTimer.singleShot(0, turn.set)
    assert pump_until(turn.is_set)
    first = table.rowAt(0)
    last = table.rowAt(table.viewport().height() - 1)
    assert 0 <= first < last
    return [table.model().path_at(i) for i in range(first, last + 1) if not table.isRowHidden(i)]


def _drain(jobs):
    peak = len(jobs)
    while jobs:
        jobs.pop(0).run()  # A recording pool holds the jobs for controlled delivery.
        peak = max(peak, len(jobs))
    return peak


@pytest.mark.parametrize("presence_only", [False, True])
@pytest.mark.parametrize("action", ["scroll", "reset", "hide", "destroy"])
def test_occupied_pool_never_reads_abandoned_pages(
        gallery, qapp, pump_until, presence_only, action):
    table, model, jobs, stats, opened = gallery
    if presence_only:
        _name_only(table)
    table.set_paths([f"{i}.png" for i in range(300)])
    table.show()
    for position in range(0, 241, 20):
        expected = _paint(table, pump_until, position)
    pending, visible = len(model._reads), len(expected)
    if action == "reset":
        table.set_paths([f"new{i}.png" for i in range(50)])
        expected = _paint(table, pump_until)
    elif action == "hide":
        table.hide()
        expected = []
    elif action == "destroy":
        table.deleteLater()
        qapp.sendPostedEvents(table, QEvent.Type.DeferredDelete)
        expected = []
    peak = _drain(jobs)
    assert Counter(stats) == Counter(expected)
    assert Counter(opened) == Counter([] if presence_only else expected)
    assert peak == 2 and pending <= 2 + visible
    assert not model._reads and not model._in_flight
    if action == "hide":
        table.show()
        expected = _paint(table, pump_until, 240)
        assert _drain(jobs) == 2
        assert Counter(stats) == Counter(expected)
        assert Counter(opened) == Counter([] if presence_only else expected)


@pytest.mark.parametrize("blocked", ["other", "stat", "open"])
def test_real_pool_drains_to_the_current_page(gallery, pump_until, monkeypatch, blocked):
    table, model, _, stats, opened = gallery
    pool = model._pool = QThreadPool()
    pool.setMaxThreadCount(1)
    gui = get_ident()
    entered, release = Event(), Event()
    threads = []

    def block():
        entered.set()
        release.wait(5)

    def gated(stage, function):
        def read(path):
            threads.append(get_ident())
            if blocked == stage:
                block()
            return function(path)
        return read

    monkeypatch.setattr(image_list_worker.os, "stat", gated("stat", image_list_worker.os.stat))
    monkeypatch.setattr(image_list_worker.Image, "open", gated("open", image_list_worker.Image.open))
    try:
        if blocked == "other":
            pool.start(block)
        table.set_paths([f"{i}.png" for i in range(100)])
        table.show()
        _paint(table, pump_until)
        assert pump_until(entered.is_set)
        # Once inside Image.open, the old read is allowed to finish.
        running = stats.copy()
        expected = _paint(table, pump_until, 50)
        release.set()
        assert pump_until(lambda: not model._reads)
        assert Counter(opened) == Counter(running + expected)
        assert all(thread != gui for thread in threads)
        assert all(row.fetched for row in model._rows if row.path in expected)
    finally:
        release.set()
        pool.waitForDone()


def test_hiding_preview_downgrades_waiting_reads_to_stats(gallery, pump_until):
    table, model, jobs, stats, opened = gallery
    table.set_paths([f"{i}.png" for i in range(30)])
    table.show()
    _paint(table, pump_until)
    _name_only(table)
    visible = _paint(table, pump_until)
    assert _drain(jobs) == 2
    assert Counter(stats) == Counter(visible)
    assert not opened and not model._reads
    table.showColumn(model.COL_THUMB)
    _paint(table, pump_until)
    assert _drain(jobs) == 2
    assert Counter(opened) == Counter(visible)


def test_waiting_stats_reuse_a_completed_size_sort(gallery, pump_until):
    table, model, jobs, stats, _ = gallery
    _name_only(table)
    table.set_paths([f"{i}.png" for i in range(30)])
    table.show()
    visible = _paint(table, pump_until)
    model.sort(model.COL_SIZE)
    scan = jobs.pop()
    scan.run()
    _drain(jobs)
    assert len(stats) <= 2 < len(visible)
    assert not model._reads


@pytest.mark.parametrize("mode", [
    QAbstractItemView.ScrollMode.ScrollPerItem, QAbstractItemView.ScrollMode.ScrollPerPixel,
])
def test_a_path_still_visible_at_another_occurrence_keeps_its_read(gallery, pump_until, mode):
    table, model, jobs, stats, opened = gallery
    table.setVerticalScrollMode(mode)
    paths = [f"{i}.png" for i in range(100)]
    paths[50] = paths[0]
    table.set_paths(paths)
    table.show()
    _paint(table, pump_until)
    first = jobs.pop(0)
    visible = _paint(table, pump_until, 50)
    assert table.rowAt(0) == 50
    first.run()
    assert model._rows[50].fetched and not model._rows[0].fetched
    _drain(jobs)
    assert Counter(opened) == Counter(stats) == Counter(visible)


def test_row_hidden_or_removed_while_queued_is_not_read(gallery, pump_until):
    table, model, jobs, stats, _ = gallery
    paths = [f"{i}.png" for i in range(40)]
    table.set_paths(paths)
    table.show()
    _paint(table, pump_until)
    table.setRowHidden(4, True)
    table.remove_paths([paths[3], paths[0]])
    visible = _paint(table, pump_until)
    _drain(jobs)
    assert Counter(stats) == Counter(visible)
    assert not model._reads


def test_unshown_table_destroyed_with_explicit_reads(gallery, qapp):
    table, model, jobs, stats, _ = gallery
    table.set_paths([f"{i}.png" for i in range(40)])
    for i in range(10):
        model.index(i, model.COL_THUMB).data(Qt.ItemDataRole.DecorationRole)
    assert len(jobs) == 2
    table.deleteLater()
    qapp.sendPostedEvents(table, QEvent.Type.DeferredDelete)
    _drain(jobs)
    assert not stats and not model._reads and not model._in_flight


@pytest.mark.parametrize("capacity", [0, 1, MAX_THUMBNAIL_WORKERS - 1,
                                      MAX_THUMBNAIL_WORKERS, MAX_THUMBNAIL_WORKERS + 1])
def test_admission_respects_both_limits_and_refetches_only_once(gallery, capacity):
    table, model, jobs, stats, opened = gallery
    model._pool.maxThreadCount = lambda: capacity
    paths = [f"{i}.png" for i in range(2 * MAX_THUMBNAIL_WORKERS)]
    table.set_paths(paths)
    for i in range(len(paths)):
        model.index(i, model.COL_RES).data()
        model.index(i, model.COL_THUMB).data(Qt.ItemDataRole.DecorationRole)
    table.refetch([paths[0], paths[-1]])
    table.refetch([paths[0], paths[-1]])
    assert _drain(jobs) == max(1, min(MAX_THUMBNAIL_WORKERS, capacity))
    assert Counter(opened) == Counter(stats) == Counter(paths)
    assert not model._reads and not model._retry and not model._stale
    assert all(row.fetched for row in model._rows)


def test_one_rejected_submission_does_not_block_the_next(gallery, qapp, caplog):
    table, model, jobs, _, opened = gallery
    paths = ["first.png", "reject.png", "last.png"]
    table.set_paths(paths)
    model._pool.maxThreadCount = lambda: 1
    rejected = []

    def start(job):
        if job.path == paths[1] and not rejected:
            rejected.append(job.signals)
            raise RuntimeError("pool unavailable")
        jobs.append(job)

    model._pool.start = start
    for row in model._rows:
        model._ensure_fetched(row)
    assert _drain(jobs) == 1
    assert opened == paths[::2] and "pool unavailable" in caplog.text
    qapp.sendPostedEvents(rejected[0], QEvent.Type.DeferredDelete)
    assert not isValid(rejected[0])
    model._ensure_fetched(model._rows[1])
    assert _drain(jobs) == 1 and opened[-1] == paths[1]
    assert not model._in_flight and not model._reads


def test_hide_show_before_old_jobs_drain_preserves_the_cap(gallery, pump_until):
    table, model, jobs, stats, opened = gallery
    table.set_paths([f"{i}.png" for i in range(40)])
    table.show()
    visible = _paint(table, pump_until)
    for _ in range(3):
        table.hide()
        table.refetch(visible)
        model.index(0, model.COL_THUMB).data(Qt.ItemDataRole.DecorationRole)
        assert not model._reads
        table.show()
        visible = _paint(table, pump_until)
    assert _drain(jobs) == 2
    assert Counter(stats) == Counter(opened) == Counter(visible)
    assert not model._retry and not model._in_flight


def test_sort_retires_lost_rows_even_before_the_next_paint(gallery, pump_until):
    table, model, jobs, stats, _ = gallery
    table.set_paths([f"{i}.png" for i in range(80)])
    table.show()
    _paint(table, pump_until)
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.DescendingOrder)
    _drain(jobs)
    visible = _paint(table, pump_until)
    _drain(jobs)
    assert Counter(stats) == Counter(visible)


def test_hidden_previews_with_cached_metadata_need_no_pending_decodes(gallery, pump_until):
    table, model, jobs, stats, _ = gallery
    facts = SimpleNamespace(size=1024, width=16, height=8, mtime_ns=1_000_000_000)
    table.set_paths([f"{i}.png" for i in range(40)], SimpleNamespace(peek=lambda _: facts))
    table.show()
    _paint(table, pump_until)
    assert jobs
    table.hideColumn(model.COL_THUMB)
    _paint(table, pump_until)
    _drain(jobs)
    assert not stats and not model._reads
