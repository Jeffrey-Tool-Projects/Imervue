"""A readable photo can have timestamps outside the platform's local calendar."""
from __future__ import annotations

import math
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt

from Imervue.gpu_image_view.tile_badges import mtime_date_label
from Imervue.gui import timeline_view
from Imervue.gui.advanced_filter_dialog import FilterCriteria, matches
from Imervue.gui.exif_sidebar import ExifSidebar
from Imervue.gui.image_list_model import ImageListModel
from Imervue.image import info
from Imervue.image.browser_state_index import ImageMetadataIndex
from Imervue.library import calendar_index, date_import, metadata_export

_VALID = 1_700_000_000.123456
_OVERFLOW = 10**20


@pytest.fixture
def photo_stat(sample_png, monkeypatch):
    """Override just the synthetic PNG's times, counting reads of that file."""
    real_stat = os.stat
    original = real_stat(sample_png)
    read = Mock(return_value=SimpleNamespace(
        st_size=original.st_size, st_mode=original.st_mode, st_ctime=_VALID,
        st_mtime=_OVERFLOW, st_mtime_ns=_OVERFLOW * 10**9,
    ))

    def stat(path, *args, **kwargs):
        if str(path) == sample_png:
            return read()
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    return read


class _RejectedTime:
    def __index__(self):
        raise OSError("platform rejected timestamp")


@pytest.mark.parametrize("stamp", [_OVERFLOW, math.nan, _RejectedTime()])
def test_unknown_date_keeps_cached_file_and_dimensions(sample_png, photo_stat, stamp):
    stat = photo_stat.return_value
    stat.st_mtime = stamp
    index = ImageMetadataIndex()
    meta = index.get_stat(sample_png)
    assert (meta.size, meta.mtime_ns, meta.mtime_date) == (stat.st_size, stat.st_mtime_ns, None)
    assert index.peek(sample_png) == index.get_stat(sample_png) == meta
    photo_stat.assert_called_once()
    assert index.read_stats([sample_png]) == [meta]
    full = index.get(sample_png)
    assert (full.width, full.height) == (64, 64)
    assert index.peek(sample_png) == full


def test_list_shows_unknown_time_without_refetch_and_sorts_by_timestamp(
        qapp, sample_png, sample_jpeg, photo_stat):
    index = ImageMetadataIndex()
    index.prime([sample_png, sample_jpeg])
    model = ImageListModel([sample_png, sample_jpeg], index)
    model._pool = Mock()
    try:
        assert model.data(model.index(0, model.COL_MTIME)) == "—"
        model.sort(model.COL_MTIME, Qt.SortOrder.AscendingOrder)
        assert model.path_at(1) == sample_png
        assert model.data(model.index(1, model.COL_MTIME)) == "—"
        model._pool.start.assert_not_called()
    finally:
        model.deleteLater()


def test_only_date_filters_exclude_unknown_time(sample_png, photo_stat):
    assert matches(sample_png, FilterCriteria(max_size_kb=100, orientation="square"))
    assert not matches(sample_png, FilterCriteria(after_date=datetime.min))
    assert not matches(sample_png, FilterCriteria(before_date=datetime.max))
    del photo_stat.return_value.st_mtime
    assert matches(sample_png, FilterCriteria(min_width=1))


def test_date_only_consumers_keep_the_day_before_midnight(sample_png, photo_stat):
    midnight = datetime(2023, 11, 12)
    photo_stat.return_value.st_mtime = math.nextafter(midnight.timestamp(), -math.inf)
    assert ImageMetadataIndex().get_stat(sample_png).mtime_date.isoformat() == "2023-11-11"
    assert mtime_date_label(sample_png) == "2023-11-11"


@pytest.mark.parametrize("invalid", ["st_mtime", "st_ctime"])
def test_info_keeps_other_time_and_details_from_one_stat(
        sample_png, photo_stat, invalid, monkeypatch):
    stat = photo_stat.return_value
    stat.st_mtime = _VALID
    setattr(stat, invalid, _OVERFLOW)
    valid = datetime.fromtimestamp(_VALID)
    expected = (valid, None) if invalid == "st_mtime" else (None, valid)
    path = Path(sample_png)
    assert info.get_file_times(path) == expected
    photo_stat.reset_mock()
    result = info.build_image_info(None, path)
    photo_stat.assert_called_once()
    assert (result["created_time"], result["modified_time"]) == expected
    assert result["width"] == 64 and result["file_size_mb"] > 0
    box = Mock()
    monkeypatch.setattr(info, "QMessageBox", box)
    info.show_image_info_dialog(None, result)
    text = box.information.call_args.args[2]
    assert str(valid) in text and "—" in text and "None" not in text


def test_sidebar_omits_unknown_time_and_reads_size_and_dates_once(sample_png, photo_stat):
    lines = ExifSidebar._file_stat_lines(Path(sample_png), {})
    photo_stat.assert_called_once()
    assert len(lines) == 2 and "MB" in lines[0]
    assert str(datetime.fromtimestamp(_VALID).replace(microsecond=0)) in lines[1]


def test_export_keeps_other_fields_on_overflow(sample_png, photo_stat):
    [record] = metadata_export.build_records([sample_png])
    assert record["size_bytes"] == photo_stat.return_value.st_size
    assert record["width"] == 64 and "modified" not in record


@pytest.mark.parametrize(("read", "fallback"), [
    (calendar_index.capture_datetime, calendar_index.UNKNOWN_DATETIME),
    (date_import.extract_capture_date, None),
    (timeline_view._extract_date, datetime.fromtimestamp(0)),
    (timeline_view._extract_date_fast, datetime.fromtimestamp(0)),
    (mtime_date_label, ""),
])
def test_overflow_uses_existing_fallback(sample_png, photo_stat, read, fallback):
    assert read(sample_png) == fallback
