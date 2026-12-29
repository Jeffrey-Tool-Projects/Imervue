"""Retain recently displayed previews without losing the list's file facts."""
from __future__ import annotations

from types import SimpleNamespace
from weakref import ref

import pytest
from PySide6.QtCore import QEvent, QPersistentModelIndex, Qt
from PySide6.QtGui import QImage
from shiboken6 import isValid

from Imervue.gui import image_list_rows
from Imervue.gui.image_list_view import ImageListModel, ImageListView, _MAX_THUMB_RETRIES

_CAPACITY = 512
_DESC = Qt.SortOrder.DescendingOrder


@pytest.fixture
def gallery(qapp):
    model = ImageListModel()
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append)
    try:
        yield model, jobs
    finally:
        if isValid(model):
            model.deleteLater()


def _preview(model, i):
    return model.data(model.index(i, model.COL_THUMB), Qt.ItemDataRole.DecorationRole)


def _deliver(job, width=80):
    image = QImage(8, 6, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.red)
    job.signals.done.emit(job.path, image, width, 60, 1.5, 10., True)


def _load(model, jobs, i):
    assert _preview(model, i) is None
    _deliver(jobs.pop())


def _retained(model):
    return sum(row.icon is not None for row in model._rows)


def test_only_a_preview_request_reopens_an_evicted_row(gallery):
    model, jobs = gallery
    paths = [f"{i}.png" for i in range(_CAPACITY + 1)]
    model.set_paths(paths)
    for i in range(_CAPACITY):
        _load(model, jobs, i)
    assert _retained(model) == _CAPACITY
    first = _preview(model, 0)
    old = ref(model._rows[1].icon)
    _load(model, jobs, _CAPACITY)
    assert _retained(model) == _CAPACITY
    assert old() is None and _preview(model, 0) is first
    assert not model.is_missing_at(1)
    assert model.index(1, model.COL_RES).data() == "80×60"
    assert all(model.index(1, c).data() for c in (model.COL_SIZE, model.COL_MTIME))
    model.sort(model.COL_RES, _DESC)
    assert not jobs
    _load(model, jobs, 1)
    assert not _preview(model, 1).isNull()
    assert not jobs and _retained(model) == _CAPACITY


@pytest.mark.parametrize("missing", [True, False])
def test_evicted_failures_reuse_a_placeholder_until_explicit_refetch(gallery, missing):
    model, jobs = gallery
    model.set_paths([f"{i}.png" for i in range(_CAPACITY + 1)])
    assert _preview(model, 0) is None
    for _ in range(_MAX_THUMB_RETRIES + 1):
        job = jobs.pop()
        job.signals.missing = missing
        job.signals.done.emit(job.path, QImage(), 0, 0, 1., 2., False)
    assert not jobs and not _preview(model, 0).isNull()
    for i in range(1, model.rowCount()):
        _load(model, jobs, i)
    assert _retained(model) == _CAPACITY
    assert model.is_missing_at(0) is missing
    for _ in range(3):
        assert not _preview(model, 0).isNull()
        assert model.index(0, model.COL_RES).data() == ""
    assert not jobs and _retained(model) == _CAPACITY
    model.refetch([model.path_at(0)])
    assert not jobs
    assert not _preview(model, 0).isNull()
    _deliver(jobs.pop(), 120)
    assert model.index(0, model.COL_RES).data() == "120×60"
    assert not model.is_missing_at(0) and not jobs


def test_duplicate_previews_follow_sort_refetch_and_removal(gallery, monkeypatch):
    monkeypatch.setattr(image_list_rows, "_PREVIEW_LIMIT", 2)
    model, jobs = gallery
    duplicate = "a.png"
    model.set_paths([duplicate, duplicate, "b.png"])
    first, second = (QPersistentModelIndex(model.index(i, 0)) for i in (0, 1))
    for i in range(2):
        assert _preview(model, i) is None
    assert len(jobs) == 1
    _deliver(jobs.pop())
    model.sort(model.COL_NAME, _DESC)
    assert (first.row(), second.row()) == (1, 2)
    kept = _preview(model, second.row())
    _load(model, jobs, 0)
    assert model._rows[first.row()].icon is None
    model.refetch([duplicate])
    assert not jobs and _preview(model, second.row()) is kept
    _deliver(jobs.pop(), 130)
    assert model._rows[first.row()].icon is None
    assert model.index(second.row(), model.COL_RES).data() == "130×60"
    model.sync_paths(["b.png", duplicate], None, model.COL_NAME, _DESC)
    assert first.isValid() and not second.isValid()
    assert _retained(model) == 1
    _load(model, jobs, first.row())
    assert _retained(model) == 2 and not jobs


@pytest.mark.parametrize("action", ["remove", "reset", "destroy"])
def test_discarding_rows_releases_pixels_even_with_a_live_wrapper(gallery, qapp, action):
    model, jobs = gallery
    model.set_paths(["old.png"])
    _load(model, jobs, 0)
    row = model._rows[0]
    old = ref(row.icon)
    if action == "remove":
        model.remove_paths([row.path])
    elif action == "reset":
        model.set_paths([row.path])
    else:
        model.deleteLater()
        qapp.sendPostedEvents(model, QEvent.Type.DeferredDelete)
        assert not isValid(model)
    assert row.icon is None and old() is None


@pytest.fixture
def view(qapp):
    table = ImageListView(None)
    table.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    table.resize(1100, 250)
    model, jobs = table.model(), []
    model._pool = SimpleNamespace(start=jobs.append)
    try:
        yield table, model, jobs
    finally:
        table.hide()
        table.deleteLater()


def _finish_page(table, jobs, count):
    for _ in range(count):
        _deliver(jobs.pop(0))
    table.viewport().grab()
    assert not jobs and _retained(table.model()) == count


def test_a_page_larger_than_the_limit_stays_loaded_until_it_leaves_view(view, monkeypatch):
    monkeypatch.setattr(image_list_rows, "_PREVIEW_LIMIT", 2)
    table, model, jobs = view
    table.set_paths([f"{i}.png" for i in range(100)])
    table.show()
    table.viewport().grab()
    count = table.rowAt(table.viewport().height() - 1) + 1
    assert count > 2
    _finish_page(table, jobs, count)
    path = model.path_at(0)
    old = _preview(model, 0)
    table.refetch([path])
    table.viewport().grab()
    assert _preview(model, 0) is old
    _deliver(jobs.pop(), 140)
    table.sortByColumn(model.COL_NAME, _DESC)
    table.viewport().grab()
    _finish_page(table, jobs, count)
    table.hideColumn(model.COL_THUMB)
    table.viewport().grab()
    assert not jobs and _retained(model) == 2


def test_repainting_a_loaded_page_skips_large_hidden_gaps(view, monkeypatch):
    table, model, jobs = view
    table.set_paths([f"{i}.png" for i in range(1000)])
    for i in range(1, 901):
        table.hideRow(i)
    table.show()
    table.viewport().grab()
    count = table.rowAt(table.viewport().height() - 1) + 1 - 900
    assert count > 1 and model.path_at(0) == jobs[0].path
    _finish_page(table, jobs, count)
    probes = []
    hidden = table.isRowHidden

    def check(i):
        probes.append(i)
        return hidden(i)

    monkeypatch.setattr(table, "isRowHidden", check)
    table.viewport().grab()
    assert not jobs and len(probes) <= count
