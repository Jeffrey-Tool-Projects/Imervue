"""External renames must have unambiguous evidence before saved data follows."""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from Imervue.image.browser_state import ImageMeta, ImageMetadataIndex, detect_renamed_paths
from Imervue.image.browser_state_index import read_image_stat

_OLD = "Photo.JPG"
_NEW = "photo.jpg"
_ID = (0, 12345)


def _stat(file_id=_ID, *, size=40, ns=1234567890):
    result = SimpleNamespace(st_size=size, st_mtime=ns / 10**9, st_mtime_ns=ns)
    if file_id is not None:
        result.st_dev, result.st_ino = file_id
    return result


def _match(monkeypatch, old, new):
    """Use a single stat per path, including when each path occurs more than once."""
    reads = []
    stats = old | new

    def stat(path):
        reads.append(str(path))
        return stats[str(path)]

    def unexpected_read(*args, **kwargs):
        pytest.fail("A folder refresh must not read image data")

    index = ImageMetadataIndex()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", stat)
        patch.setattr("builtins.open", unexpected_read)
        patch.setattr(Image, "open", unexpected_read)
        index.prime(old)
        mapping = detect_renamed_paths(iter([*old, *old]), iter([*new, *new]), index)
    assert reads == [*old, *new]
    assert all(index.peek(path) is None for path in new)
    return mapping


@pytest.mark.parametrize(("before", "after", "match"), [
    (_ID, _ID, True),
    (_ID, (0, 23456), False),
    (_ID, (1, _ID[1]), False),
    (_ID, None, False),
    ((1, 0), _ID, False),
    ((1, 0), (1, 0), True),
    (None, None, True),
])
def test_case_only_rename_needs_consistent_identity(monkeypatch, before, after, match):
    result = _match(monkeypatch, {_OLD: _stat(before)}, {_NEW: _stat(after)})
    assert result == ({_OLD: _NEW} if match else {})


@pytest.mark.parametrize(("path", "new"), [
    (_NEW, _stat(size=41)), (_NEW, _stat(ns=1234567891)), ("photo.png", _stat()),
])
def test_equal_file_id_still_requires_matching_attributes(monkeypatch, path, new):
    assert _match(monkeypatch, {_OLD: _stat()}, {path: new}) == {}


@pytest.mark.parametrize(("old_count", "new_count"), [(1, 2), (2, 1), (2, 2)])
@pytest.mark.parametrize("file_id", [_ID, (7, 0), None])
def test_hard_links_and_missing_ids_do_not_break_ties(monkeypatch, old_count, new_count, file_id):
    old = {f"old{i}.jpg": _stat(file_id) for i in range(old_count)}
    new = {f"new{i}.jpg": _stat(file_id) for i in range(new_count)}
    assert _match(monkeypatch, old, new) == {}


@pytest.mark.parametrize(("extra_old", "extra_new"), [(True, False), (False, True), (True, True)])
def test_weak_match_requires_a_unique_signature_on_both_sides(monkeypatch, extra_old, extra_new):
    old, new = {_OLD: _stat(None)}, {_NEW: _stat(None)}
    if extra_old:
        old["a.jpg"] = _stat()
    if extra_new:
        new["b.jpg"] = _stat()
    assert _match(monkeypatch, old, new) == ({"a.jpg": "b.jpg"} if extra_old and extra_new else {})


def test_only_unique_ids_follow_a_batch_with_hard_links_and_replacements(monkeypatch):
    class CountedInode(int):
        comparisons = 0
        __hash__ = int.__hash__

        def __eq__(self, other):
            CountedInode.comparisons += 1
            return int.__eq__(self, other)

    old = {f"old{i}.jpg": _stat((2, CountedInode(i))) for i in range(1, 161)}
    new = {f"new{i}.jpg": _stat((2, 161 - i)) for i in range(1, 161)}
    old["alias.jpg"] = _stat((2, 2))
    new["new160.jpg"] = _stat((2, 777))
    mapping = _match(monkeypatch, old, new)
    assert list(mapping.items()) == [(f"old{161 - i}.jpg", f"new{i}.jpg") for i in range(1, 159)]
    assert CountedInode.comparisons < len(old) * 4


def test_observed_replacement_with_equal_size_and_time_invalidates_dimensions_and_hash(tmp_path):
    photo, incoming = tmp_path / "picture.bmp", tmp_path / "incoming.bmp"
    path = str(photo)
    for target, size in ((photo, (4, 8)), (incoming, (8, 4))):
        Image.new("RGB", size).save(target)
        os.utime(target, (1700000000, 1700000000))
    original = os.stat(photo)
    index = ImageMetadataIndex()
    previous = index.get(path)
    digest = index.sample_hash(path)
    index.observe_presence([read_image_stat(path)], snapshot={path: previous})
    assert index.peek(path) is previous
    incoming.replace(photo)
    current = read_image_stat(path)
    assert (current.size, current.mtime_ns) == (previous.size, previous.mtime_ns)
    index.observe_presence([current], snapshot={path: previous})
    if os.path.samestat(original, os.stat(photo)):
        # Without distinct IDs the cache needs a visible change in size or time.
        assert index.peek(path) is previous
        os.utime(photo, (1700000010, 1700000010))
        current = read_image_stat(path)
        index.observe_presence([current], snapshot={path: previous})
    assert index.peek(path) is current
    assert index.sample_hash(path) != digest
    assert (index.get(path).width, index.get(path).height) == (8, 4)


def test_legacy_positional_dimensions_stay_in_place():
    meta = ImageMeta(_NEW, _NEW, ".jpg", 40, 15, None, 8, 4)
    assert (meta.width, meta.height, meta.file_id) == (8, 4, None)
