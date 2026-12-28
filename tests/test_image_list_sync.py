"""Selection and row identity across list refreshes, undo and late thumbnail results."""
from __future__ import annotations

from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QItemSelectionModel, QPersistentModelIndex, Qt
from PySide6.QtGui import QImage

from Imervue.gpu_image_view.actions.delete import record_delete_undo, undo_delete
from Imervue.gui.image_list_view import ImageListModel, ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin


def _paths(names):
    return [f"album/{name}.jpg" for name in names]


@pytest.fixture
def gallery(qapp, monkeypatch):
    owner = MainWindowBrowseMixin()
    owner._browse_mode = "list"
    owner._image_metadata_index = None
    owner.viewer = SimpleNamespace(
        main_window=owner, model=SimpleNamespace(images=[]), undo_stack=[], current_index=0,
        update=Mock(), run_shortcut_action=lambda key: undo_delete(owner.viewer),
    )
    owner.image_list_view = table = ImageListView(owner)
    model = table.model()
    workers = []
    model._pool = SimpleNamespace(start=workers.append)
    probes = []
    exists = Path.exists

    def probe(path):
        if path.parts[:1] == ("album",):
            probes.append(path.as_posix())
            return True
        return exists(path)

    monkeypatch.setattr(Path, "exists", probe)
    events = []
    model.modelReset.connect(lambda: events.append("reset"))
    model.layoutChanged.connect(lambda: events.append("layout"))
    model.rowsInserted.connect(lambda _, a, b: events.append(("insert", a, b)))
    model.rowsRemoved.connect(lambda _, a, b: events.append(("remove", a, b)))

    def show(paths):
        owner.viewer.model.images = paths.copy()
        owner.refresh_list_view()

    try:
        yield SimpleNamespace(owner=owner, viewer=owner.viewer, table=table, model=model,
                              probes=probes, events=events, workers=workers, show=show)
    finally:
        table.deleteLater()


def _rows(gallery):
    return [gallery.model.path_at(i) for i in range(gallery.model.rowCount())]


def _select(gallery, path):
    index = gallery.model.index(_rows(gallery).index(path), gallery.model.COL_NAME)
    flags = QItemSelectionModel.SelectionFlag
    gallery.table.selectionModel().setCurrentIndex(index, flags.ClearAndSelect | flags.Rows)
    return QPersistentModelIndex(index)


@pytest.mark.parametrize(("column", "order", "expected"), [
    (-1, Qt.SortOrder.AscendingOrder, "deabc"),
    (ImageListModel.COL_NAME, Qt.SortOrder.AscendingOrder, "abcde"),
    (ImageListModel.COL_NAME, Qt.SortOrder.DescendingOrder, "edcba"),
])
def test_undo_adds_only_the_missing_row_and_preserves_the_cursor(gallery, column, order, expected):
    g = gallery
    g.table.sortByColumn(column, order)
    paths = g.viewer._unfiltered_images = _paths("deabc")
    g.show(paths)
    gone = paths[2]
    g.viewer.model.images.pop(2)
    g.table.remove_paths([gone])
    record_delete_undo(g.viewer, {"mode": "delete", "deleted_paths": [gone], "indices": [2]})
    cursor = _select(g, paths[3])
    kept = g.model._rows[cursor.row()]
    kept.fetched, kept.width = True, 4123
    g.events.clear()
    g.probes.clear()

    g.owner.undo_from_list()
    g.owner.refresh_list_view()

    assert _rows(g) == _paths(expected)
    assert g.probes == [gone]
    assert g.events == [("insert", expected.index("a"), expected.index("a"))]
    assert g.table.selected_paths() == [paths[3]]
    assert cursor.isValid() and cursor == g.table.currentIndex()
    assert g.model._rows[cursor.row()] is kept and kept.fetched and kept.width == 4123


def test_many_interleaved_restores_use_bounded_model_notifications(gallery):
    g = gallery
    paths = _paths(range(2000))
    g.show(paths[::2])
    cursor = _select(g, paths[1100])
    second = g.model.index(800, 0)
    flags = QItemSelectionModel.SelectionFlag
    g.table.selectionModel().select(second, flags.Select | flags.Rows)
    g.probes.clear()
    g.events.clear()

    g.show(paths)

    assert _rows(g) == paths
    assert sorted(g.probes) == sorted(paths[1::2])
    assert "reset" not in g.events and len(g.events) <= 2
    assert cursor.isValid() and cursor == g.table.currentIndex() and cursor.row() == 1100
    assert set(g.table.selected_paths()) == {paths[1100], paths[1600]}


