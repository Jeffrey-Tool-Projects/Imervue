"""The very next filter and similarity lookup must use the file now on disk."""
import os
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtCore import QCoreApplication, QEvent, QMutex, QObject, QThreadPool
from shiboken6 import isValid

from Imervue.gpu_image_view import tile_loader, tile_loader_offline
from Imervue.gpu_image_view.shown_file_watch import ShownFileWatch
from Imervue.gpu_image_view.view_tile_grid import ViewTileGridMixin
from Imervue.gui import image_filter_presence, main_window_folders
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.image.browser_state import (
    ImageFilterSpec, ImageMetadataIndex, detect_renamed_paths, filter_paths,
)
from tests.test_tile_loader import _fake_view

_RECENT = ImageFilterSpec(date_from=date(2026, 1, 1))


def _write(path, *, new=False):
    Image.new("RGB", (23, 18) if new else (9, 6)).save(path)
    stamp = datetime(2026 if new else 2025, 5, 15, 12).timestamp()
    os.utime(path, (stamp, stamp))


class _Browser(QObject, MainWindowBrowseMixin, MainWindowFoldersMixin):
    _browse_mode = "grid"

    def __init__(self, paths):
        super().__init__()
        self._image_metadata_index = ImageMetadataIndex()
        self.batches = []
        self.image_list_view = SimpleNamespace(refetch=self.batches.append)
        self.viewer = view = _fake_view(paths)
        view.main_window = self
        view.reload_current_image_with_recipe = Mock()
        view.grid_mutex = QMutex()
        view._tile_load_total = len(paths)
        view.tile_grid_mode = False
        view.deep_zoom = None
        view.load_tile_grid_async = view.model.set_images
        self._current_filter_spec = ImageFilterSpec
        self._refresh_tag_filter_options = Mock()
        self._update_filter_results = Mock()


@pytest.fixture
def browser(tmp_path, qapp, monkeypatch, jobs):
    monkeypatch.setattr(tile_loader, "_retry_thumbnail", Mock())
    paths = [str(tmp_path / name) for name in ("photo.png", "kept.png")]
    for path in paths:
        _write(path)
    window = _Browser(paths)
    try:
        yield window, window._image_metadata_index, *paths
    finally:
        if isValid(window):
            window.deleteLater()


@pytest.mark.parametrize("source", ["sweep", "shown", "loaded", "wall", "strip", "iterator"])
def test_known_change_invalidates_only_the_affected_photo_before_the_next_filter(
        browser, source, monkeypatch):
    window, index, path, kept = browser
    view = window.viewer
    stable = index.get(kept)
    assert index.get(path).width == 9
    old_hash = index.sample_hash(path)
    _write(path, new=True)
    view._tile_requests = {path: SimpleNamespace(source_signature=tile_loader.file_signature(path))}
    with monkeypatch.context() as patch:
        patch.setattr(index, "_read", Mock(side_effect=AssertionError("synchronous read")))
        if source == "sweep":
            tile_loader.on_offline_scan_finished(view, set(), 1, {path})
        elif source == "shown":
            ViewTileGridMixin._reload_rewritten_image(view, path)
        elif source == "iterator":
            window.refetch_list_rows(iter([path, path]))
        else:
            view.offline_paths.add(path)
            if source == "loaded":
                view.tile_errors[path] = "busy"
                tile_loader_offline.recover_loaded_image(view, path)
            elif source == "wall":
                tile_loader.on_thumbnail_loaded(view, object(), path, 1)
            else:
                tile_loader.on_filmstrip_thumbnail_loaded(view, object(), path, 1)
    assert filter_paths([path, kept], _RECENT, index) == [path]
    assert index.get(path).width == 23
    assert index.sample_hash(path) != old_hash
    assert index.peek(kept) is stable
    assert window.batches == [{path}]


@pytest.mark.parametrize("generation", [0, 1])
def test_stale_or_ordinary_thumbnail_does_not_retire_metadata(browser, generation):
    window, index, path, _ = browser
    view = window.viewer
    cached = index.get(path)
    if generation == 0:
        view.offline_paths.add(path)
    view._tile_requests = {path: SimpleNamespace(source_signature=None)}
    tile_loader.on_thumbnail_loaded(view, object(), path, generation)
    assert index.peek(path) is cached
    assert window.batches == []


