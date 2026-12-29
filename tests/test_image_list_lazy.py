"""Bound file probes and row lookups when opening and scrolling a large image list."""
from __future__ import annotations

from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from PIL import Image, ImageOps
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QImage
from shiboken6 import isValid

from Imervue.gui.image_list_view import ImageListModel, _MAX_THUMB_RETRIES, _ThumbWorker
from Imervue.image import dimensions
from Imervue.image.browser_state_index import ImageMetadataIndex

_ROLE = Qt.ItemDataRole
_ASC = Qt.SortOrder.AscendingOrder


@pytest.fixture
def gallery(qapp, tmp_path, monkeypatch):
    probes, jobs = [], []
    exists = Path.exists

    def probe(path):
        if path.parent == tmp_path:
            probes.append(path)
        return exists(path)

    monkeypatch.setattr(Path, "exists", probe)
    model = ImageListModel()
    model._pool = SimpleNamespace(start=jobs.append)
    try:
        yield model, probes, jobs
    finally:
        if isValid(model):
            model.deleteLater()


def test_open_reset_and_sort_do_not_probe_unseen_files(gallery, tmp_path):
    model, probes, jobs = gallery
    paths = [str(tmp_path / f"img{i}.png") for i in range(2000)]
    initial = ImageListModel(paths)
    try:
        assert initial.rowCount() == len(paths)
        assert not probes
    finally:
        initial.deleteLater()
    model.set_paths(paths)
    model.sort(model.COL_NAME, _ASC)
    end = model.rowCount() - 1
    assert model.data(model.index(end, model.COL_TYPE)) == "PNG"
    assert model.data(model.index(end, 0), _ROLE.UserRole) == paths[-1]
    assert model.path_at(end) == paths[-1]
    assert not probes and not jobs


@pytest.mark.parametrize("first", ["name", "tooltip", "background", "missing"])
def test_first_missing_query_checks_only_that_row_then_reuses_the_answer(gallery, tmp_path, first):
    model, probes, jobs = gallery
    gone = tmp_path / "gone.png"
    model.set_paths([str(tmp_path / "other.png"), str(gone)])
    name = model.index(1, model.COL_NAME)
    checks = {
        "name": lambda: "Missing" in model.data(name),
        "tooltip": lambda: model.data(name, _ROLE.ToolTipRole) != str(gone),
        "background": lambda: model.data(name, _ROLE.BackgroundRole) is not None,
        "missing": lambda: model.is_missing_at(1),
    }
    assert checks[first]()
    assert probes == [gone]
    assert all(check() for check in checks.values())
    assert not model.is_missing_at(-1) and not model.is_missing_at(model.rowCount())
    assert probes == [gone] and not jobs
    gone.touch()
    model.refetch([str(gone)])
    assert model.data(name) == gone.name
    assert model.data(name, _ROLE.ToolTipRole) == str(gone)
    assert not model.is_missing_at(1)
    assert probes == [gone, gone] and not jobs


def test_primed_stats_supply_size_and_presence_without_a_second_probe(gallery, tmp_path):
    model, probes, jobs = gallery
    path = tmp_path / "primed.png"
    path.write_bytes(b"cached")
    index = ImageMetadataIndex()
    index.prime([str(path)])
    model.set_paths([str(path)], metadata_index=index)
    assert model._rows[0].size_kb == len(b"cached") / 1024
    assert model.data(model.index(0, model.COL_NAME)) == path.name
    assert not model.is_missing_at(0)
    assert not probes and not jobs
    path.rename(tmp_path / "away.png")
    model.refetch([str(path)])
    assert model.is_missing_at(0) and probes == [path]


@pytest.mark.parametrize("kind", ["missing", "corrupt", "valid"])
def test_worker_result_distinguishes_missing_from_unreadable_without_gui_probe(gallery, tmp_path, kind):
    model, probes, jobs = gallery
    path = tmp_path / "photo.png"
    if kind == "valid":
        Image.new("RGB", (10, 8)).save(path)
    elif kind == "corrupt":
        path.write_bytes(b"broken")
    model.set_paths([str(path)])
    probes.clear()
    model.data(model.index(0, model.COL_THUMB), _ROLE.DecorationRole)
    attempts = 1 if kind == "valid" else _MAX_THUMB_RETRIES + 1
    for _ in range(attempts):
        jobs.pop().run()  # The model's pool queues each runnable without starting it.
    assert not jobs and model._rows[0].fetched
    assert model.is_missing_at(0) == (kind == "missing")
    assert ("Missing" in model.data(model.index(0, model.COL_NAME))) == (kind == "missing")
    assert not probes


@pytest.mark.parametrize("outcome", ["success", "missing", "unexpected"])
def test_worker_defers_signal_disposal_on_every_exit(qapp, tmp_path, monkeypatch, outcome):
    path = tmp_path / "worker.png"
    if outcome != "missing":
        Image.new("RGB", (3, 4)).save(path)
    if outcome == "unexpected":
        monkeypatch.setattr(Image, "open", Mock(side_effect=RuntimeError("decoder bug")))
    worker = _ThumbWorker(str(path))
    signals = worker.signals
    delivered = []
    signals.done.connect(lambda *args: delivered.append(args[-1]))

    worker.run()  # No pool owns this runnable.

    assert delivered == [outcome == "success"]
    assert isValid(signals)
    qapp.sendPostedEvents(signals, QEvent.Type.DeferredDelete)
    assert not isValid(signals)


def _read_thumbnail_once(path):
    worker = _ThumbWorker(str(path))
    delivered = []
    worker.signals.done.connect(lambda *args: delivered.append(args))
    with patch.object(Image, "open", wraps=Image.open) as opened:
        worker.run()  # No pool owns this runnable.
    ((name, image, w, h, _, _, ok),) = delivered
    assert ok and name == str(path)
    assert opened.call_count == 1
    return image, (w, h)


