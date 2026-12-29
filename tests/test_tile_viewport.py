"""Shared viewport bounds agree with brute-force geometry at all grid edges."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from Imervue.gpu_image_view.tile_textures import compute_visible_tile_paths
from Imervue.gpu_image_view.tile_loader import refresh_recipe_tiles
from Imervue.gpu_image_view.tile_viewport import (
    TileViewport,
    caption_height,
    clamp_wall_scroll,
    record_tile_extent,
    reveal_tile,
    scroll_to_tile,
    viewport_for,
)


@pytest.mark.parametrize("offset", [(0, 0), (-40, -200), (40, 200), (-900, -10_000)])
@pytest.mark.parametrize("count", [0, 1, 17, 1000])
@pytest.mark.parametrize("extent", [(100, 100), (300, 500)])
def test_candidate_math_matches_full_grid_intersection(offset, count, extent):
    viewport = TileViewport(count, 5, 110, 1, 100, 530, 330, *offset, extent)
    expected = set()
    for index in range(count):
        x, y = viewport.origin(index)
        if x + extent[0] > 0 and x < viewport.width and y + extent[1] > 0 and y < viewport.height:
            expected.add(index)
    assert set(viewport.indices(buffer=0)) == expected
    assert expected <= set(viewport.indices(buffer=1))
    assert len(set(viewport.indices())) <= 70


def test_edge_contact_zero_viewport_invalid_cell_and_partial_last_row():
    assert list(TileViewport(20, 2, 100, 1, 100, 100, 100, 0, -100, (100, 100))
                .indices(buffer=0)) == [2]
    for width, height, cell in [(0, 100, 100), (100, 0, 100), (100, 100, 0),
                                (100, 100, float("nan"))]:
        assert not list(TileViewport(20, 2, cell, 1, 100, width, height, 0, 0, (100, 100))
                        .indices())
    viewport = TileViewport(7, 5, 100, 1, 100, 1000, 1000, 0, 0, (100, 100))
    assert list(viewport.indices()) == list(range(7))


@pytest.mark.parametrize("dpr", [1., 1.25, 2.])
@pytest.mark.parametrize("scale", [.25, 1., 3.])
def test_cached_rectangles_use_actual_dimensions_including_large_svg(dpr, scale):
    images = [str(i) for i in range(50)]
    cache = {path: np.zeros((40 + (i % 4) * 50, 60 + (i % 3) * 100, 4), dtype=np.uint8)
             for i, path in enumerate(images)}
    view = SimpleNamespace(
        model=SimpleNamespace(images=images), thumbnail_size=128, tile_cache=cache,
        tile_scale=scale, tile_padding=5, grid_offset_x=-27., grid_offset_y=-260.,
        width=lambda: 530, height=lambda: 330, devicePixelRatio=lambda: dpr,
        _tile_max_dimensions=(0, 0),
    )
    for array in cache.values():
        record_tile_extent(view, array)
    viewport = viewport_for(view)
    expected = set()
    for index, path in enumerate(images):
        x0, y0, x1, y1 = viewport.image_rect(index, cache[path].shape)
        if x1 > 0 and x0 < 530 and y1 > 0 and y0 < 330:
            expected.add(path)
    assert compute_visible_tile_paths(view) == expected


def test_eviction_never_iterates_model_and_frame_geometry_is_reused():
    class IndexedImages(list):
        def __iter__(self):
            raise AssertionError("visibility scanned the model")

    images = IndexedImages(str(i) for i in range(100_000))
    view = SimpleNamespace(
        model=SimpleNamespace(images=images), thumbnail_size=128, tile_cache={},
        tile_scale=1., tile_padding=8, grid_offset_x=0., grid_offset_y=-500_000.,
        width=lambda: 1920, height=lambda: 1080, devicePixelRatio=lambda: 1.,
        _tile_max_dimensions=(128, 128),
    )
    frame = viewport_for(view)
    for index in frame.indices():
        view.tile_cache[images[index]] = np.ones((128, 128, 4), dtype=np.uint8)
    view._frame_tile_viewport = frame
    assert viewport_for(view) is frame
    assert compute_visible_tile_paths(view)


def test_full_size_auto_base_and_extent_fallback_handles_empty_cache():
    view = SimpleNamespace(model=SimpleNamespace(images=["a"]), thumbnail_size=None,
                           tile_cache={"a": np.zeros((32, 64, 4), dtype=np.uint8)})
    assert viewport_for(view).base == 64
    view.tile_cache.clear()
    assert viewport_for(view).base == 256


def _wall(count=50, offset=0., **changes):
    """128 px tiles 8 px apart in an 830 x 600 view: 6 columns, 11 px spare on each side."""
    state = {
        "model": SimpleNamespace(images=[str(i) for i in range(count)]), "tile_cache": {},
        "thumbnail_size": 128, "tile_scale": 1., "tile_padding": 8,
        "grid_offset_x": 0., "grid_offset_y": offset,
        "width": lambda: 830, "height": lambda: 600, "devicePixelRatio": lambda: 1.,
    }
    return SimpleNamespace(**(state | changes))


@pytest.mark.parametrize("edited", [{"0"}, {"0", "1"}])
def test_original_size_keeps_its_layout_during_an_edit_and_refill(edited):
    wide = np.zeros((32, 1200, 4), dtype=np.uint8)
    narrow = np.zeros((32, 120, 4), dtype=np.uint8)
    view = _wall(thumbnail_size=None, offset=-12_000., _load_generation=1)
    assert viewport_for(view).base == 256
    view.tile_cache.update({"0": wide, "1": narrow})
    before = viewport_for(view)
    visible = list(before.indices(buffer=0))
    assert before.cols == 1 and visible
    refresh_recipe_tiles(view, edited)
    assert list(viewport_for(view).indices(buffer=0)) == visible
    view.tile_cache.update({"1": narrow, "0": wide})
    assert viewport_for(view) == before
    view._load_generation += 1
    assert viewport_for(view).base == 120
    view.thumbnail_size = 256
    assert viewport_for(view).base == 256
    view.tile_cache.pop("1")
    view.thumbnail_size = None
    assert viewport_for(view).base == 1200


def test_the_columns_are_centred_and_rows_leave_room_for_the_names():
    frame = viewport_for(_wall())
    assert frame.cols == 6
    left, top = frame.origin(0)
    right = frame.origin(5)[0] + frame.box
    assert left == pytest.approx(frame.width - right) == pytest.approx(11)
    assert top == pytest.approx(8)                         # the wall starts one gap down
    assert frame.origin(6)[1] - top == pytest.approx(128 + 8 + caption_height())


def test_the_caption_line_follows_the_ui_scale(monkeypatch):
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", 100)
    plain = caption_height()
    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", 200)
    assert caption_height() == 2 * plain


@pytest.mark.parametrize(("shape", "rect"), [
    ((128, 128, 4), (0, 0, 128, 128)),
    ((64, 128, 4), (0, 64, 128, 128)),                     # landscape: stands on the bottom edge
    ((128, 64, 4), (32, 0, 96, 128)),                      # portrait: centred across
    ((32, 32, 4), (48, 96, 80, 128)),
    ((300, 400, 4), (0, 0, 400, 300)),                     # larger than the square: top-left
])
def test_a_photo_stands_centred_on_the_bottom_of_its_square(shape, rect):
    frame = TileViewport(1, 1, 136, 1, 128, 500, 500, 0, 0, (128, 128))
    assert frame.image_rect(0, shape) == pytest.approx(rect)


def test_scrolling_stops_at_both_ends_of_the_wall():
    view = _wall(offset=500.)
    clamp_wall_scroll(view)
    assert view.grid_offset_y == 0
    view.grid_offset_y = -99_999.
    clamp_wall_scroll(view)
    frame = viewport_for(view)
    bottom = frame.origin(49)[1] + frame.box + caption_height()
    assert bottom == pytest.approx(frame.height - 8)       # the last name, then the wall's edge


def test_a_wall_that_fits_does_not_scroll():
    view = _wall(count=6, offset=-50.)
    clamp_wall_scroll(view)
    assert view.grid_offset_y == 0


def test_revealing_a_tile_shows_its_name_too():
    view = _wall()
    reveal_tile(view, 0)
    assert view.grid_offset_y == 0                         # already in view: nothing moves
    reveal_tile(view, 40)
    frame = viewport_for(view)
    assert frame.origin(40)[1] + frame.box + caption_height() <= frame.height
    reveal_tile(view, 1)
    assert view.grid_offset_y == 0


@pytest.mark.parametrize("index", [0, 20, 49])
def test_going_to_a_tile_brings_its_row_into_view(index):
    view = _wall()
    scroll_to_tile(view, index)
    frame = viewport_for(view)
    top = frame.origin(index)[1]
    assert top >= 0
    assert top + frame.box <= frame.height