def test_offline_batch_keeps_rename_evidence_and_invalidates_recovered_hash_only_path(
        browser, monkeypatch):
    window, index, old, back = browser
    view = window.viewer
    previous = index.get_stat(old)
    digest = index.sample_hash(back)
    moved = str(Path(old).rename(Path(old).with_name("moved.png")))
    view.offline_paths.add(back)
    _write(back, new=True)
    tile_loader.on_offline_scan_finished(view, {old}, 1, {old})
    assert window.batches == [{old, back}]
    assert index.previous_stat(old) is previous
    assert index.sample_hash(back) != digest
    follow = Mock()
    monkeypatch.setattr(main_window_folders, "follow_saved_data", follow)
    window._prime_metadata = Mock()
    window._apply_refreshed_image_list([moved, back])
    follow.assert_called_once_with({old: moved}, keep_existing=True)


@pytest.mark.parametrize("hash_only", [False, True])
def test_removed_photo_does_not_pass_metadata_to_a_later_file_with_the_same_name(
        browser, hash_only):
    window, index, path, kept = browser
    window._prime_metadata = Mock()
    if not hash_only:
        index.get(path)
    digest = index.sample_hash(path)
    Path(path).unlink()
    window._apply_refreshed_image_list([kept])
    _write(path, new=True)
    window._current_filter_spec = lambda: _RECENT
    window._apply_refreshed_image_list([path, kept])
    assert window.viewer.model.images == [path]
    assert index.sample_hash(path) != digest


@pytest.fixture
def jobs(qapp, monkeypatch, pump_until):
    """Finish a real worker, leaving its result queued for the GUI to collect."""
    pool = QThreadPool()
    queue = []
    fake = SimpleNamespace(globalInstance=lambda: SimpleNamespace(start=queue.append))
    for module in (main_window_folders, image_filter_presence):
        monkeypatch.setattr(module, "QThreadPool", fake)

    def run():
        if not queue:
            assert pump_until(lambda: bool(queue))
        pool.start(queue.pop(0))
        assert pool.waitForDone(5000)

    try:
        yield run
    finally:
        assert pool.waitForDone(5000)
        pool.deleteLater()


@pytest.mark.parametrize("source", ["prime", "presence"])
@pytest.mark.parametrize("change", ["discard", "move", "refresh", "newer_read"])
def test_queued_observation_cannot_resurrect_an_uncached_path(
        browser, jobs, pump_until, source, change):
    window, index, path, kept = browser
    scan = image_filter_presence.MissingScan(window)
    if source == "prime":
        window._prime_metadata([path, kept])
    else:
        scan.request([path, kept], index)
    jobs()
    _write(path, new=True)
    if change == "discard":
        index.discard(path)
    elif change == "move":
        index.move(path, str(Path(path).with_name("other.png")))
    elif change == "refresh":
        window.refetch_list_rows({path})
    else:
        index.get(path)
    assert pump_until(lambda: index.previous_stat(kept) is not None)
    current = index.previous_stat(path)
    if change == "newer_read":
        assert current.width == 23
    else:
        assert current is None
    assert filter_paths([path, kept], _RECENT, index) == [path]


def test_only_the_newest_prime_can_fill_overlapping_paths(browser, jobs, pump_until):
    window, index, path, kept = browser
    window._prime_metadata([path, kept])
    jobs()
    _write(path, new=True)
    window._prime_metadata([path])
    jobs()
    assert pump_until(lambda: index.peek(kept) is not None and index.peek(path) is not None)
    assert filter_paths([path, kept], _RECENT, index) == [path]


def test_queued_prime_cannot_fill_a_replacement_index(browser, jobs, pump_until):
    window, first, path, kept = browser
    window._prime_metadata([path])
    jobs()
    window._image_metadata_index = second = ImageMetadataIndex()
    window._prime_metadata([kept])
    jobs()
    assert pump_until(lambda: second.peek(kept) is not None)
    assert first.peek(path) is second.peek(path) is None


@pytest.mark.parametrize("source", ["prime", "presence"])
def test_destroyed_browser_does_not_process_queued_work(browser, jobs, source):
    window, index, path, _ = browser
    if source == "prime":
        window._prime_metadata([path])
    else:
        image_filter_presence.MissingScan(window).request([path], index)
    jobs()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(window, QEvent.Type.DeferredDelete)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert index.previous_stat(path) is None


