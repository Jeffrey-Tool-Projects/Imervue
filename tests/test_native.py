"""Tests for the C++ kernels in ``Imervue.native`` and their NumPy fallbacks.

Every kernel must give exactly the result of the Python implementation it
replaces, which stays as the fallback; these tests compare the two on random
and edge-case inputs, check the extension's argument validation, and check
that ``IMERVUE_NATIVE=0`` and a missing extension fall back cleanly.
"""
from __future__ import annotations

import builtins

import numpy as np
import pytest

from Imervue import native
from Imervue.paint import auto_region_fill, fill

pytestmark = pytest.mark.skipif(
    not native.available(),
    reason="build the extension first: IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace",
)


@pytest.fixture
def python_only(monkeypatch):
    """Run the code under test with the native kernels switched off."""
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    yield
    monkeypatch.delenv("IMERVUE_NATIVE")
    native.reset()


def _random_mask(rng, shape, density):
    return rng.random(shape) < density


SHAPES = [(1, 1), (1, 17), (17, 1), (2, 2), (31, 47), (64, 64), (5, 300)]


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("density", [0.0, 0.35, 0.6, 1.0])
def test_flood_matches_python(shape, density, monkeypatch):
    rng = np.random.default_rng(hash((shape, density)) % 2**32)
    candidates = _random_mask(rng, shape, density)
    for _ in range(5):
        sy, sx = int(rng.integers(shape[0])), int(rng.integers(shape[1]))
        fast = fill._contiguous_region(candidates, sx, sy)
        monkeypatch.setenv("IMERVUE_NATIVE", "0")
        native.reset()
        try:
            slow = fill._contiguous_region(candidates, sx, sy)
        finally:
            monkeypatch.delenv("IMERVUE_NATIVE")
            native.reset()
        assert fast.dtype == slow.dtype == np.bool_
        np.testing.assert_array_equal(fast, slow)


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("density", [0.0, 0.35, 0.6, 1.0])
def test_label_matches_python(shape, density, monkeypatch):
    rng = np.random.default_rng(hash((density, shape)) % 2**32)
    mask = _random_mask(rng, shape, density)
    fast = auto_region_fill._label_connected(mask)
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        slow = auto_region_fill._label_connected(mask)
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()
    assert fast.dtype == slow.dtype == np.int32
    np.testing.assert_array_equal(fast, slow)


def test_flood_follows_a_spiral():
    """A one-pixel corridor that turns back on itself, up and down."""
    grid = np.zeros((9, 9), dtype=bool)
    grid[0, :] = grid[:, 8] = grid[8, :] = grid[2:, 0] = True
    grid[2, :7] = grid[2:7, 6] = grid[6, 2:7] = grid[4, 2:5] = grid[4:6, 2] = True
    out = native.flood_fill4(grid, 0, 0)
    reachable = grid.copy()
    reachable[2:7, 2:7] = grid[2:7, 2:7]  # the whole drawn corridor connects
    np.testing.assert_array_equal(out, reachable)


def test_flood_never_crosses_a_diagonal():
    grid = np.array([[1, 0], [0, 1]], dtype=bool)
    np.testing.assert_array_equal(native.flood_fill4(grid, 0, 0), [[1, 0], [0, 0]])


def test_flood_from_a_closed_seed_is_empty():
    grid = np.array([[0, 1]], dtype=bool)
    assert not native.flood_fill4(grid, 0, 0).any()


def test_label_numbers_components_in_raster_order():
    mask = np.array([
        [0, 1, 0, 1],
        [0, 1, 0, 0],
        [1, 0, 0, 1],
    ], dtype=bool)
    np.testing.assert_array_equal(native.label4(mask), [
        [0, 1, 0, 2],
        [0, 1, 0, 0],
        [3, 0, 0, 4],
    ])


def test_uint8_and_non_contiguous_inputs():
    base = np.zeros((6, 8), dtype=np.uint8)
    base[1:5, 2:7] = 7
    view = base[:, ::2]          # non-contiguous, values other than 0/1
    expected = view != 0
    np.testing.assert_array_equal(native.flood_fill4(view, 1, 1), expected)
    np.testing.assert_array_equal(native.label4(view) != 0, expected)


