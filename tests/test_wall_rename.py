"""The wall follows the folder's rename decision, including a rejected match."""
from __future__ import annotations

import os
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from Imervue.gpu_image_view import shown_file_watch, tile_loader, tile_textures
from Imervue.gpu_image_view.prefetch_scheduler import PrefetchScheduler
from Imervue.gpu_image_view.shown_file_watch import ShownFileWatch
from Imervue.gpu_image_view.view_state import save_view_state
from Imervue.gui import main_window_folders
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.image import browser_state_index, browser_state_renames
from Imervue.image.browser_state import ImageFilterSpec, ImageMetadataIndex
from tests.test_prefetch_scheduler import _FakeWorker as _PrefetchWorker
from tests.test_tile_loader import _FakeWorker, _fake_view
from tests.test_tile_loader_queue import _finish


class _Wall(MainWindowFoldersMixin, MainWindowFilterMixin):
    def __init__(self, paths, visible, query):
        self._image_metadata_index = ImageMetadataIndex()
        self._image_metadata_index.prime(paths)
        self.query = query
        self._prime_metadata = lambda _paths: None
        self.refresh_list_view = lambda: None
        self.viewer = view = _fake_view(visible, cache={p: i for i, p in enumerate(visible)})
        view.main_window = self
        view.tile_grid_mode = True
        view._unfiltered_images = paths
        view._current_path = lambda: view.model.images[view.current_index]
        view._view_memory = dict(view.tile_cache)
        view._filmstrip_thumb_cache = dict(view.tile_cache)
        view._tile_file_signatures = {p: tile_loader.file_signature(p) for p in visible}
        view.selected_tiles = set(visible)

    def _current_filter_spec(self):
        return ImageFilterSpec(filename=self.query)

    def zoom(self, index):
        view = self.viewer
        tile_loader._spawn_thumbnail_workers(view, view._load_generation)
        view.tile_grid_mode = False
        view.current_index = index
        view.deep_zoom = object()
        view._schedule_settle_refit = lambda: None


@pytest.fixture
def photos(tmp_path, monkeypatch):
    """Different files with indistinguishable size, date and extension."""
    monkeypatch.setattr(tile_loader, "LoadThumbnailWorker", _FakeWorker)
    monkeypatch.setattr(_FakeWorker, "created", [])
    monkeypatch.setattr(main_window_folders, "follow_saved_data", lambda *_a, **_kw: None)
    paths = [tmp_path / name for name in ("red.png", "red-blue.png", "blue.png")]
    for i, path in enumerate(paths):
        path.write_bytes(bytes([i]))
        os.utime(path, (1730000000, 1730000000))
    return list(map(str, paths))


def _file_ids(monkeypatch, ids):
    """Keep the real size and timestamps, even on a volume without stable inodes."""
    read = browser_state_index.read_image_stat

    def stat(path):
        return replace(read(path), file_id=ids.get(path))

    monkeypatch.setattr(browser_state_index, "read_image_stat", stat)
    monkeypatch.setattr(browser_state_renames, "read_image_stat", stat)


@pytest.mark.parametrize("warm", [True, False])
def test_filter_change_keeps_only_overlapping_previews_without_file_reads(
        photos, monkeypatch, warm):
    red, both, blue = photos
    window = _Wall(photos, [red, both], "blue")
    view = window.viewer
    if not warm:
        view._tile_file_signatures.clear()
    reads = []
    stat = os.stat

    def observe(path, *args, **kwargs):
        if str(path) in photos:
            reads.append(path)
        return stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", observe)
    window._apply_image_filter()
    assert view.model.images == [both, blue]
    assert view.tile_cache == view._filmstrip_thumb_cache == {both: 1}
    assert view.selected_tiles == {both}
    assert view._view_memory == {red: 0, both: 1}
    assert [job.path for job in view.thumbnail_pool.started] == [blue]
    assert reads == []


