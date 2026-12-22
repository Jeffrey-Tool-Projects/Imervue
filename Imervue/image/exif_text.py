"""EXIF values as people read them: ``1/250s``, ``f/8``, ``24mm``, not ``0.004`` or ``24.0``.

Shared by the viewer's info overlay, the Image Info panel and the Image Info
window, so one photo reads the same in all of them. Qt-free.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_FLASH_FIRED_BIT = 1
_DATE_AND_TIME = 19     # "2026:10:17 06:40:00"


def exif_number(value: Any) -> float | None:
    """An EXIF value (IFDRational, ``(num, den)`` or a number) as a float; None if it is none."""
    if value is None:
        return None
    try:
        if isinstance(value, tuple | list) and len(value) == 2:
            num, den = value
            return num / den if den else None
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def exposure_text(value: Any) -> str | None:
    """The exposure time: ``1/250s``, or ``2s`` from a second up."""
    seconds = exif_number(value)
    if seconds is None or seconds <= 0:
        return None
    if seconds >= 1:  # NOSONAR S2583 - FP: exif_number can return (0, 1), e.g. 1/200s
        return f"{seconds:g}s"
    return f"1/{round(1 / seconds)}s"


def aperture_text(value: Any) -> str | None:
    """The f-number: ``f/8``."""
    number = exif_number(value)
    return f"f/{round(number, 1):g}" if number and number > 0 else None


def focal_text(value: Any) -> str | None:
    """The focal length in whole millimetres: ``24mm``."""
    length = exif_number(value)
    return f"{round(length)}mm" if length and length > 0 else None


def iso_text(value: Any) -> str | None:
    """The sensitivity: ``100``; some cameras write several values, the first counts."""
    if isinstance(value, tuple | list) and value:
        value = value[0]
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return None


def bias_text(value: Any) -> str | None:
    """The exposure compensation with its sign: ``+0.3``, ``-1``, ``0``."""
    steps = exif_number(value)
    if steps is None:
        return None
    steps = round(steps, 1)
    return f"{steps:+g}" if steps else "0"


def moment_text(value: Any) -> str | None:
    """A date and time with dashes in the date: ``2026-10-17 06:40:00``."""
    text = str(value).strip()
    if len(text) < _DATE_AND_TIME or text[4] != ":" or text[7] != ":":
        return None
    return f"{text[:4]}-{text[5:7]}-{text[8:]}"


def _white_balance(value: Any, words: Mapping[str, str]) -> str | None:
    known = {0: ("exif_wb_auto", "Auto"), 1: ("exif_wb_manual", "Manual")}
    return words.get(*known[value]) if isinstance(value, int) and value in known else None


def _flash(value: Any, words: Mapping[str, str]) -> str | None:
    if not isinstance(value, int):
        return None
    if value & _FLASH_FIRED_BIT:
        return words.get("exif_flash_fired", "Fired")
    return words.get("exif_flash_off", "Did not fire")


_PLAIN = {
    "ExposureTime": exposure_text, "FNumber": aperture_text, "FocalLength": focal_text,
    "ISOSpeedRatings": iso_text, "ExposureBiasValue": bias_text,
    "DateTimeOriginal": moment_text,
}
_WORDED = {"WhiteBalance": _white_balance, "Flash": _flash}


def field_text(name: str, value: Any, words: Mapping[str, str]) -> str:
    """The EXIF field *name* for a person; *words* is the interface's dictionary.

    A value that can't be read that way is given as it stands, so nothing the
    file says is hidden.
    """
    if name in _WORDED:
        text = _WORDED[name](value, words)
    elif name in _PLAIN:
        text = _PLAIN[name](value)
    else:
        text = None
    return str(value).strip() if text is None else text