def test_no_op_never_stat_or_resort_survivors(gallery, monkeypatch):
    g = gallery
    g.table.sortByColumn(g.model.COL_NAME, Qt.SortOrder.DescendingOrder)
    g.show(_paths(range(200)))
    cursor = _select(g, _paths(["16"])[0])
    g.probes.clear()
    g.events.clear()
    key = Mock(side_effect=AssertionError("unchanged names should not be sorted again"))
    monkeypatch.setattr("Imervue.gui.image_list_sort.natural_key", key)

    g.owner.refresh_list_view()

    assert not g.probes and not g.events
    assert cursor.isValid()


def test_mixed_refresh_preserves_duplicate_occurrences_and_invalidates_removed_indexes(gallery):
    g = gallery
    g.show(_paths("abbce"))
    first, second, lost = [QPersistentModelIndex(g.model.index(i, 1)) for i in (1, 2, 3)]
    original = g.model._rows[:]
    g.events.clear()
    g.probes.clear()

    g.show(_paths("bdaeb"))

    assert _rows(g) == _paths("bdaeb")
    assert (first.row(), second.row()) == (0, 4)
    assert not lost.isValid()
    assert g.model._rows[first.row()] is original[1]
    assert g.model._rows[second.row()] is original[2]
    assert "reset" not in g.events and g.probes == _paths("d")


def test_additions_keep_equal_sort_keys_in_input_order_and_recheck_ratings(gallery, monkeypatch):
    from Imervue.user_settings.user_setting_dict import user_setting_dict

    g = gallery
    paths = _paths("dcabe")
    ratings = {paths[0]: 1, paths[3]: 1}
    monkeypatch.setitem(user_setting_dict, "image_ratings", ratings)
    g.table.sortByColumn(g.model.COL_RATING, Qt.SortOrder.DescendingOrder)
    g.show(paths[::2])
    cursor = _select(g, paths[2])
    g.show(paths)
    assert _rows(g) == _paths("dbcae")
    g.events.clear()
    g.probes.clear()
    ratings[paths[2]] = 5
    g.owner.refresh_list_view()

    assert _rows(g) == _paths("adbce")
    assert cursor.isValid() and cursor == g.table.currentIndex() and cursor.row() == 0
    assert not g.probes and g.events == ["layout"]


def test_explicit_reset_and_metadata_source_change_still_rebuild(gallery):
    g = gallery
    paths = _paths("abc")
    g.show(paths)
    current = _select(g, paths[0])
    g.table.set_paths(paths)
    assert not current.isValid()
    source = SimpleNamespace(peek=Mock(return_value=SimpleNamespace(
        size=8192, width=193, height=144, mtime_ns=1900000000)))
    g.owner._image_metadata_index = source
    g.show(paths)
    assert g.model._rows[0].width == 193
    assert source.peek.call_count == len(paths)
    g.owner._image_metadata_index = None
    g.show(paths)
    assert g.model._rows[0].width is None


@pytest.mark.parametrize("reset", [False, True])
def test_late_worker_cannot_overwrite_a_new_row_with_the_same_path(gallery, reset, pump_until):
    g = gallery
    paths = _paths("ab")
    g.show(paths)
    g.model._ensure_fetched(g.model._rows[0])
    prior = g.workers[-1]
    if reset:
        g.table.set_paths(paths)
    else:
        g.table.remove_paths(paths[:1])
        g.show(paths)
    row = g.model._rows[0]
    g.model._ensure_fetched(row)
    fresh = g.workers[-1]

    prior.signals.done.emit(paths[0], QImage(), 10, 20, 5., 3., True)
    assert not row.fetched and paths[0] in g.model._in_flight
    fresh.signals.done.emit(paths[0], QImage(), 30, 40, 7., 6., True)
    assert pump_until(lambda: row.fetched)
    assert row.width == 30 and row.height == 40