@pytest.mark.parametrize("missing_stat", [False, True])
def test_no_matching_file_identity_means_no_preview_or_selection_transfer(
        photos, missing_stat, monkeypatch):
    old, same, other = photos
    _file_ids(monkeypatch, {old: (1, 11), other: (1, 12)})
    window = _Wall([old, same], [old, same], "")
    view = window.viewer
    if missing_stat:
        window._image_metadata_index.discard(old)
    Path(old).unlink()
    window._apply_refreshed_image_list([same, other])
    assert view.tile_cache == {same: 1}
    assert view.selected_tiles == {same}
    assert other not in view._view_memory and other not in view._tile_file_signatures
    assert [job.path for job in view.thumbnail_pool.started] == [other]


@pytest.mark.parametrize("known_ids", [True, False])
def test_rename_and_reorder_follow_each_photo_including_its_signature(
        photos, monkeypatch, known_ids):
    old, same, last = photos
    first = str(Path(last).with_name("first.png"))
    final = str(Path(old).with_name("final.png"))
    ids = {old: (1, 11), final: (1, 11), last: (1, 12), first: (1, 12)}
    _file_ids(monkeypatch, ids if known_ids else {})
    window = _Wall(photos, photos, "")
    view = window.viewer
    view.current_index, view.focused_tile_index = 2, 0
    view.selected_tiles = {old}
    view._filmstrip_pending = {old}
    view._tile_file_signatures.pop(last)
    Path(last).rename(first)
    Path(old).rename(final)
    window._apply_refreshed_image_list([first, same, final])
    if not known_ids:
        assert view.tile_cache == {same: 1}
        assert not view.selected_tiles
        assert set(view._tile_file_signatures) == {same}
        return
    assert view.tile_cache == view._view_memory == {first: 2, same: 1, final: 0}
    assert view.selected_tiles == {final}
    assert set(view._tile_file_signatures) == {same, final}
    assert not view._filmstrip_pending
    assert (view.current_index, view.focused_tile_index) == (0, 2)
    assert not view.thumbnail_pool.started


@pytest.mark.parametrize("grid", [True, False])
def test_filtered_out_rename_releases_pixels_and_texture_but_remembers_zoom(
        photos, monkeypatch, grid):
    old, same, other = photos
    window = _Wall(photos, [old, same], "red")
    view = window.viewer
    if not grid:
        window.zoom(1)
    view.tile_textures = {old: 17, same: 18}
    view._tile_tex_sizes = {old: 20, same: 30}
    view._vram_usage = 50
    view._current_gl_context = nullcontext
    freed = []
    monkeypatch.setattr(tile_textures, "glDeleteTextures", freed.extend)
    hidden = str(Path(old).rename(Path(old).with_name("hidden.png")))
    window._apply_refreshed_image_list([same, hidden, other])
    assert view.tile_cache == view._filmstrip_thumb_cache == {same: 1}
    assert view.tile_textures == {same: 18} and freed == [17]
    assert view._tile_tex_sizes == {same: 30} and view._vram_usage == 30
    assert view.selected_tiles == set(view._tile_file_signatures) == {same}
    assert view._view_memory == {hidden: 0, same: 1}


def test_reorder_and_removed_current_preserve_image_or_nearest_position(photos):
    old, same, last = photos
    window = _Wall(photos, photos, "")
    view = window.viewer
    view.current_index, view.focused_tile_index = 0, 1
    window._apply_refreshed_image_list([last, old, same])
    assert (view.current_index, view.focused_tile_index) == (1, 2)
    window._apply_refreshed_image_list([same, last])
    assert (view.current_index, view.focused_tile_index) == (1, 0)
    window._apply_refreshed_image_list([same])
    assert view.current_index == 0


@pytest.mark.parametrize("name", ["red-again.png", "hidden-again.png"])
def test_unlisted_source_cannot_seed_a_new_row_or_block_a_filmstrip_request(photos, name):
    red, both, hidden = photos
    window = _Wall(photos, [red, both], "red")
    view = window.viewer
    view._filmstrip_pending.add(hidden)
    view.selected_tiles.add(hidden)
    view.tile_cache[hidden] = "old pixels"
    view._view_memory[hidden] = 5
    new = str(Path(hidden).rename(Path(hidden).with_name(name)))
    window._apply_refreshed_image_list([red, both, new])
    assert view.tile_cache == {red: 0, both: 1}
    assert view.selected_tiles == {red, both}
    assert view._view_memory == {red: 0, both: 1, new: 5}
    assert not view._filmstrip_pending
    if name.startswith("red"):
        assert [job.path for job in view.thumbnail_pool.started] == [new]
    else:
        assert not view.thumbnail_pool.started


