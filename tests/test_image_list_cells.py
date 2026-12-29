"""Cell values and the file reads requested by each Qt item role."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QColor, QImage

from Imervue.gui.image_list_model import ImageListModel
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.user_settings.user_setting_dict import user_setting_dict

_ROLE = Qt.ItemDataRole
_COLUMNS = range(ImageListModel.COL_COUNT)
_METADATA = (ImageListModel.COL_RES, ImageListModel.COL_SIZE, ImageListModel.COL_MTIME)


@pytest.fixture
def gallery(qapp, tmp_path):
    paths = [str(tmp_path / f"photo.{i}.PnG") for i in _COLUMNS]
    model = ImageListModel(paths, defer_presence=True)
    jobs = []
    model._pool = SimpleNamespace(start=jobs.append)
    try:
        yield model, paths, jobs
    finally:
        model.deleteLater()


@pytest.mark.parametrize("column", _COLUMNS)
@pytest.mark.parametrize(("role", "full", "presence"), [
    (_ROLE.DisplayRole, _METADATA, (ImageListModel.COL_NAME,)),
    (_ROLE.DecorationRole, (ImageListModel.COL_THUMB,), ()),
    (_ROLE.BackgroundRole, (), _COLUMNS),
    (_ROLE.ToolTipRole, (), _COLUMNS),
])
def test_cold_cell_request(gallery, pump_until, column, role, full, presence):
    model, paths, jobs = gallery
    model.index(0, column).data(role)
    if column in presence:
        assert not jobs
        assert pump_until(lambda: bool(jobs))
    elif column not in full:
        assert not jobs and not model._reads
        return
    assert [(job.path, job.presence_only) for job in jobs] == [(paths[0], column in presence)]


def test_alignment_paths_and_unused_roles_do_not_probe_files(gallery):
    model, paths, jobs = gallery
    right = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    alignments = {
        model.COL_RATING: int(Qt.AlignmentFlag.AlignCenter),
        model.COL_RES: right,
        model.COL_SIZE: right,
    }
    ignored = (_ROLE.FontRole, _ROLE.ForegroundRole, _ROLE.CheckStateRole, _ROLE.UserRole + 1)
    for column in _COLUMNS:
        index = model.index(column, column)
        assert index.data(_ROLE.TextAlignmentRole) == alignments.get(column)
        assert index.data(_ROLE.UserRole) == paths[column]
        for role in ignored:
            assert index.data(role) is None
    for role in _ROLE:
        assert model.data(QModelIndex(), role) is None
    assert not jobs
    assert all(row.missing is None for row in model._rows)
    assert not model._reads


def test_loaded_cells_use_live_labels_and_ratings(gallery):
    model, paths, jobs = gallery
    path = paths[0]
    labels = user_setting_dict["image_color_labels"] = {path: "blue"}
    ratings = user_setting_dict["image_ratings"] = {path: 3}
    thumb = model.index(0, model.COL_THUMB)
    assert thumb.data(_ROLE.DecorationRole) is None
    timestamp = datetime(2025, 6, 8, 13, 14).timestamp()
    jobs.pop().signals.done.emit(path, QImage(), 800, 600, 1536.0, timestamp, True)
    assert not thumb.data(_ROLE.DecorationRole).isNull()
    assert [model.index(0, col).data() for col in _COLUMNS] == [
        "", "Blue", "★★★☆☆", "photo.0.PnG", "800×600", "1.50 MB", "PNG", "2025-06-08 13:14",
    ]
    label = model.index(0, model.COL_LABEL)
    assert label.data(_ROLE.BackgroundRole) == QColor(80, 140, 220, 200)
    assert label.data(_ROLE.ToolTipRole) == path
    assert label.data(_ROLE.DecorationRole) is None
    labels.clear()
    ratings[path] = 5
    assert label.data() == ""
    assert label.data(_ROLE.BackgroundRole) is None
    assert model.index(0, model.COL_RATING).data() == "★★★★★"
    assert not jobs


def test_standalone_missing_file_uses_current_language_and_overrides_label(qapp, tmp_path, monkeypatch):
    path = str(tmp_path / "absent")
    user_setting_dict["image_color_labels"] = {path: "red"}
    model = ImageListModel([path])
    try:
        name = model.index(0, model.COL_NAME)
        words = {"tile_missing": "Gone", "missing_relocate_hint": "Locate"}
        monkeypatch.setattr(language_wrapper, "language_word_dict", words)
        assert name.data() == "absent  [Gone]"
        assert name.data(_ROLE.ToolTipRole) == "Locate"
        assert model.index(0, model.COL_LABEL).data(_ROLE.BackgroundRole) == QColor(90, 36, 36, 140)
        words.update(tile_missing="Missing", missing_relocate_hint="Find file")
        assert name.data() == "absent  [Missing]"
        assert name.data(_ROLE.ToolTipRole) == "Find file"
        assert model.index(0, model.COL_TYPE).data() == ""
        Path(path).touch()
        model.refetch([path])
        assert name.data() == "absent"
        assert name.data(_ROLE.ToolTipRole) == path
    finally:
        model.deleteLater()


@pytest.mark.parametrize("column", _METADATA)
def test_busy_sort_suppresses_only_its_own_metadata_request(gallery, column):
    model, paths, jobs = gallery
    model.sort(column)
    assert len(jobs) == 1
    assert model.index(0, column).data() == ""
    assert len(jobs) == 1
    other = model.COL_SIZE if column == model.COL_RES else model.COL_RES
    assert model.index(1, other).data() == ""
    assert len(jobs) == 2
    assert jobs[-1].path == paths[1] and not jobs[-1].presence_only