def test_other_dtypes_are_treated_as_masks():
    mask = np.array([[0.0, 2.5], [0.0, -1.0]])
    np.testing.assert_array_equal(native.label4(mask), [[0, 1], [0, 1]])


@pytest.mark.parametrize(("sx", "sy"), [(-1, 0), (0, -1), (3, 0), (0, 2)])
def test_seed_outside_raises(sx, sy):
    with pytest.raises(IndexError):
        native.flood_fill4(np.ones((2, 3), dtype=bool), sx, sy)


def test_extension_validates_its_arrays():
    from Imervue.native import _core
    ones = np.ones((2, 3), dtype=np.uint8)
    with pytest.raises(ValueError, match="2-D"):
        _core.flood_fill4(np.ones(6, dtype=np.uint8), ones, 0, 0)
    with pytest.raises(ValueError, match="same shape"):
        _core.flood_fill4(ones, np.zeros((3, 2), dtype=np.uint8), 0, 0)
    with pytest.raises(TypeError, match="1-byte"):
        _core.label4(np.ones((2, 3), dtype=np.int16), np.zeros((2, 3), dtype=np.int32))
    with pytest.raises(TypeError, match="4-byte"):
        _core.label4(ones, np.zeros((2, 3), dtype=np.int64))
    readonly = np.zeros((2, 3), dtype=np.uint8)
    readonly.flags.writeable = False
    with pytest.raises((BufferError, ValueError)):
        _core.flood_fill4(ones, readonly, 0, 0)
    with pytest.raises(TypeError):
        _core.label4([[1]], np.zeros((1, 1), dtype=np.int32))


def test_switched_off_returns_none(python_only):
    assert native.available() is False
    assert native.flood_fill4(np.ones((2, 2), dtype=bool), 0, 0) is None
    assert native.label4(np.ones((2, 2), dtype=bool)) is None


def test_missing_extension_returns_none(monkeypatch):
    real_import = builtins.__import__

    def _no_core(name, globals_=None, locals_=None, fromlist=(), level=0):
        if name == "Imervue.native" and fromlist and "_core" in fromlist:
            raise ImportError("not built")
        return real_import(name, globals_, locals_, fromlist, level)

    native.reset()
    monkeypatch.setattr(builtins, "__import__", _no_core)
    try:
        assert native.available() is False
        assert native.label4(np.ones((1, 1), dtype=bool)) is None
    finally:
        monkeypatch.setattr(builtins, "__import__", real_import)
        native.reset()
    assert native.available() is True


def test_python_fallback_still_fills(python_only):
    candidates = np.ones((4, 4), dtype=bool)
    candidates[:, 2] = False
    region = fill._contiguous_region(candidates, 0, 0)
    assert region[:, :2].all() and not region[:, 2:].any()


# ---------------------------------------------------------------------------
# Kernels added after the fill: polygon fill, contours, base-colour labels,
# copy-move block features
# ---------------------------------------------------------------------------
def _reference(monkeypatch, fn, *args, **kwargs):
    """Run ``fn`` with the native kernels switched off and return its result."""
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        return fn(*args, **kwargs)
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()


def _random_polygon(rng, n, h, w):
    xs = rng.uniform(-0.2 * w, 1.2 * w, n)
    ys = rng.uniform(-0.2 * h, 1.2 * h, n)
    return list(zip(xs.tolist(), ys.tolist(), strict=True))


@pytest.mark.parametrize("seed", range(8))
def test_polygon_mask_matches_python(seed, monkeypatch):
    from Imervue.paint.selection import polygon_mask
    rng = np.random.default_rng(seed)
    h, w = int(rng.integers(1, 80)), int(rng.integers(1, 80))
    points = _random_polygon(rng, int(rng.integers(3, 40)), h, w)
    fast = polygon_mask(h, w, points)
    slow = _reference(monkeypatch, polygon_mask, h, w, points)
    np.testing.assert_array_equal(fast, slow)