@pytest.mark.parametrize("query", ["", "red", "blue"])
@pytest.mark.parametrize("return_to_wall", [True, False])
def test_reused_name_discards_the_previous_occupants_pixels_and_selection(
        photos, monkeypatch, query, return_to_wall):
    source, kept, target = photos
    window = _Wall(photos, photos, "")
    view = window.viewer
    window.zoom(1)
    view.selected_tiles = {target}
    view.tile_textures = {source: 11, target: 12, kept: 13}
    view._tile_tex_sizes = {source: 10, target: 20, kept: 30}
    view._vram_usage = 60
    view._current_gl_context = nullcontext
    freed = []
    monkeypatch.setattr(tile_textures, "glDeleteTextures", freed.extend)
    view._filmstrip_pending.add(target)
    view._tile_file_signatures.pop(source)
    Path(target).unlink()
    window._apply_refreshed_image_list([source, kept])
    window.query = query
    window._apply_image_filter()
    view.tile_grid_mode = return_to_wall
    Path(source).rename(target)
    window._apply_refreshed_image_list([target, kept])

    assert view._current_path() == kept
    assert not view.selected_tiles and not view._filmstrip_pending
    assert view._view_memory == {target: 0, kept: 1}
    assert set(view._tile_file_signatures) == {kept}
    expected = {kept: 1} if query else {target: 0, kept: 1}
    assert view.tile_cache == view._filmstrip_thumb_cache == expected
    assert view.tile_textures == ({kept: 13} if query else {target: 11, kept: 13})
    assert sorted(freed) == ([11, 12] if query else [12])
    assert view._vram_usage == sum(view._tile_tex_sizes.values()) == (30 if query else 40)


@pytest.mark.parametrize("zoomed", [True, False])
def test_append_preserves_the_current_and_focused_duplicate_occurrence(photos, zoomed):
    first, other, added = photos
    paths = [first, other, first]
    window = _Wall(paths, paths, "")
    view = window.viewer
    if zoomed:
        window.zoom(2)
    else:
        tile_loader._spawn_thumbnail_workers(view, view._load_generation)
    view.current_index = view.focused_tile_index = 2
    window._apply_refreshed_image_list([*paths, added])
    assert (view.current_index, view.focused_tile_index) == (2, 2)


def test_removed_while_zoomed_does_not_supply_pixels_for_an_unrelated_addition(photos):
    old, kept, replacement = photos
    paths = [old, kept]
    window = _Wall(paths, paths, "")
    view = window.viewer
    window.zoom(1)
    Path(old).unlink()
    window._apply_refreshed_image_list([kept])
    view.tile_grid_mode = True
    Path(replacement).rename(old)
    window._apply_refreshed_image_list([kept, old])
    assert view.tile_cache == view._filmstrip_thumb_cache == {kept: 1}
    assert view.selected_tiles == set(view._tile_file_signatures) == {kept}
    assert [job.path for job in view.thumbnail_pool.started] == [old]


def test_standalone_guess_cannot_overwrite_an_existing_destination_preview(photos):
    old, _, target = photos
    view = _fake_view([old], cache={old: "source", target: "destination"})
    tile_loader.sync_tile_grid_incremental(view, [target])
    assert view.tile_cache == {target: "destination"}


