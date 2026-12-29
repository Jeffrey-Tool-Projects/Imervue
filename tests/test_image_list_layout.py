"""Static list ordering and the Qt selection that follows each photo."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from PySide6.QtCore import QItemSelection, QItemSelectionModel, QPersistentModelIndex, Qt

from Imervue.gui.image_list_view import ImageListModel, ImageListView
from Imervue.system.natural_sort import natural_key
from Imervue.user_settings import user_setting_dict as settings

_ASC = Qt.SortOrder.AscendingOrder
_DESC = Qt.SortOrder.DescendingOrder
_FLAGS = QItemSelectionModel.SelectionFlag
_RATINGS = "image_ratings"
_LABELS = "image_color_labels"


@pytest.fixture
def table(qapp):
    view = ImageListView(None)
    try:
        yield view
    finally:
        view.deleteLater()


def _paths(model):
    return [model.path_at(i) for i in range(model.rowCount())]


@pytest.mark.parametrize("column", [
    ImageListModel.COL_NAME, ImageListModel.COL_THUMB, ImageListModel.COL_TYPE,
])
def test_file_order_matches_path_components_and_unicode_numbers(qapp, column):
    paths = [
        "two/照片１２.JPG", "one/照片2.jpg", "three/照片02.JPG", "four/照片2.jpg",
        "a/.profile", "b/..dots", ".photo.png", "x.raw/", "z.JpG/.", "last.",
        "no_extension", "album.v1/scan.TIFF", "a.tar.GZ", "x/.../", "", ".", "..",
        r"C:\a.b\photo2.PNG", r"\\server\share.jpg", "C:drive-relative.tif",
    ]
    model = ImageListModel(paths)

    def key(path):
        if column == model.COL_TYPE:
            return Path(path).suffix.lower()
        return natural_key(Path(path).name)

    for order in (_ASC, _DESC):
        model.sort(column, order)
        paths = sorted(paths, key=key, reverse=order == _DESC)
        assert _paths(model) == paths


@pytest.mark.parametrize(("column", "setting", "marks", "ascending"), [
    (ImageListModel.COL_RATING, _RATINGS,
     {"a": "4", "b": None, "c": "bad", "d": -1, "e": 4.2, "f": 2, "": 1},
     ["d", "b", "c", "", "f", "a", "e"]),
    (ImageListModel.COL_LABEL, _LABELS,
     {"a": "blue", "b": "other", "c": "red", "d": "blue", "e": "orange", "": "yellow"},
     ["c", "a", "d", "f", "", "e", "b"]),
])
def test_mark_sort_uses_one_current_mapping_per_sort(qapp, monkeypatch, column, setting, marks, ascending):
    class Profile(dict):
        reads = 0

        def get(self, key, default=None):
            if key == setting:
                self.reads += 1
            return super().get(key, default)

    profile = Profile({setting: marks})
    monkeypatch.setattr(settings, "user_setting_dict", profile)
    model = ImageListModel(["a", "b", "c", "d", "e", "f", ""])
    model.sort(column)
    assert _paths(model) == ascending
    profile[setting] = {"a": 5} if setting == _RATINGS else {"a": "red"}
    model.sort(column, _DESC if setting == _RATINGS else _ASC)
    assert _paths(model) == ["a", *(path for path in ascending if path != "a")]
    assert profile.reads == 2


@pytest.mark.parametrize("paths", [[], [""], ["", ""]])
def test_label_sort_without_a_path_leaves_the_profile_untouched(qapp, monkeypatch, paths):
    profile = {}
    monkeypatch.setattr(settings, "user_setting_dict", profile)
    model = ImageListModel(paths)
    model.sort(model.COL_LABEL)
    assert _paths(model) == paths and _LABELS not in profile


def test_mixed_cells_and_hidden_duplicate_follow_exact_occurrences(table):
    paths = ["p9", "p1", "p4", "p2", "p9", "p3"]
    table.set_paths(paths)
    model, selection = table.model(), table.selectionModel()
    selection.select(QItemSelection(model.index(0, 0), model.index(2, model.COL_COUNT - 1)), _FLAGS.Select)
    selection.select(QItemSelection(model.index(3, 2), model.index(4, 4)), _FLAGS.Select)
    selection.select(model.index(5, 6), _FLAGS.Select)
    selection.setCurrentIndex(model.index(4, 4), _FLAGS.NoUpdate)
    cursor = QPersistentModelIndex(table.currentIndex())
    table.setRowHidden(4, True)
    table.setColumnHidden(2, True)
    cells = {(i.row(), i.column()) for i in selection.selectedIndexes()}
    events = []
    model.layoutAboutToBeChanged.connect(lambda: events.append("before"))
    model.layoutChanged.connect(lambda: events.append("after"))

    for order, indices in [(_ASC, [1, 3, 5, 2, 0, 4]), (_DESC, [0, 4, 2, 5, 3, 1])]:
        model.sort(model.COL_NAME, order)
        model.sort(model.COL_NAME, order)
        assert _paths(model) == [paths[i] for i in indices]
        assert table.currentIndex() == cursor == model.index(indices.index(4), 4)
        assert table.isRowHidden(cursor.row()) and table.isColumnHidden(2)
        assert {(indices[i.row()], i.column()) for i in selection.selectedIndexes()} == cells
        assert table.selected_paths() == [paths[i] for i in indices if i < 3]
    assert events == ["before", "after"] * 2


def test_large_row_selection_does_not_pin_every_cell_during_sort(table):
    paths = [f"p{i}" for i in range(2048)]
    table.set_paths(paths)
    model = table.model()
    block = QItemSelection(model.index(256, 0), model.index(1279, model.COL_COUNT - 1))
    table.selectionModel().select(block, _FLAGS.Select)
    counts = []
    model.layoutAboutToBeChanged.connect(lambda: counts.append(len(model.persistentIndexList())))

    model.sort(model.COL_NAME, _DESC)

    assert table.selected_paths() == paths[256:1280][::-1]
    assert len(counts) == 1 and counts[0] < 2 * 1024


def test_scattered_removal_relocates_the_interrupted_thumbnail_and_selection(table, tmp_path):
    paths = [str(tmp_path / f"p{i}.png") for i in range(41)]
    Image.new("RGB", (7, 3)).save(paths[17])
    table.set_paths(paths)
    model, selection = table.model(), table.selectionModel()
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append)
    selection.setCurrentIndex(model.index(17, model.COL_NAME), _FLAGS.Select | _FLAGS.Rows)
    selection.select(model.index(18, 0), _FLAGS.Select | _FLAGS.Rows)
    cursor = QPersistentModelIndex(table.currentIndex())
    removed = QPersistentModelIndex(model.index(18, 0))
    table.setRowHidden(5, True)
    model.data(model.index(17, model.COL_THUMB), Qt.ItemDataRole.DecorationRole)
    table.refetch([paths[17]])
    changes = []
    model.rowsRemoved.connect(lambda _, a, b: changes.append((a, b)))

    table.remove_paths(paths[::2])
    jobs.pop().run()
    Image.new("RGB", (8, 4)).save(paths[17])
    jobs.pop().run()

    assert _paths(model) == paths[1::2] and changes == [(20, 40)]
    assert table.selected_paths() == [paths[17]] and not removed.isValid()
    assert cursor == table.currentIndex() == model.index(8, model.COL_NAME)
    assert table.isRowHidden(2)
    assert model.data(model.index(8, model.COL_RES)) == "8×4" and not jobs