def test_shown_file_can_change_before_its_offline_issue_is_resolved(browser):
    window, index, path, _ = browser
    view = window.viewer
    previous = index.get(path)
    watch = ShownFileWatch(lambda p: p == path,
                           lambda p: ViewTileGridMixin._reload_rewritten_image(view, p), window)
    watch.follow(path)
    Path(path).unlink()
    tile_loader.on_offline_scan_finished(view, {path}, 1)
    assert index.previous_stat(path) is previous
    _write(path, new=True)
    watch._tick()
    watch._tick()
    watch.follow(None)
    view.reload_current_image_with_recipe.assert_called_once_with(path)
    assert path in view.offline_paths
    assert filter_paths([path], _RECENT, index) == [path]


def test_thumbnail_arriving_after_a_rename_preserves_only_the_file_identity(
        browser, jobs, pump_until):
    window, index, path, kept = browser
    view = window.viewer
    index.get(path)
    index.sample_hash(path)
    scan = image_filter_presence.MissingScan(window)
    scan.request([path, kept], index)
    jobs()
    view._tile_requests = {path: SimpleNamespace(source_signature=tile_loader.file_signature(path))}
    moved = str(Path(path).rename(Path(path).with_name("moved.png")))
    tile_loader.on_offline_scan_finished(view, {path}, 1)
    tile_loader.on_thumbnail_loaded(view, object(), path, 1)
    assert index.peek(path) is None and index.sample_hash(path) == ""
    jobs()
    assert pump_until(lambda: scan.is_idle)
    assert detect_renamed_paths([path], [moved], index) == {path: moved}


def test_prime_keeps_unchanged_neighbours_already_seen_by_the_missing_check(
        browser, jobs, pump_until):
    window, index, path, kept = browser
    scan = image_filter_presence.MissingScan(window)
    scan.request([path, kept], index)
    jobs()
    window._prime_metadata([path, kept])
    jobs()
    assert pump_until(lambda: scan.is_idle and index.peek(path) is not None
                      and index.peek(kept) is not None)


@pytest.mark.parametrize("cached", [True, False])
def test_recovery_rechecks_the_file_identity_before_a_later_rename(
        browser, jobs, pump_until, cached):
    window, index, path, kept = browser
    if cached:
        index.get_stat(path)
    else:
        scan = image_filter_presence.MissingScan(window)
        scan.request([path], index)
        jobs()
        assert pump_until(lambda: scan.is_idle)
    assert index.previous_stat(path) is not None
    stable = index.get(kept)
    parked = Path(path).rename(Path(path).with_name("parked.png"))
    tile_loader.on_offline_scan_finished(window.viewer, {path}, 1)
    _write(path, new=True)
    tile_loader.on_offline_scan_finished(window.viewer, set(), 1)
    image_filter_presence.MissingScan(window).request(
        [path] * (image_filter_presence.MISSING_CHECK_LIMIT + 1), index)
    assert index.previous_stat(path) is not None
    jobs()
    assert pump_until(lambda: index.previous_stat(path).mtime_date == date(2026, 5, 15))
    moved = str(Path(path).rename(Path(path).with_name("moved.png")))
    assert detect_renamed_paths([path], [str(parked), moved], index) == {path: moved}
    assert index.peek(kept) is stable


def test_resetting_the_badge_does_not_cancel_an_inflight_prime(browser, jobs, pump_until):
    window, index, path, _ = browser
    scan = image_filter_presence.MissingScan(window)
    scan.request([path], index)
    jobs()
    assert pump_until(lambda: scan.is_idle)
    assert index.previous_stat(path) is not None
    window._prime_metadata([path])
    jobs()
    scan.request([], index)
    assert index.previous_stat(path) is None
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert index.peek(path) is not None


def test_repeated_change_before_prime_delivery_still_learns_the_latest_identity(
        browser, jobs, pump_until):
    window, index, path, _ = browser
    index.get(path)
    window.refetch_list_rows({path})
    jobs()
    _write(path, new=True)
    window.refetch_list_rows({path})
    jobs()
    assert pump_until(lambda: index.previous_stat(path) is not None)
    assert index.previous_stat(path).mtime_date == date(2026, 5, 15)


