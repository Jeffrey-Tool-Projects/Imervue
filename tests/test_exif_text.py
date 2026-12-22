"""EXIF values are shown as a camera shows them, in every place that shows them."""
from __future__ import annotations

import pytest
from PIL.TiffImagePlugin import IFDRational

from Imervue.image.exif_text import exif_number, field_text

_GERMAN = {"exif_wb_auto": "Automatisch", "exif_flash_fired": "Ausgelöst"}


@pytest.mark.parametrize(("name", "value", "shown"), [
    ("ExposureTime", IFDRational(1, 250), "1/250s"),
    ("ExposureTime", (1, 60), "1/60s"),
    ("ExposureTime", 0.004, "1/250s"),
    ("ExposureTime", 1, "1s"),
    ("ExposureTime", IFDRational(5, 2), "2.5s"),
    ("FNumber", IFDRational(28, 10), "f/2.8"),
    ("FNumber", (8, 1), "f/8"),
    ("FNumber", 1.7999999, "f/1.8"),
    ("FocalLength", IFDRational(24), "24mm"),
    ("FocalLength", 23.6, "24mm"),
    ("ISOSpeedRatings", 400, "400"),
    ("ISOSpeedRatings", (200, 0), "200"),
    ("ExposureBiasValue", IFDRational(1, 3), "+0.3"),
    ("ExposureBiasValue", IFDRational(-1), "-1"),
    ("ExposureBiasValue", 0, "0"),
    ("DateTimeOriginal", "2026:10:17 06:40:00", "2026-10-17 06:40:00"),
    ("WhiteBalance", 0, "Auto"),
    ("WhiteBalance", 1, "Manual"),
    ("Flash", 0, "Did not fire"),
    ("Flash", 1, "Fired"),
    ("Flash", 16, "Did not fire"),
    ("Flash", 25, "Fired"),
    ("Model", "X-T5 ", "X-T5"),
])
def test_a_field_reads_like_on_the_camera(name, value, shown):
    assert field_text(name, value, {}) == shown


@pytest.mark.parametrize(("name", "value"), [
    ("ExposureTime", "fast"), ("ExposureTime", 0), ("ExposureTime", (1, 0)),
    ("FNumber", 0), ("FocalLength", "wide"), ("ISOSpeedRatings", "auto"),
    ("ExposureBiasValue", (1, 0)), ("DateTimeOriginal", "yesterday"),
    ("DateTimeOriginal", "2026-10-17 06:40:00"), ("WhiteBalance", 7),
    ("WhiteBalance", [0]), ("Flash", "yes"),
])
def test_a_value_that_makes_no_sense_is_shown_as_it_stands(name, value):
    assert field_text(name, value, {}) == str(value)


def test_words_come_from_the_interface_language():
    assert field_text("WhiteBalance", 0, _GERMAN) == "Automatisch"
    assert field_text("Flash", 1, _GERMAN) == "Ausgelöst"
    assert field_text("Flash", 0, _GERMAN) == "Did not fire"


def test_a_number_of_any_kind_is_read():
    assert exif_number((3, 2)) == pytest.approx(1.5)
    assert exif_number([3, 0]) is None
    assert exif_number(None) is None
    assert exif_number(IFDRational(1, 0)) != exif_number(1)