def test_pending_survivor_refetch_is_not_lost_across_refresh(gallery, pump_until):
    g = gallery
    paths = _paths("ab")
    g.show(paths)
    row = g.model._rows[1]
    g.model._ensure_fetched(row)
    g.owner.refetch_list_rows(paths[1:])
    g.show(_paths("acb"))
    g.workers[0].signals.done.emit(paths[1], QImage(), 10, 20, 5., 3., True)
    assert pump_until(lambda: len(g.workers) == 2)
    assert not row.fetched
    g.workers[-1].signals.done.emit(paths[1], QImage(), 60, 80, 8., 7., True)
    assert pump_until(lambda: row.fetched)
    assert row is g.model._rows[2] and row.width == 60


@pytest.mark.parametrize("mode", ["delete", "filter"])
def test_interleaved_removal_keeps_persistent_indexes_with_bounded_notifications(gallery, mode):
    g = gallery
    paths = _paths(range(1000))
    g.show(paths)
    cursor = _select(g, paths[800])
    removed = QPersistentModelIndex(g.model.index(801, 0))
    g.events.clear()
    g.probes.clear()

    if mode == "delete":
        g.table.remove_paths(paths[1::2])
    else:
        g.show(paths[::2])

    assert _rows(g) == paths[::2]
    assert g.table.selected_paths() == [paths[800]]
    assert cursor == g.table.currentIndex() and cursor.row() == 400
    assert not removed.isValid()
    assert not g.probes and "reset" not in g.events
    assert len(g.events) <= 2


def test_old_queued_result_cannot_claim_a_restored_row(gallery, pump_until):
    g = gallery
    paths = _paths("ab")
    g.show(paths)
    path = paths[0]
    g.model._ensure_fetched(g.model._rows[0])
    changes = []
    g.model.dataChanged.connect(lambda *_: changes.append(g.model._rows[0].width))

    def queue_result(width):
        worker = g.workers.pop()
        thread = Thread(target=worker.signals.done.emit,
                        args=(path, QImage(), width, 12, 9., 1., True))
        thread.start()
        thread.join()

    queue_result(10)
    assert not changes
    g.table.remove_paths([path])
    g.show(paths)
    g.model._ensure_fetched(g.model._rows[0])
    queue_result(30)
    assert pump_until(lambda: not g.model._in_flight)
    assert changes == [30]


def test_unchanged_ratings_do_not_trigger_repeated_sorts(gallery, monkeypatch):
    g = gallery
    g.table.sortByColumn(g.model.COL_RATING, Qt.SortOrder.DescendingOrder)
    g.show(_paths("decab"))
    g.events.clear()
    g.probes.clear()
    sort = Mock(wraps=g.model.sort)
    monkeypatch.setattr(g.model, "sort", sort)

    g.owner.refresh_list_view()

    assert not g.events and not g.probes
    sort.assert_not_called()


def test_folder_change_discards_the_previous_rows_and_outstanding_reads(gallery):
    g = gallery
    g.show(_paths("ab"))
    index = _select(g, _paths("a")[0])
    g.model._ensure_fetched(g.model._rows[0])
    g.show(["other/a.jpg", "other/b.jpg"])
    assert not index.isValid() and not g.table.selected_paths()
    assert not g.model._in_flight
    assert _rows(g) == ["other/a.jpg", "other/b.jpg"]


def test_read_started_by_a_removal_observer_cannot_update_the_restored_copy(gallery):
    g = gallery
    paths = _paths("abc")
    g.show(paths)
    g.model.rowsAboutToBeRemoved.connect(
        lambda _, first, last: g.model._ensure_fetched(g.model._rows[first]))
    g.table.remove_paths(paths[:1])
    prior = g.workers[-1]
    g.show(paths)
    row = g.model._rows[0]
    g.model._ensure_fetched(row)
    prior.signals.done.emit(paths[0], QImage(), 10, 20, 5., 3., True)
    assert not row.fetched and paths[0] in g.model._in_flight


def test_fetch_follows_the_requested_occurrence_of_a_duplicate(gallery):
    g = gallery
    paths = _paths("aab")
    g.show(paths)
    first, second = g.model._rows[:2]
    g.model._ensure_fetched(second)
    g.show(_paths("baac"))
    g.workers[0].signals.done.emit(paths[1], QImage(), 42, 21, 1., 1., True)
    assert not first.fetched
    assert second is g.model._rows[2] and second.width == 42
