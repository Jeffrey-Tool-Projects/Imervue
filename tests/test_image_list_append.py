"""Incremental folder batches arriving during a list metadata sort."""
from __future__ import annotations

from threading import Thread
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPersistentModelIndex, Qt

from Imervue.gui import image_list_sort_worker
from Imervue.gui.image_list_sort_worker import _SortValues
from Imervue.gui.image_list_view import ImageListModel, ImageListView

_ASC = Qt.SortOrder.AscendingOrder
_DESC = Qt.SortOrder.DescendingOrder
_SIZE = ImageListModel.COL_SIZE
_RES = ImageListModel.COL_RES
_MTIME = ImageListModel.COL_MTIME


@pytest.fixture
def gallery(qapp, monkeypatch):
    table = ImageListView(None)
    jobs, reads = [], []
    table.model()._pool = SimpleNamespace(start=jobs.append)

    def read(path, resolution):
        reads.append(path)
        if path == "bad":
            return _SortValues(path)
        if path == "gone":
            return _SortValues(path, missing=True)
        value = {"a": 2, "b": 1, "c": 2, "d": 3, "e": 1}[path]
        if resolution:
            return _SortValues(path, width=value, height=1)
        return _SortValues(path, size_kb=value, mtime=value)

    monkeypatch.setattr(image_list_sort_worker, "_read_values", read)
    try:
        yield table, jobs, reads
    finally:
        table.deleteLater()


def _paths(model):
    return [model.path_at(i) for i in range(model.rowCount())]


@pytest.mark.parametrize("column", [_SIZE, _RES, _MTIME])
def test_appends_keep_the_snapshot_and_finish_with_one_stable_layout(gallery, column):
    table, jobs, reads = gallery
    model = table.model()
    paths = ["c", "a", "b", "c"]
    table.set_paths(paths)
    table.sortByColumn(model.COL_NAME, _ASC)
    table.setCurrentIndex(model.index(3, model.COL_NAME))
    cursor = QPersistentModelIndex(table.currentIndex())
    headers, layouts = [], []
    model.headerDataChanged.connect(lambda *_: headers.append(model._busy_column))
    model.layoutChanged.connect(lambda: layouts.append(_paths(model)))
    table.sortByColumn(column, _ASC)
    first = jobs.pop()
    assert first.paths == ("a", "b", "c")

    for path in ["bad", "d", "c", "gone", "d"]:
        paths.append(path)
        table.set_paths(paths, incremental=True)
        assert model.rowCount() == len(paths) and cursor == table.currentIndex()
        assert not jobs and not layouts and headers == [column]
    first.run()
    assert reads == ["a", "b", "c"]
    assert len(jobs) == 1 and jobs[0].paths == ("bad", "d", "gone")
    assert not layouts and headers == [column]

    table.sortByColumn(column, _DESC)
    paths.extend(["a", "e", "bad"])
    table.set_paths(paths, incremental=True)
    jobs.pop().run()
    assert not layouts and headers == [column]
    assert len(jobs) == 1 and jobs[0].paths == ("e",)
    paths.extend(["gone", "bad", "b"])
    table.set_paths(paths, incremental=True)
    jobs.pop().run()

    assert not jobs and reads == ["a", "b", "c", "bad", "d", "gone", "e"]
    expected = [*"ddcaccabeb", "bad", "gone", "bad", "gone", "bad"]
    assert headers == [column, None] and layouts == [expected]
    assert cursor.row() == 4 and cursor == table.currentIndex()
    assert table.selected_paths() == ["c"]
    assert len({id(row) for row in model._rows}) == len(paths)
    assert all(row.missing is True for row in model._rows if row.path == "gone")
    assert not any(row.fetched for row in model._rows)


def test_cached_or_repeated_appends_require_no_followup(gallery):
    table, jobs, reads = gallery
    model = table.model()
    metadata = SimpleNamespace(size=0, width=1, height=1, mtime_ns=0)
    index = SimpleNamespace(peek={"a": metadata}.get)
    table.set_paths(["b", "bad"], index)
    table.sortByColumn(_SIZE, _ASC)
    table.set_paths(["b", "bad", "a", "bad", "b"], index, incremental=True)
    jobs.pop().run()
    assert not jobs and reads == ["b", "bad"]
    assert _paths(model) == ["a", "b", "b", "bad", "bad"]
    assert model._busy_column is None


@pytest.mark.parametrize("interrupt", ["reset", "refetch", "remove", "sort", "replace", "dispose"])
def test_interruption_discards_queued_tail_results(gallery, qapp, interrupt):
    table, jobs, reads = gallery
    model = table.model()
    table.set_paths(["b"])
    table.sortByColumn(_SIZE, _ASC)
    table.set_paths(["b", "c"], incremental=True)
    jobs.pop().run()
    assert reads == ["b"]
    sender = Thread(target=jobs.pop().run)
    sender.start()
    sender.join()
    assert reads == ["b", "c"]

    if interrupt == "reset":
        model.set_paths(["c"])
    elif interrupt == "refetch":
        table.refetch(["c"])
    elif interrupt == "remove":
        table.remove_paths(["b"])
    elif interrupt == "sort":
        table.sortByColumn(_RES, _ASC)
    elif interrupt == "replace":
        table.set_paths(["c", "d"], incremental=True)
    else:
        model.deleteLater()
        qapp.sendPostedEvents(model, QEvent.Type.DeferredDelete)

    qapp.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert all(row.size_kb is None for row in model._rows if row.path == "c")
    if interrupt in {"reset", "dispose"}:
        assert not jobs
    else:
        assert len(jobs) == 1 and "c" in jobs[0].paths
        jobs.pop().run()
        assert not jobs and model._busy_column is None