@pytest.mark.parametrize("orientation", [None, *range(1, 9)])
def test_thumbnail_and_upright_source_size_share_one_read(qapp, tmp_path, orientation):
    path = tmp_path / "photo.png"
    source = Image.new("RGB", (160, 80), "white")
    source.paste("red", (0, 0, 40, 20))
    if orientation is None:
        source.save(path)
    else:
        source.getexif()[0x0112] = orientation
        source.save(path, exif=source.getexif())

    image, size = _read_thumbnail_once(path)

    assert size == ImageOps.exif_transpose(source).size
    source.thumbnail((48, 48), Image.Resampling.LANCZOS)
    expected = ImageOps.exif_transpose(source).convert("RGBA")
    assert (image.width(), image.height()) == expected.size
    assert bytes(image.constBits()) == expected.tobytes()


@pytest.mark.parametrize(("developed", "expected"), [((6000, 4000), (6000, 4000)), (None, (160, 80))])
def test_raw_thumbnail_size(qapp, tmp_path, monkeypatch, developed, expected):
    path = tmp_path / "photo.CR2"
    preview = Image.new("RGB", (160, 80))
    preview.getexif()[0x0112] = 6
    preview.save(path, format="JPEG", exif=preview.getexif())
    monkeypatch.setattr(dimensions, "raw_dimensions", lambda _path: developed)

    image, size = _read_thumbnail_once(path)

    assert size == expected  # Raw preview dimensions are the fallback, even on a rotated thumbnail.
    assert (image.width(), image.height()) == (24, 48)


def test_queued_result_ignores_deleted_model_with_live_wrapper(gallery, qapp):
    model, _, jobs = gallery
    path = "queued.png"
    model.set_paths([path])
    received = model._on_fetched = Mock()
    model.data(model.index(0, model.COL_THUMB), _ROLE.DecorationRole)
    request = model._reads[path]
    released = []
    request.destroyed.connect(lambda *_: released.append(True))
    sender = Thread(target=jobs[0].signals.done.emit, args=(path, QImage(), 4, 8, 1., 1., True))
    sender.start()
    try:
        model.deleteLater()
    finally:
        sender.join()
    received.assert_not_called()
    qapp.sendPostedEvents(model, QEvent.Type.DeferredDelete)
    assert not isValid(model)
    assert not model._reads
    qapp.sendPostedEvents(request, QEvent.Type.MetaCall)
    received.assert_not_called()
    del request
    assert released == [True]


class _CountedRows(list):
    """Count iterator visits without relying on wall time or machine speed."""

    visits = 0

    def __iter__(self):
        for row in super().__iter__():
            self.visits += 1
            yield row


@pytest.mark.parametrize("column", [ImageListModel.COL_THUMB, ImageListModel.COL_RES,
                                    ImageListModel.COL_SIZE, ImageListModel.COL_MTIME])
def test_late_rows_are_requested_retried_and_delivered_without_scanning(gallery, column):
    model, _, jobs = gallery
    model.set_paths([f"{i}.png" for i in range(4096)])
    rows = model._rows = _CountedRows(model._rows)
    role = _ROLE.DecorationRole if column == model.COL_THUMB else _ROLE.DisplayRole
    for i in range(len(rows) - 24, len(rows)):
        model.data(model.index(i, column), role)
    assert len(jobs) == 24
    jobs[0].signals.done.emit(jobs[0].path, QImage(), 0, 0, 0., 0., False)
    assert len(jobs) == 25
    for job in reversed(jobs[1:]):
        job.signals.done.emit(job.path, QImage(), 64, 48, 1., 1., True)
    assert not model._in_flight
    assert all(row.width == 64 and row.fetched for row in rows[-24:])
    assert not rows[0].fetched
    assert rows.visits == 0
    assert not model.persistentIndexList()


def test_read_follows_second_occurrence_through_inserts_sort_and_bulk_delete(gallery):
    model, _, jobs = gallery
    duplicate = "photo.png"
    paths = [f"{i}.png" for i in range(50)]
    model.set_paths([duplicate, *paths, duplicate])
    first, second = model._rows[0], model._rows[-1]
    model.data(model.index(len(paths) + 1, model.COL_SIZE))
    model.sync_paths(["new.png", duplicate, *paths, duplicate], None, -1, _ASC)
    model.sync_paths([duplicate, "b.png", *paths, "a.png", duplicate], None, -1, _ASC)
    model.sort(model.COL_NAME, Qt.SortOrder.DescendingOrder)
    model.remove_paths(paths[::2])
    changes = []
    model.dataChanged.connect(lambda a, b, _: changes.append((a.row(), b.row())))
    jobs[0].signals.done.emit(duplicate, QImage(), 72, 40, 1., 1., True)
    assert not first.fetched and second.width == 72
    expected = next(i for i, row in enumerate(model._rows) if row is second)
    assert changes == [(expected, expected)]


def test_rapid_resets_discard_all_queued_results_except_the_live_request(gallery, pump_until):
    model, _, jobs = gallery
    path = "same.png"
    changes = []
    model.dataChanged.connect(lambda a, *_: changes.append(model._rows[a.row()].width))
    for width in range(1, 13):
        model.set_paths([path])
        model.data(model.index(0, model.COL_THUMB), _ROLE.DecorationRole)
        job = jobs.pop()
        sender = Thread(target=job.signals.done.emit, args=(path, QImage(), width, 8, 1., 1., True))
        sender.start()
        try:
            assert not changes
        finally:
            sender.join()

    assert pump_until(lambda: not model._in_flight)
    assert changes == [12] and not model.persistentIndexList()
