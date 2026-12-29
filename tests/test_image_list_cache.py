"""Retain recently displayed previews without losing the list's file facts."""
from __future__ import annotations

import stat
from types import SimpleNamespace
from unittest.mock import Mock
from weakref import ref

import pytest
from PIL import Image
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


def _deliver(job, width=80, *, signature=None):
    image = QImage(8, 6, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.red)
    job.signals.source_signature = signature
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


@pytest.mark.parametrize("inode", [0, 7])
def test_preview_version_lives_exactly_as_long_as_its_pixels(view, monkeypatch, tmp_path, inode):
    from Imervue.gui import image_list_worker

    table, model, jobs = view
    path = str(tmp_path / "photo.png")
    Image.new("RGB", (6, 5), "red").save(path)
    table.set_paths([path, "other.png"])
    monkeypatch.setattr(image_list_rows, "_PREVIEW_LIMIT", 1)
    read = Mock(return_value=SimpleNamespace(
        st_size=6, st_mtime=12., st_mtime_ns=12_000_000_001, st_dev=0, st_ino=inode))
    monkeypatch.setattr(image_list_worker, "os", SimpleNamespace(stat=read))
    _preview(model, 0)
    jobs.pop().run()
    expected = (6, 12_000_000_001, ".png")
    if inode:
        expected = (*expected, (0, inode))
    table.refetch([path])
    assert _preview(model, 0) is not None
    assert table.preview_signatures({path}) == {path: expected}
    read.assert_called_once_with(path)
    for _ in range(_MAX_THUMB_RETRIES + 1):
        job = jobs.pop()
        job.signals.source_signature = expected
        job.signals.done.emit(path, QImage(), 0, 0, 0., 0., False)
    assert table.preview_signatures({path}) == {}
    table.refetch([path])
    _preview(model, 0)
    _deliver(jobs.pop(), signature=expected)
    assert table.preview_signatures({path}) == {path: expected}
    _load(model, jobs, 1)
    assert table.preview_signatures({path}) == {}


@pytest.mark.parametrize(("icons", "background", "stack", "allowed"), [
    ((7,), 8, 1, False), ((8,), 7, 1, True), ((8, 8), 7, 1, True),
    ((7, 8), 8, 1, False), ((8, 7), 8, 1, False), ((7, 0, 8), 8, 1, False),
    ((7, 8, 0), 8, 1, False), ((7, 8, 8), 8, 1, False), ((0, 7, 8), 8, 1, False),
    ((7, 0), 8, 1, False), ((0, 7), 8, 1, False), ((0,), 7, 1, True),
    ((7, 8), 8, 0, True), ((8,), 7, 0, False),
])
def test_delete_uses_cached_list_occurrences_only_on_the_list_page(
        view, monkeypatch, icons, background, stack, allowed):
    from Imervue.gpu_image_view.actions.delete_observation import observe_paths
    from Imervue.system import deletion_guard

    table, model, jobs = view
    path = "photo.png"
    table.set_paths([path] * len(icons) + ["other.png"])
    attrs = (5, 10, ".png")
    for i, inode in enumerate(icons):
        _preview(model, i)
        _deliver(jobs.pop(), signature=(*attrs, (0, inode)) if inode else attrs)
    table.refetch([path])
    window = SimpleNamespace(_browse_mode="list", _view_stack=SimpleNamespace(currentIndex=lambda: stack),
                             image_list_view=table)
    version = (*attrs, (0, background))
    viewer = SimpleNamespace(main_window=window, _tile_file_signatures={path: version},
                             _deep_zoom_path=path, deep_zoom=SimpleNamespace(source_signature=version))
    current = deletion_guard.FileIdentity(stat.S_IFREG, 0, 8, 5, 10, 11, None)
    monkeypatch.setattr(deletion_guard, "_identity", lambda _path: current)
    class NoScan(list):
        def __iter__(self):
            pytest.fail("A mark must not scan the entire library")

    model._rows = NoScan(model._rows)
    for wall in (True, False):
        viewer.tile_grid_mode = wall
        marks = observe_paths(viewer, [path, path, "other.png"])
        assert (marks[path] is not None) is allowed
        assert marks["other.png"] is not None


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