@pytest.mark.parametrize("points", [
    [(0, 0), (10, 0), (10, 10), (0, 10)],                     # int corners on the grid
    [(2.5, 1.5), (8.5, 1.5), (8.5, 7.5)],                     # half-pixel triangle
    [(0, 5), (12, 5), (12, 5), (0, 5)],                       # degenerate, horizontal
    [(1, 1), (9, 9), (9, 1), (1, 9)],                         # bow tie (self-crossing)
    [(-50, -50), (500, -50), (500, 500), (-50, 500)],         # covers the canvas
    [(3, 3), (3, 3), (3, 3)],                                  # one point
])
def test_polygon_mask_edge_shapes_match_python(points, monkeypatch):
    from Imervue.paint.selection import polygon_mask
    fast = polygon_mask(11, 13, points)
    slow = _reference(monkeypatch, polygon_mask, 11, 13, points)
    np.testing.assert_array_equal(fast, slow)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_polygon_with_non_finite_points_falls_back(bad):
    assert native.polygon_mask(4, 4, [(0, 0), (bad, 1), (3, 3)]) is None


@pytest.mark.parametrize("shape", [(1, 5), (5, 1), (2, 2), (17, 23), (40, 64)])
@pytest.mark.parametrize("density", [0.0, 0.3, 0.55, 1.0])
def test_contours_match_python(shape, density, monkeypatch):
    from Imervue.paint.image_trace import find_contours
    rng = np.random.default_rng(hash((shape, density, "c")) % 2**32)
    mask = rng.random(shape) < density
    fast = find_contours(mask)
    slow = _reference(monkeypatch, find_contours, mask)
    assert fast == slow
    assert all(type(c) is float for line in fast for pt in line for c in pt)


@pytest.mark.parametrize("use_native", [True, False])
def test_contours_of_a_ring_close_on_themselves(use_native, monkeypatch):
    """Regression: patterns 13 and 14 were swapped, so a hole's outline never closed."""
    from Imervue.paint.image_trace import find_contours
    mask = np.zeros((7, 7), dtype=np.uint8)
    mask[1:6, 1:6] = 9
    mask[3, 3] = 0
    lines = find_contours(mask) if use_native else _reference(monkeypatch, find_contours, mask)
    assert len(lines) == 2
    assert all(line[0] == line[-1] for line in lines)
    hole = min(lines, key=len)
    assert sorted(set(hole)) == [(2.5, 3.0), (3.0, 2.5), (3.0, 3.5), (3.5, 3.0)]


@pytest.mark.parametrize("pattern", range(16))
def test_every_cell_pattern_cuts_off_the_right_corner(pattern):
    """Each segment separates the cell's set corners from its clear ones."""
    from Imervue.paint.image_trace import _PATTERNS
    corners = {(0.0, 0.0): pattern & 1, (1.0, 0.0): pattern >> 1 & 1,
               (1.0, 1.0): pattern >> 2 & 1, (0.0, 1.0): pattern >> 3 & 1}
    edges = {(0.5, 0.0): ((0.0, 0.0), (1.0, 0.0)), (1.0, 0.5): ((1.0, 0.0), (1.0, 1.0)),
             (0.5, 1.0): ((0.0, 1.0), (1.0, 1.0)), (0.0, 0.5): ((0.0, 0.0), (0.0, 1.0))}
    crossed = {mid for mid, (a, b) in edges.items() if corners[a] != corners[b]}
    used = [p for seg in _PATTERNS[pattern] for p in seg]
    assert sorted(used) == sorted(crossed)


def test_contours_reject_non_2d():
    from Imervue.paint.image_trace import find_contours
    with pytest.raises(ValueError, match="2-D"):
        find_contours(np.ones((2, 2, 2), dtype=bool))


@pytest.mark.parametrize("density", [0.0, 0.4, 0.7, 1.0])
def test_base_colour_labels_match_python(density, monkeypatch):
    from Imervue.paint.auto_base_color import label_open_regions
    rng = np.random.default_rng(int(density * 10))
    mask = rng.random((37, 53)) < density
    fast_grid, fast_count = label_open_regions(mask)
    slow_grid, slow_count = _reference(monkeypatch, label_open_regions, mask)
    np.testing.assert_array_equal(fast_grid, slow_grid)
    assert fast_count == slow_count


def test_base_colour_labels_of_an_empty_grid():
    from Imervue.paint.auto_base_color import label_open_regions
    grid, count = label_open_regions(np.zeros((0, 4), dtype=bool))
    assert grid.shape == (0, 4) and count == 0


