"""Develop-pipeline stages in ``Imervue.native`` against their NumPy / Pillow paths.

The agreed rule: the C++ stage may differ from the reference by at most 1 per
8-bit channel. Alpha must be untouched and the input never modified. The
tests also count exact matches, which the kernels are written to reach.
"""
from __future__ import annotations

import numpy as np
import pytest

from Imervue import native
from Imervue.image import recipe_adjustments as adj
from Imervue.image.recipe import Recipe
from Imervue.image.tone_curve import apply_tone_curve

pytestmark = pytest.mark.skipif(
    not native.available(),
    reason="build the extension first: IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace",
)

TOLERANCE = 1


def _reference(monkeypatch, fn, *args, **kwargs):
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        return fn(*args, **kwargs)
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()


@pytest.fixture
def photo():
    """A 4-channel image covering every byte value, with varied alpha."""
    rng = np.random.default_rng(2026)
    arr = rng.integers(0, 256, (97, 131, 4), dtype=np.uint8)
    arr[0, :, :3] = np.arange(131)[:, None] * 255 // 130      # full grey ramp
    arr[1, :, :3] = 0
    arr[2, :, :3] = 255
    return arr


def _check(fast, slow, source):
    assert fast.dtype == np.uint8 and fast.shape == slow.shape
    diff = np.abs(fast.astype(np.int16) - slow.astype(np.int16))
    assert diff.max() <= TOLERANCE
    np.testing.assert_array_equal(fast[..., 3], source[..., 3])
    return int((diff > 0).sum())


def _compare(monkeypatch, fn, photo, *args, **kwargs):
    before = photo.copy()
    fast = fn(photo, *args, **kwargs)
    slow = _reference(monkeypatch, fn, photo, *args, **kwargs)
    np.testing.assert_array_equal(photo, before)          # input untouched
    return _check(fast, slow, photo)


@pytest.mark.parametrize(("temperature", "tint"), [
    (0.5, 0.0), (-1.0, 0.3), (0.2, -1.0), (1.0, 1.0), (0.0, -3.4),   # tint_shift <= 0 branch
])
def test_white_balance(temperature, tint, photo, monkeypatch):
    _compare(monkeypatch, adj.apply_white_balance, photo, temperature, tint)


@pytest.mark.parametrize(("highlights", "shadows"), [(-0.7, 0.4), (1.0, -1.0), (0.3, 0.0)])
def test_highlights_shadows(highlights, shadows, photo, monkeypatch):
    _compare(monkeypatch, adj.apply_highlights_shadows, photo, highlights, shadows)


@pytest.mark.parametrize(("whites", "blacks"), [(0.5, -0.5), (-1.0, 1.0), (1.0, 0.0), (0.0, -0.3)])
def test_whites_blacks(whites, blacks, photo, monkeypatch):
    _compare(monkeypatch, adj.apply_whites_blacks, photo, whites, blacks)


@pytest.mark.parametrize("amount", [-1.0, -0.3, 0.25, 1.0, 3.0])
def test_vibrance(amount, photo, monkeypatch):
    _compare(monkeypatch, adj.apply_vibrance, photo, amount)


@pytest.mark.parametrize("points", [
    [(0, 0), (0.25, 0.4), (0.75, 0.6), (1, 1)],
    [(0, 0.2), (1, 0.8)],
])
def test_tone_curve(points, photo, monkeypatch):
    _compare(monkeypatch, apply_tone_curve, photo, points,
             r_points=[(0, 0), (0.5, 0.6), (1, 1)], b_points=[(0, 0.1), (1, 1)])


@pytest.mark.parametrize("field", ["exposure", "brightness", "contrast", "saturation"])
@pytest.mark.parametrize("value", [-1.0, -0.45, 0.3, 1.0, 1.8])
def test_single_slider_recipe(field, value, photo, monkeypatch):
    recipe = Recipe(**{field: value})
    _compare(monkeypatch, lambda arr: recipe.apply(arr), photo)


def test_combined_recipe_is_exact(photo, monkeypatch):
    recipe = Recipe(exposure=0.3, brightness=0.1, contrast=0.2, saturation=0.15,
                    highlights=-0.3, shadows=0.3, whites=0.2, blacks=-0.1,
                    vibrance=0.2, temperature=0.1, tint=-0.05,
                    tone_curve_rgb=[(0, 0), (0.3, 0.25), (0.7, 0.8), (1, 1)])
    assert _compare(monkeypatch, lambda arr: recipe.apply(arr), photo) == 0


def test_enhance_end_points_copy(photo):
    """Factor 0 gives the degenerate image and 1 the original, as Image.blend copies them."""
    black = native.enhance(photo, "brightness", 0.0)
    assert not black[..., :3].any()
    np.testing.assert_array_equal(native.enhance(photo, "color", 1.0), photo)


def test_contrast_of_an_empty_image():
    empty = np.zeros((0, 3, 4), dtype=np.uint8)
    assert native.enhance(empty, "contrast", 1.5).shape == (0, 3, 4)


def test_non_rgba_input_falls_back():
    assert native.vibrance(np.zeros((4, 4, 3), np.uint8), 0.5) is None
    assert native.channel_gain(np.zeros((4, 4, 4), np.float32), (1, 1, 1)) is None


def test_switched_off_returns_none(monkeypatch):
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        assert native.highlights_shadows(np.zeros((2, 2, 4), np.uint8), 0.1, 0.1) is None
        assert native.enhance(np.zeros((2, 2, 4), np.uint8), "color", 0.5) is None
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()


def test_develop_kernels_validate_their_arrays():
    from Imervue.native import _core
    rgba = np.zeros((2, 2, 4), np.uint8)
    with pytest.raises(ValueError, match="matching HxWx4"):
        _core.vibrance(rgba, np.zeros((2, 3, 4), np.uint8), 0.1)
    with pytest.raises(ValueError, match="matching HxWx4"):
        _core.vibrance(np.zeros((2, 2, 3), np.uint8), np.zeros((2, 2, 3), np.uint8), 0.1)
    with pytest.raises(ValueError, match="kind"):
        _core.pil_enhance(rgba, rgba.copy(), 3, 1.5)
    lut = np.arange(256, dtype=np.uint8)
    with pytest.raises(ValueError, match="256 entries"):
        _core.apply_luts(rgba, rgba.copy(), lut, lut, lut, lut[:10])