@pytest.mark.parametrize("running", [False, True])
def test_refresh_retires_full_decodes_only_for_removed_and_renamed_photos(
        photos, running, monkeypatch):
    old, kept, gone = photos
    new = str(Path(old).with_name("renamed.png"))
    _file_ids(monkeypatch, {old: (1, 11), new: (1, 11), gone: (1, 12)})
    window = _Wall(photos, photos, "")
    view = window.viewer
    window.zoom(1)
    displayed = view.deep_zoom
    prefetch = view._prefetch = PrefetchScheduler(view)
    workers = {}
    for path in (old, kept, gone, new):
        if running:
            workers[path] = prefetch.workers[path] = _PrefetchWorker(path)
        else:
            prefetch.store(path, object())
    Path(gone).unlink()
    Path(old).rename(new)
    window._apply_refreshed_image_list([new, kept])
    assert view.deep_zoom is displayed and view._current_path() == kept
    if running:
        assert set(prefetch.workers) == {kept}
        assert {p for p, worker in workers.items() if worker.aborted} == {old, gone, new}
    else:
        assert set(prefetch.cache) == {kept}


def test_managed_filmstrip_retries_a_reused_name_after_the_stale_job_finishes(photos):
    old, kept, replacement = photos
    paths = [old, kept]
    window = _Wall(paths, paths, "")
    view = window.viewer
    view.thumbnail_pool.maxThreadCount = lambda: 1
    window.zoom(1)
    view.tile_cache.pop(old)
    tile_loader.ensure_filmstrip_thumbnail(view, old)
    stale, = view.thumbnail_pool.started
    Path(old).unlink()
    window._apply_refreshed_image_list([kept])
    Path(replacement).rename(old)
    window._apply_refreshed_image_list(paths)
    tile_loader.ensure_filmstrip_thumbnail(view, old)
    assert view.thumbnail_pool.started == [stale]
    _finish(view, stale)
    assert old not in view.tile_cache
    assert len(view.thumbnail_pool.started) == 2
    fresh = view.thumbnail_pool.started[-1]
    assert fresh.path == old and view.active_tile_workers == {fresh}
    _finish(view, fresh)
    assert old in view.tile_cache and not view._filmstrip_pending


def test_renaming_a_promoted_prefetch_restarts_the_open_at_the_new_path(photos):
    old, kept, other = photos
    window = _Wall(photos, photos, "")
    view = window.viewer
    window.zoom(0)
    view.deep_zoom = None
    view._deep_zoom_path = view._deep_zoom_loading = old
    prefetch = view._prefetch = PrefetchScheduler(view)
    prefetch.workers[old] = _PrefetchWorker(old)
    opened = []

    def reopen(path):
        save_view_state(view)
        opened.append(path)

    view.load_deep_zoom_image = reopen
    new = str(Path(old).rename(Path(old).with_name("reopened.png")))
    window._apply_refreshed_image_list([kept, new, other])
    assert opened == [new] and view._current_path() == new
    assert not prefetch.has_worker(old) and old not in view._view_memory


@pytest.mark.parametrize("watch_current", [True, False])
def test_zoom_and_later_edits_stay_with_the_displayed_photo_after_rename(
        photos, qapp, monkeypatch, watch_current):
    old, kept, other = photos
    window = _Wall(photos, photos, "")
    view = window.viewer
    window.zoom(0)
    view._deep_zoom_path = old
    view.deep_zoom = SimpleNamespace(levels=[SimpleNamespace(shape=(80, 120))])
    view.zoom, view.dz_offset_x, view.dz_offset_y = 2.5, 12, 34
    reloaded = []
    watch = view._shown_file_watch = ShownFileWatch(
        lambda path: path == view._deep_zoom_path, reloaded.append)
    watch.follow(old if watch_current else kept)
    try:
        new = str(Path(old).rename(Path(old).with_name("open.png")))
        with monkeypatch.context() as patch:
            patch.setattr(shown_file_watch, "file_signature",
                          lambda _path: pytest.fail("re-read the displayed photo"))
            window._apply_refreshed_image_list([kept, new, other])
        save_view_state(view)
        assert old not in view._view_memory and view._view_memory[new]["zoom"] == 2.5
        assert watch.polling and watch.path == (new if watch_current else kept)
        Path(new).write_bytes(b"edited")
        watch._tick()
        watch._tick()
        assert reloaded == ([new] if watch_current else [])
    finally:
        watch.follow(None)
        watch.deleteLater()
