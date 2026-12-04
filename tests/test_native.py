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
