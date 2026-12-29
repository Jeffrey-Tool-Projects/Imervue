"""File IDs are optional on some filesystems and stat providers."""
from types import SimpleNamespace

import pytest

from Imervue.image.file_stat import file_id_from_stat


@pytest.mark.parametrize(("fields", "expected"), [
    ({"st_dev": 0, "st_ino": 1}, (0, 1)),
    ({"st_dev": 42, "st_ino": 2**100}, (42, 2**100)),
    ({"st_dev": 42, "st_ino": 0}, None),
    ({"st_dev": None, "st_ino": 1}, None),
    ({"st_dev": 42, "st_ino": "1"}, None),
    ({"st_ino": 1}, None),
    ({"st_dev": 42}, None),
    ({}, None),
])
def test_file_id_requires_a_device_and_a_nonzero_inode(fields, expected):
    assert file_id_from_stat(SimpleNamespace(**fields)) == expected