def _textured_image(rng, h, w):
    img = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
    img[h // 2:, w // 2:] = 128           # flat area: low-variance blocks are skipped
    img[8:40, w - 40:w - 8] = img[h - 40:h - 8, 8:40]   # a clone, far from its source
    return img


@pytest.mark.parametrize("shape", [(15, 15), (16, 16), (64, 96), (101, 77)])
def test_block_features_match_numpy(shape, monkeypatch):
    from Imervue.image import copy_move
    from Imervue.image.sharpness import to_luma
    rng = np.random.default_rng(shape[0] * 1000 + shape[1])
    gray = to_luma(rng.integers(0, 256, (*shape, 3), dtype=np.uint8))
    gray[shape[0] // 2:] = 77.0
    fast = copy_move._block_features(gray)
    slow = _reference(monkeypatch, copy_move._block_features, gray)
    for got, want in zip(fast, slow, strict=True):
        assert got.dtype == want.dtype
        np.testing.assert_array_equal(got, want)


def test_copy_move_map_matches_numpy(monkeypatch):
    from Imervue.image.copy_move import copy_move_map
    img = _textured_image(np.random.default_rng(5), 120, 160)
    fast = copy_move_map(img)
    slow = _reference(monkeypatch, copy_move_map, img)
    np.testing.assert_array_equal(fast, slow)
    assert (fast[..., 0] == 255).any()     # the clone was found


def test_matched_blocks_equals_the_pairwise_loop():
    """The vectorised matcher flags exactly what the former per-pair loop flagged."""
    from Imervue.image.copy_move import _FEATURE_TOLERANCE, _matched_blocks
    rng = np.random.default_rng(11)
    base = rng.integers(0, 256, (60, 16))
    feats = (base[rng.integers(0, 60, 400)] + rng.integers(0, 2, (400, 16))).astype(np.int16)
    positions = rng.integers(0, 300, (400, 2)).astype(np.int64)
    expected = np.zeros(len(feats), dtype=bool)
    order = np.lexsort(feats.T[::-1])
    for i in range(len(order) - 1):
        a, b = order[i], order[i + 1]
        if np.abs(feats[a] - feats[b]).sum() > _FEATURE_TOLERANCE:
            continue
        dy, dx = positions[a] - positions[b]
        if np.hypot(dy, dx) >= 24:
            expected[a] = expected[b] = True
    np.testing.assert_array_equal(_matched_blocks(feats, positions, 24), expected)
    assert expected.any() and not expected.all()


@pytest.mark.parametrize("count", [0, 1])
def test_matched_blocks_with_fewer_than_two_blocks(count):
    from Imervue.image.copy_move import _matched_blocks
    flagged = _matched_blocks(np.zeros((count, 16), np.int16), np.zeros((count, 2), np.int64), 0)
    assert flagged.shape == (count,) and not flagged.any()


def test_new_kernels_validate_their_arrays():
    from Imervue.native import _core
    with pytest.raises(ValueError, match="2 columns"):
        _core.polygon_fill(np.zeros((3, 3)), np.zeros((2, 2), np.uint8))
    with pytest.raises(TypeError, match="8-byte"):
        _core.polygon_fill(np.zeros((3, 2), np.float32), np.zeros((2, 2), np.uint8))
    with pytest.raises(ValueError, match="2-D"):
        _core.contours(np.zeros(4, np.uint8))
    gray = np.zeros((32, 32))
    feats = np.zeros((9, 16), np.int16)
    pos = np.zeros((9, 2), np.int64)
    with pytest.raises(ValueError, match="positive"):
        _core.block_features(gray, 16, 3, 8, 0.0, feats, pos)
    with pytest.raises(ValueError, match="positive"):
        _core.block_features(gray, 16, 4, 0, 0.0, feats, pos)
    with pytest.raises(ValueError, match="too small"):
        _core.block_features(gray, 16, 4, 8, 0.0, feats[:8], pos)
    with pytest.raises(ValueError, match="16 columns"):
        _core.block_features(gray, 16, 4, 8, 0.0, np.zeros((9, 4), np.int16), pos)
    assert _core.block_features(gray, 16, 4, 8, 0.0, feats, pos) == 9


def test_new_wrappers_return_none_when_switched_off(python_only):
    assert native.polygon_mask(2, 2, [(0, 0), (1, 0), (1, 1)]) is None
    assert native.contours(np.ones((2, 2), dtype=bool)) is None
    assert native.block_features(np.zeros((16, 16)), block=16, pool=4, step=8,
                                 std_min=0.0) is None


# ---------------------------------------------------------------------------
# Seam carving, diffusion inpainting, object-removal flood
# ---------------------------------------------------------------------------
def _seam_loop(energy):
    """The former per-pixel seam search of seam_carving, kept as the reference."""
    h, w = energy.shape
    dp = energy.copy()
    backtrack = np.zeros_like(dp, dtype=np.int32)
    for y in range(1, h):
        for x in range(w):
            lo, hi = max(0, x - 1), min(w, x + 2)
            window = dp[y - 1, lo:hi]
            local = int(np.argmin(window))
            backtrack[y, x] = lo + local
            dp[y, x] += window[local]
    seam = np.zeros(h, dtype=np.int32)
    seam[-1] = int(np.argmin(dp[-1]))
    for y in range(h - 2, -1, -1):
        seam[y] = backtrack[y + 1, seam[y + 1]]
    return seam


@pytest.mark.parametrize("shape", [(1, 1), (1, 9), (9, 1), (2, 2), (30, 41), (64, 17)])
def test_min_vertical_seam_matches_the_loop(shape):
    rng = np.random.default_rng(shape[0] * 100 + shape[1])
    for energy in (rng.random(shape, dtype=np.float32),
                   rng.integers(0, 3, shape).astype(np.float32)):   # many ties
        np.testing.assert_array_equal(native.min_vertical_seam(energy), _seam_loop(energy))


def test_min_vertical_seam_with_nan_follows_argmin():
    energy = np.ones((4, 5), dtype=np.float32)
    energy[2, 3] = np.nan
    energy[3, 0] = np.nan
    np.testing.assert_array_equal(native.min_vertical_seam(energy), _seam_loop(energy))


def _drop_loop(arr, seam):
    h, w, c = arr.shape
    out = np.empty((h, w - 1, c), dtype=arr.dtype)
    for y in range(h):
        x = seam[y]
        out[y, :x] = arr[y, :x]
        out[y, x:] = arr[y, x + 1:]
    return out


def _expand_loop(seams):
    expanded, history = [], []
    for seam in seams:
        adjusted = seam.copy()
        for prev in history:
            for y in range(len(adjusted)):
                if prev[y] <= adjusted[y]:
                    adjusted[y] += 1
        expanded.append(adjusted)
        history.append(adjusted)
    return expanded


def _insert_loop(arr, seams):
    h, w, c = arr.shape
    counts = np.zeros((h, w), dtype=np.int32)
    for seam in seams:
        for y in range(h):
            counts[y, seam[y]] += 1
    out = np.empty((h, w + len(seams), c), dtype=arr.dtype)
    for y in range(h):
        out_x = 0
        for in_x in range(w):
            out[y, out_x] = arr[y, in_x]
            out_x += 1
            for _ in range(counts[y, in_x]):
                if in_x + 1 < w:
                    avg = (arr[y, in_x].astype(np.int32) + arr[y, in_x + 1]) // 2
                else:
                    avg = arr[y, in_x].astype(np.int32)
                out[y, out_x] = avg.astype(arr.dtype)
                out_x += 1
    return out


def test_vectorised_seam_helpers_equal_their_loops():
    from ai_smart_resize import seam_carving as sc
    rng = np.random.default_rng(21)
    arr = rng.integers(0, 256, (12, 15, 4), dtype=np.uint8)
    seams = [rng.integers(0, 15 - k, 12).astype(np.int32) for k in range(5)]
    np.testing.assert_array_equal(sc._drop_seam(arr, seams[0]), _drop_loop(arr, seams[0]))
    for got, want in zip(sc._expand_seams_to_original(seams), _expand_loop(seams), strict=True):
        np.testing.assert_array_equal(got, want)
    in_range = [np.minimum(s, 14) for s in seams] + [np.full(12, 14, np.int32)]   # last column too
    np.testing.assert_array_equal(sc._insert_into_original(arr, in_range),
                                  _insert_loop(arr, in_range))
    assert sc._expand_seams_to_original([]) == []


@pytest.mark.parametrize("delta", [-6, 5])
def test_carve_seams_matches_python(delta, monkeypatch):
    from ai_smart_resize.seam_carving import carve_seams
    rng = np.random.default_rng(abs(delta))
    arr = rng.integers(0, 256, (24, 30, 4), dtype=np.uint8)
    arr[3:9, 4:12, 3] = 0                       # transparent pixels are protected
    fast = carve_seams(arr, delta)
    slow = _reference(monkeypatch, carve_seams, arr, delta)
    np.testing.assert_array_equal(fast, slow)
    assert fast.shape == (24, 30 + delta, 4)


@pytest.mark.parametrize(("channels", "iterations"), [(3, 1), (4, 80), (3, 7)])
def test_inpaint_diffusion_matches_numpy(channels, iterations, monkeypatch):
    from Imervue.image.inpaint import inpaint_diffusion
    rng = np.random.default_rng(channels * 100 + iterations)
    image = rng.integers(0, 256, (33, 47, channels), dtype=np.uint8)
    mask = rng.random((33, 47)) < 0.3
    mask[0, :] = mask[:, -1] = True            # holes on the clamped edges
    fast = inpaint_diffusion(image, mask, iterations=iterations)
    slow = _reference(monkeypatch, inpaint_diffusion, image, mask, iterations=iterations)
    np.testing.assert_array_equal(fast, slow)
    np.testing.assert_array_equal(fast[~mask], image[~mask])


def test_inpaint_whole_image_and_empty_mask(monkeypatch):
    from Imervue.image.inpaint import inpaint_diffusion
    image = np.random.default_rng(2).integers(0, 256, (6, 5, 3), dtype=np.uint8)
    full = np.ones((6, 5), dtype=bool)
    np.testing.assert_array_equal(
        inpaint_diffusion(image, full, iterations=3),
        _reference(monkeypatch, inpaint_diffusion, image, full, iterations=3))
    np.testing.assert_array_equal(inpaint_diffusion(image, ~full), image)


@pytest.mark.parametrize("tolerance", [0, 40, 255])
def test_object_removal_flood_matches_python(tolerance, monkeypatch):
    from ai_object_remove.object_removal import flood_fill_mask
    rng = np.random.default_rng(tolerance)
    arr = rng.integers(0, 4, (40, 50, 3), dtype=np.uint8) * 60
    fast = flood_fill_mask(arr, 10, 12, tolerance)
    slow = _reference(monkeypatch, flood_fill_mask, arr, 10, 12, tolerance)
    np.testing.assert_array_equal(fast, slow)
    assert fast[12, 10]


def test_plugins_work_on_an_imervue_without_native(monkeypatch):
    """A plugin downloaded onto an older Imervue has no ``Imervue.native`` to call."""
    from ai_object_remove import object_removal
    from ai_smart_resize import seam_carving
    monkeypatch.setattr(seam_carving, "_native", None)
    monkeypatch.setattr(object_removal, "_native", None)
    arr = np.random.default_rng(1).integers(0, 256, (8, 9, 4), dtype=np.uint8)
    assert seam_carving.carve_seams(arr, -2).shape == (8, 7, 4)
    assert object_removal.flood_fill_mask(arr, 0, 0, 255).all()


def test_seam_and_diffuse_validate_their_arrays():
    from Imervue.native import _core
    with pytest.raises(ValueError, match="one entry per row"):
        _core.min_vertical_seam(np.zeros((3, 4), np.float32), np.zeros(2, np.int32))
    with pytest.raises(ValueError, match="one entry per row"):
        _core.min_vertical_seam(np.zeros((3, 0), np.float32), np.zeros(3, np.int32))
    with pytest.raises(TypeError, match="4-byte"):
        _core.min_vertical_seam(np.zeros((3, 4)), np.zeros(3, np.int32))
    with pytest.raises(ValueError, match="same shape"):
        _core.diffuse(np.zeros((3, 4, 3)), np.zeros((4, 3), np.uint8), 1)
    with pytest.raises(ValueError, match="3-D"):
        _core.diffuse(np.zeros((3, 4)), np.zeros((3, 4), np.uint8), 1)


def test_seam_and_diffuse_wrappers_return_none_when_switched_off(python_only):
    assert native.min_vertical_seam(np.zeros((2, 2), np.float32)) is None
    assert native.diffuse(np.zeros((2, 2, 3)), np.ones((2, 2), bool), 1) is None


# ---------------------------------------------------------------------------
# Grow / shrink by city-block distance
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("shape", [(1, 1), (1, 12), (12, 1), (2, 3), (25, 31), (9, 64), (7, 130)])
@pytest.mark.parametrize("radius", [0, 1, 2, 5, 40])
@pytest.mark.parametrize("density", [0.0, 0.05, 0.5, 0.95, 1.0])
def test_grow_and_shrink_equal_repeated_steps(shape, radius, density):
    from Imervue.paint import selection_ops as so
    rng = np.random.default_rng(hash((shape, radius, density)) % 2**32)
    mask = rng.random(shape) < density
    grown, shrunk = mask.copy(), mask.copy()
    for _ in range(radius):
        grown = so._dilate_once(grown)
        shrunk = so._erode_once(shrunk)
    np.testing.assert_array_equal(native.dilate4(mask, radius), grown)
    np.testing.assert_array_equal(native.erode4(mask, radius), shrunk)


def test_grow_and_shrink_of_an_empty_mask_fall_back():
    empty = np.zeros((0, 5), dtype=bool)
    assert native.dilate4(empty, 2) is None
    assert native.erode4(empty, 2) is None


@pytest.mark.parametrize("shift", [-7, -1, 0, 3])
@pytest.mark.parametrize("smooth", [0, 2])
def test_refine_edge_matches_python(shift, smooth, monkeypatch):
    from Imervue.paint.selection_ops import contract, expand, refine_edge
    mask = np.random.default_rng(shift + 10 * smooth + 50).random((30, 40)) < 0.6
    fast = refine_edge(mask, shift=shift, smooth=smooth, feather=1, contrast=0.3)
    slow = _reference(monkeypatch, refine_edge, mask, shift=shift, smooth=smooth,
                      feather=1, contrast=0.3)
    np.testing.assert_array_equal(fast, slow)
    np.testing.assert_array_equal(expand(mask, 4), _reference(monkeypatch, expand, mask, 4))
    np.testing.assert_array_equal(contract(mask, 4), _reference(monkeypatch, contract, mask, 4))


@pytest.mark.parametrize("placement", ["outside", "inside", "center"])
@pytest.mark.parametrize("width", [1, 4, 9])
def test_layer_stroke_band_matches_python(placement, width, monkeypatch):
    from Imervue.paint.layer_effects import _stroke_band_mask
    alpha = np.zeros((40, 50), dtype=bool)
    alpha[5:30, 8:44] = True
    alpha[12:18, 20:26] = False
    fast = _stroke_band_mask(alpha, width, placement)
    slow = _reference(monkeypatch, _stroke_band_mask, alpha, width, placement)
    np.testing.assert_array_equal(fast, slow)


@pytest.mark.parametrize("width", [1, 3, 12])
def test_shape_border_matches_python(width, monkeypatch):
    from Imervue.paint.shape_engine import _border_of
    fill_mask = np.zeros((30, 30), dtype=bool)
    fill_mask[2:28, 0:20] = True           # touches the canvas edge
    fast = _border_of(fill_mask, width)
    slow = _reference(monkeypatch, _border_of, fill_mask, width)
    np.testing.assert_array_equal(fast, slow)


def test_grow_bits_validates_and_switches_off(monkeypatch):
    from Imervue.native import _core
    words = np.zeros((2, 2), np.uint64)
    for width in (0, 64, 129):                  # must end inside the last word
        with pytest.raises(ValueError, match="width"):
            _core.grow_bits(words, width, 1, False)
    with pytest.raises(ValueError, match="radius"):
        _core.grow_bits(words, 100, -1, False)
    with pytest.raises(TypeError, match="8-byte"):
        _core.grow_bits(np.zeros((2, 2), np.uint32), 40, 1, False)
    one = np.zeros((2, 1), np.uint64)
    one[0, 0] = 1
    _core.grow_bits(one, 3, 10**9, False)       # stops once nothing can change
    assert one.tolist() == [[7], [7]]
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        assert native.dilate4(np.ones((2, 2), bool), 1) is None
        assert native.erode4(np.ones((2, 2), bool), 1) is None
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()