def test_large_change_invalidates_every_version_but_primes_at_most_512(
        browser, jobs, monkeypatch):
    window, index, path, _ = browser
    original = index.get_stat(path)
    paths = [f"photo-{i}.png" for i in range(513)]
    index.absorb_stats(replace(original, path=p) for p in paths)
    read = Mock(return_value=[])
    monkeypatch.setattr(ImageMetadataIndex, "read_stats", read)
    window.refetch_list_rows(iter(paths))
    assert all(index.peek(p) is None for p in paths)
    assert not read.called
    jobs()
    assert len(read.call_args.args[0]) == 512
    assert window.batches == [set(paths)]


def test_large_recovery_keeps_known_identities_and_prioritises_a_rewrite(
        browser, jobs, monkeypatch, pump_until):
    window, index, path, _ = browser
    original = index.get_stat(path)
    photos = {f"p-{n}.png": replace(original, path=f"p-{n}.png", file_id=(3, n + 1))
              for n in range(1500)}
    index.absorb_stats(photos.values())
    read = Mock(side_effect=lambda paths: [photos[p] for p in paths])
    monkeypatch.setattr(ImageMetadataIndex, "read_stats", read)
    rewritten = next(reversed(photos))
    window.refetch_offline_rows({rewritten}, set(photos), set())
    assert index.previous_stat(rewritten) is None
    assert all(index.peek(p) is None for p in photos)
    jobs()
    assert len(read.call_args.args[0]) == 512
    assert read.call_args.args[0][0] == rewritten
    assert pump_until(lambda: index.peek(rewritten) is not None)
    assert all(index.previous_stat(p) == meta for p, meta in photos.items())
    image_filter_presence.MissingScan(window).request([], index)
    assert sum(index.previous_stat(p) is not None for p in photos) == 512


def test_burst_of_individual_recoveries_uses_one_follow_up_and_skips_a_later_removal(
        browser, jobs, monkeypatch, pump_until):
    window, index, path, _ = browser
    original = index.get_stat(path)
    photos = [f"p-{n}.png" for n in range(64)]
    index.absorb_stats(replace(original, path=p) for p in photos)
    read = Mock(side_effect=lambda paths: [replace(original, path=p) for p in paths])
    monkeypatch.setattr(ImageMetadataIndex, "read_stats", read)
    for photo in photos:
        window.refetch_offline_rows(set(), {photo}, set())
    index.discard(photos.pop())
    jobs()
    jobs()
    assert [p for call in read.call_args_list for p in call.args[0]] == photos
    assert pump_until(lambda: all(index.peek(p) is not None for p in photos))


def test_repeated_rewrite_gets_a_slot_even_when_recoveries_fill_the_follow_up(
        browser, jobs, monkeypatch, pump_until):
    window, index, path, _ = browser
    original = index.get_stat(path)
    recovered = {f"p-{i}.png" for i in range(512)}
    index.absorb_stats(replace(original, path=p) for p in recovered)
    read = Mock(side_effect=lambda paths: [replace(original, path=p) for p in paths])
    monkeypatch.setattr(ImageMetadataIndex, "read_stats", read)
    window.refetch_list_rows({path})
    window.refetch_offline_rows(set(), recovered, set())
    window.refetch_list_rows({path})
    jobs()
    jobs()
    assert len(read.call_args.args[0]) == 512
    assert path in read.call_args.args[0]
    assert pump_until(lambda: index.peek(path) is not None)
    assert all(index.previous_stat(p) is not None for p in recovered)


@pytest.mark.parametrize("failure", ["start", "read"])
def test_prime_can_retry_after_failure(browser, jobs, pump_until, monkeypatch, failure):
    window, index, path, _ = browser
    fail = Mock(side_effect=RuntimeError("pool stopped"))
    with monkeypatch.context() as patch:
        if failure == "start":
            patch.setattr(main_window_folders, "QThreadPool", SimpleNamespace(globalInstance=fail))
        else:
            patch.setattr(ImageMetadataIndex, "read_stats", fail)
        window._prime_metadata([path])
        if failure == "read":
            jobs()
        assert fail.called
    window._prime_metadata([path])
    jobs()
    assert pump_until(lambda: index.peek(path) is not None)
