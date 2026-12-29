"""List presentation must never wait for a filesystem check on the GUI thread."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Event, Thread, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, Qt, QThreadPool, QTimer
from shiboken6 import isValid

from Imervue.gui import image_list_worker
from Imervue.gui.image_list_view import ImageListView

_ROLE = Qt.ItemDataRole


@pytest.fixture
def gallery(qapp):
    table = ImageListView(None)
    table.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    table.resize(1200, 240)
    jobs = []
    table.model()._pool = SimpleNamespace(start=jobs.append)
    try:
        yield table, table.model(), jobs
    finally:
        if isValid(table):
            table.hide()
            table.deleteLater()


def _trace_files(monkeypatch, paths):
    calls = []

    def track(function):
        def wrapper(path, *args, **kwargs):
            if str(path) in paths:
                calls.append((str(path), get_ident()))
            return function(path, *args, **kwargs)
        return wrapper

    monkeypatch.setattr(Path, "exists", track(Path.exists))
    monkeypatch.setattr(os, "stat", track(os.stat))
    return calls


def _check_roles(index, missing):
    assert ("Missing" in index.data()) == missing
    assert (index.data(_ROLE.BackgroundRole) is not None) == missing
    assert (index.data(_ROLE.ToolTipRole) != index.data(_ROLE.UserRole)) == missing


@pytest.mark.parametrize("columns", ["all", "reordered", "metadata", "name", "label", "narrow"])
def test_paint_resolves_presence_off_thread(gallery, tmp_path, monkeypatch, pump_until, columns):
    table, model, _ = gallery
    present, absent = str(tmp_path / "present.png"), str(tmp_path / "absent.png")
    Image.new("RGB", (8, 4)).save(present)
    if columns in ("name", "label"):
        visible = model.COL_NAME if columns == "name" else model.COL_LABEL
        for column in range(model.columnCount()):
            table.setColumnHidden(column, column != visible)
    elif columns == "metadata":
        table.hideColumn(model.COL_THUMB)
    elif columns in ("reordered", "narrow"):
        table.horizontalHeader().moveSection(model.COL_NAME, 0)
        if columns == "narrow":
            table.resize(210, 240)
    gui = get_ident()
    pool = model._pool = QThreadPool()
    paths = [present, absent]
    calls = _trace_files(monkeypatch, paths)
    opened = Mock(wraps=Image.open)
    monkeypatch.setattr(image_list_worker, "Image", SimpleNamespace(open=opened, Resampling=Image.Resampling))
    try:
        table.set_paths(paths)
        table.show()
        table.viewport().grab()
        assert pump_until(lambda: all(row.missing is not None for row in model._rows))
        for i in range(2):
            _check_roles(model.index(i, model.COL_NAME), i == 1)
        assert all(thread != gui for _, thread in calls)
        assert [path for path, _ in calls].count(present) == 1
        if columns in ("name", "label", "narrow"):
            Path(absent).touch()
            table.refetch([absent])
            assert pump_until(lambda: model._rows[1].missing is False)
            _check_roles(model.index(1, model.COL_NAME), False)
            opened.assert_not_called()
            assert not any(row.fetched for row in model._rows)
        else:
            opened.assert_called_once()
    finally:
        table.hide()
        pool.waitForDone()


@pytest.mark.parametrize("role", [_ROLE.DisplayRole, _ROLE.BackgroundRole, _ROLE.ToolTipRole])
def test_cold_role_stays_lazy_but_explicit_query_is_immediate(
        gallery, tmp_path, monkeypatch, pump_until, role):
    table, model, jobs = gallery
    path = str(tmp_path / "cold.png")
    calls = _trace_files(monkeypatch, [path])
    table.set_paths([path])
    name = model.index(0, model.COL_NAME)
    name.data(role)
    assert not calls and not jobs
    assert model.is_missing_at(0) and calls
    assert pump_until(lambda: not model._reads)
    assert not jobs
    _check_roles(name, True)


@pytest.mark.parametrize("change", ["reset", "restore", "refetch", "dispose"])
def test_queued_absence_cannot_mark_a_replaced_file(gallery, tmp_path, qapp, pump_until, change):
    table, model, jobs = gallery
    path = str(tmp_path / "restored.png")
    table.set_paths([path])
    model.index(0, model.COL_NAME).data()
    assert pump_until(lambda: len(jobs) == 1)
    old = jobs.pop()
    sender = Thread(target=old.run)
    sender.start()
    sender.join()
    assert model._rows[0].missing is None
    Path(path).touch()
    if change == "dispose":
        table.deleteLater()
        qapp.sendPostedEvents(table, QEvent.Type.DeferredDelete)
        assert not model._reads and not isValid(model)
        qapp.sendPostedEvents(old.signals, QEvent.Type.DeferredDelete)
        assert not isValid(old.signals)
        assert not jobs
        return
    if change == "refetch":
        table.refetch([path])
        table.refetch([path])
    else:
        if change == "restore":
            table.remove_paths([path])
        table.set_paths([path], incremental=change == "restore")
        model.index(0, model.COL_NAME).data()
    assert pump_until(lambda: len(jobs) == 1)
    assert model._rows[0].missing is None
    jobs.pop().run()
    assert model._rows[0].missing is False and not model._rows[0].fetched
    assert not jobs and not model._reads and not model._in_flight


@pytest.mark.parametrize("remove_one", [True, False])
def test_one_read_follows_requested_duplicates_through_sort_and_removal(
        gallery, tmp_path, pump_until, remove_one):
    table, model, jobs = gallery
    path, other = str(tmp_path / "z.png"), str(tmp_path / "a.png")
    table.set_paths([path, other, path])
    model.index(2, model.COL_NAME).data()
    model.index(0, model.COL_LABEL).data(_ROLE.BackgroundRole)
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    assert pump_until(lambda: len(jobs) == 1)
    if remove_one:
        table.set_paths([path, other], incremental=True)
    changes = []
    model.dataChanged.connect(lambda a, b, roles: changes.append((a.row(), b.column(), roles)))
    jobs.pop().run()
    assert model._rows[0].missing is None
    assert all(row.missing is True and not row.fetched for row in model._rows[1:])
    assert sorted(i for i, _, _ in changes) == list(range(1, model.rowCount()))
    for _, last, roles in changes:
        assert last == model.COL_COUNT - 1
        assert set(roles) == {_ROLE.DisplayRole, _ROLE.BackgroundRole, _ROLE.ToolTipRole}
    assert not jobs and not model._reads


def test_a_thumbnail_requested_mid_stat_waits_for_it_to_drain(gallery, tmp_path, pump_until):
    table, model, jobs = gallery
    path = str(tmp_path / "late.png")
    Image.new("RGB", (7, 5)).save(path)
    table.set_paths([path])
    model.index(0, model.COL_NAME).data(_ROLE.ToolTipRole)
    assert pump_until(lambda: len(jobs) == 1)
    first = jobs.pop()
    model.index(0, model.COL_THUMB).data(_ROLE.DecorationRole)
    model.index(0, model.COL_RES).data()
    assert not jobs
    first.run()
    assert len(jobs) == 1 and not model._rows[0].fetched
    jobs.pop().run()
    assert model.index(0, model.COL_RES).data() == "7×5"
    assert model._rows[0].fetched and not model._reads and not jobs


def test_denied_stat_stays_unknown_until_refetch(gallery, tmp_path, monkeypatch, pump_until):
    table, model, jobs = gallery
    path = str(tmp_path / "denied.png")
    table.set_paths([path])
    name = model.index(0, model.COL_NAME)
    stat = Mock(side_effect=PermissionError)
    monkeypatch.setattr(image_list_worker, "os", SimpleNamespace(stat=stat))
    name.data()
    assert pump_until(lambda: len(jobs) == 1)
    jobs.pop().run()
    assert model._rows[0].missing is None
    _check_roles(name, False)
    stat.assert_called_once_with(path)
    assert not jobs and not model._reads
    stat.side_effect = FileNotFoundError
    table.refetch([path])
    name.data()
    assert pump_until(lambda: len(jobs) == 1)
    jobs.pop().run()
    _check_roles(name, True)
    assert not jobs and not model._reads


@pytest.mark.parametrize("cancel", [False, True])
def test_pending_file_size_sort_already_checks_presence(gallery, tmp_path, pump_until, cancel):
    table, model, jobs = gallery
    path = str(tmp_path / "sorted.png")
    table.set_paths([path])
    table.sortByColumn(model.COL_SIZE, Qt.SortOrder.AscendingOrder)
    scan = jobs.pop()
    name = model.index(0, model.COL_NAME)
    name.data()
    turn = Event()
    QTimer.singleShot(0, turn.set)
    assert pump_until(turn.is_set)
    assert not jobs
    if cancel:
        table.sortByColumn(model.COL_NAME, Qt.SortOrder.AscendingOrder)
    scan.run()
    if cancel:
        assert pump_until(lambda: len(jobs) == 1)
        jobs.pop().run()
    assert pump_until(lambda: not model._reads)
    _check_roles(name, True)
    assert not jobs and not model._rows[0].fetched


def test_refetch_repaints_a_cached_duplicate_while_another_is_loading(gallery, tmp_path, pump_until):
    table, model, jobs = gallery
    path = str(tmp_path / "duplicate.png")
    table.set_paths([path, path])
    model._rows[0].missing = False
    model.index(1, model.COL_NAME).data()
    assert pump_until(lambda: len(jobs) == 1)
    model.dataChanged.connect(lambda first, *_: model.index(first.row(), model.COL_NAME).data())
    table.refetch([path])
    jobs.pop().run()
    jobs.pop().run()
    assert [row.missing for row in model._rows] == [True, True]
    assert not jobs and not model._reads
