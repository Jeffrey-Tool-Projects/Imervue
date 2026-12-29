"""Deletion work should follow the changed rows while preserving folder and wall order."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gpu_image_view.actions.delete import delete_image_rows, undo_delete
from Imervue.gpu_image_view.actions.restore import remember_positions
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue


class _MeasuredList(list):
    """Count Python traversals and native searches separately."""

    traversals = searches = slices = 0

    def __getitem__(self, key):
        if isinstance(key, slice):
            self.slices += 1
        return super().__getitem__(key)

    def __iter__(self):
        self.traversals += 1
        return super().__iter__()

    def index(self, *args):
        self.searches += 1
        return super().index(*args)


@pytest.fixture(autouse=True)
def _no_file_reads(monkeypatch):
    monkeypatch.setattr("Imervue.gpu_image_view.actions.delete_observation.observe_delete",
                        lambda *_: None)


def _viewer(paths, *, step=1):
    images = _MeasuredList(paths[::step])
    queue = ThumbnailQueue(images, 1, limit=2)
    images.traversals = 0
    return SimpleNamespace(model=SimpleNamespace(images=images), _tile_queue=queue,
                           _unfiltered_images=_MeasuredList(paths), undo_stack=[],
                           current_index=0, tile_grid_mode=True, update=lambda: None)


def _drop(view, *indices):
    return delete_image_rows(view, list(indices), lambda *_: None, from_tiles=True)


def _check_positions(view):
    queue = view._tile_queue
    assert queue.images is view.model.images
    expected = {}
    for i, path in enumerate(queue.images):
        expected.setdefault(path, i)
    assert queue.positions == expected
    assert dict(queue.positions) == expected
    assert list(queue.positions) == list(expected)
    assert all(queue.contains(queue.images, path) for path in expected)


@pytest.mark.parametrize("step", [1, 3])
def test_repeated_single_deletes_avoid_full_python_traversals(step):
    paths = [f"album/{i}.png" for i in range(100_000)]
    view = _viewer(paths, step=step)
    images, full = view.model.images, view._unfiltered_images
    positions = view._tile_queue.positions
    for index in (19_000, 0, 14_000, 14_000, 8, 29_000):
        target = images[index]
        action = _drop(view, index)
        assert action["folder_positions"] == {target: paths.index(target)}
        assert view._tile_queue.positions[images[index]] == index
    assert images.traversals == full.traversals == 0
    assert full.searches <= (6 if step > 1 else 0)
    assert view._tile_queue.positions is positions


def test_deleted_offsets_follow_first_middle_last_and_random_rows_then_append_and_undo(
        sample_grayscale_array):
    paths = [f"album/{i}.png" for i in range(96)]
    view = _viewer(paths)
    for turn, value in enumerate(sample_grayscale_array.flat[:80]):
        images = view.model.images
        index = (0, len(images) // 2, len(images) - 1, int(value) % len(images))[turn % 4]
        path = images[index]
        action = _drop(view, index)
        assert action["folder_positions"] == {path: paths.index(path)}
        assert path not in view._tile_queue.positions
        _check_positions(view)
    appended = ["album/extra.png", "album/last.png"]
    view.model.images.extend(appended)
    view._unfiltered_images.extend(appended)
    view._tile_queue.sync(view.model.images)
    _check_positions(view)
    while view.undo_stack:
        undo_delete(view)
        _check_positions(view)
    assert view.model.images == paths + appended


def test_delete_restarts_backfill_without_cancelling_started_jobs():
    view = _viewer(list("abcdef"))
    queue = view._tile_queue
    worker = object()
    queue.started("b", worker)
    queue.request("c")
    queue.request("e", filmstrip=True)
    queue.requested.update("bce")
    assert queue._backfill({}, {}, set()) == ["a", "c"]
    _drop(view, 2)
    assert queue.active == {"b": worker}
    assert queue.requested == {"b", "e"}
    assert queue.urgent == {"e": "filmstrip"}
    assert queue._background_cursor == 0 and not queue._background
    assert queue._backfill({}, {}, set()) == ["a", "d"]
    _check_positions(view)


@pytest.mark.parametrize("change", ["replace", "shorter", "rename", "reverse", "duplicate", "batch"])
def test_incompatible_bindings_and_batches_rebuild_exact_positions(change):
    view = _viewer(list("abcdefg"))
    images = view.model.images
    if change == "replace":
        view.model.images = list("xyzdopq")
    elif change == "shorter":
        images.pop()
    elif change == "rename":
        images[3] = "new"
    elif change == "reverse":
        images.reverse()  # d still occupies the middle slot.
    elif change == "duplicate":
        view = _viewer(list("abadaca"))
    if change == "batch":
        _drop(view, 1, 3, 5)
    else:
        _drop(view, 3)
    _check_positions(view)


def test_legacy_rename_reorder_and_duplicate_append_after_single_deletes():
    view = _viewer(list("abcdefg"))
    images, queue = view.model.images, view._tile_queue
    _drop(view, 1)
    _drop(view, 3)
    images.extend(["b", "g", "tail"])
    queue.sync(images)
    _check_positions(view)
    images[2] = "renamed"
    assert queue.contains(images, "renamed")
    assert not queue.contains(images, "d")
    images.reverse()
    assert queue.contains(images, "a")
    _check_positions(view)


def test_pending_append_and_batch_deletion_do_not_mask_a_same_length_change():
    view = _viewer(list("abcdef"))
    view.model.images.extend(["g", "h"])
    _drop(view, 1, 3)
    _check_positions(view)


@pytest.mark.parametrize("compact", [False, True])
def test_direct_lookup_repairs_a_reorder_away_from_the_deleted_slot(monkeypatch, compact):
    if compact:
        monkeypatch.setattr("Imervue.gpu_image_view.thumbnail_positions._MAX_GAPS", 1)
    view = _viewer(list("abcdefgh"))
    images, positions = view.model.images, view._tile_queue.positions
    images[1], images[2] = images[2], images[1]
    _drop(view, 5)
    assert positions["b"] == 2
    assert positions["c"] == 1
    assert images.traversals == 1 and not images.slices
    _check_positions(view)


def test_append_binds_the_new_list_and_normal_lookups_never_copy_it():
    view = _viewer(list("abcdefgh"))
    queue = view._tile_queue
    _drop(view, 5)
    positions = queue.positions
    appended = view.model.images = _MeasuredList("abcdeghij")
    queue.sync(appended)
    assert positions is queue.positions
    assert not appended.slices
    appended.traversals = 0
    assert all(positions[path] == i for i, path in enumerate(positions))
    assert not appended.traversals
    appended[1], appended[2] = appended[2], appended[1]
    assert positions["b"] == 2
    _check_positions(view)


def test_gap_storage_stays_bounded_as_deleted_rows_are_replaced(monkeypatch):
    monkeypatch.setattr("Imervue.gpu_image_view.thumbnail_positions._MAX_GAPS", 4)
    view = _viewer(list("abcdefghijk"))
    images, queue = view.model.images, view._tile_queue
    for i in range(18):
        _drop(view, (i * 7) % len(images))
        assert len(queue.positions._gaps) < 4
        appended = f"added{i}"
        images.append(appended)
        view._unfiltered_images.append(appended)
        queue.sync(images)
        _check_positions(view)


def _action(paths, indices):
    return {"mode": "delete", "deleted_paths": paths, "indices": indices}


@pytest.mark.parametrize("batch", [False, True])
def test_partial_rescan_only_offsets_missing_earlier_rows_in_the_same_folder(batch):
    previous = {"one/a": 0, "one/e": 4, "other/a": 0}
    view = _viewer(["one/b", "one/c", "one/e", "one/f"])
    earlier = _action(list(previous), [0, 1, 2])
    earlier["folder_positions"] = previous
    view.undo_stack.append(earlier)
    action = _action(["one/c", "one/f"], [0, 1]) if batch else _action(["one/c"], [0])
    remember_positions(view, action)
    assert action["folder_positions"] == ({"one/c": 2, "one/f": 4} if batch else {"one/c": 2})


def test_duplicate_folder_position_after_an_earlier_delete_uses_the_first_occurrence():
    view = _viewer(["a", "b", "a", "c"])
    _drop(view, 1)
    repeated = _drop(view, 1)
    assert repeated["folder_positions"] == {"a": 0}
    _check_positions(view)


def test_filtered_path_missing_from_folder_does_not_invent_a_rank():
    view = _viewer(list("abcd"))
    _drop(view, 1)
    action = _action(["gone"], [1])
    remember_positions(view, action)
    assert "folder_positions" not in action
