"""How much room a disk has, and how sizes are written."""
from __future__ import annotations

import shutil

import pytest

from Imervue.system.disk_space import free_bytes, size_text


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        (0, "0 B"),
        (1023, "1023 B"),
        (1024, "1.0 KB"),
        (2048, "2.0 KB"),
        (5 * 1024**2, "5.0 MB"),
        (3 * 1024**3, "3.0 GB"),
        (5000 * 1024**3, "5000.0 GB"),
    ],
)
def test_size_text(size, expected):
    assert size_text(size) == expected


def test_the_free_space_is_that_of_the_folders_disk(tmp_path):
    assert free_bytes(tmp_path) == pytest.approx(shutil.disk_usage(tmp_path).free, rel=0.05)


def test_a_disk_that_cannot_be_asked_has_no_number(tmp_path):
    assert free_bytes(tmp_path / "missing" / "folder") is None
