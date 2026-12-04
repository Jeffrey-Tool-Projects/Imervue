"""Later develop stages and the brush blend in ``Imervue.native.effects`` against NumPy.

Each test runs the public stage twice, with the C++ kernels and with
``IMERVUE_NATIVE=0``. The agreed rule allows 1 per 8-bit channel; every stage
except lens flare (``exp``) is written to match exactly, so those tests require
equality. Alpha and the input array must be left alone.
"""
from __future__ import annotations

import numpy as np
import pytest

from Imervue import native
from Imervue.native import effects

pytestmark = pytest.mark.skipif(
    not native.available(),
    reason="build the extension first: IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace",
)


def _both(monkeypatch, fn, *args, **kwargs):
    """Return ``(native result, NumPy result)`` of ``fn``."""
    fast = fn(*args, **kwargs)
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        slow = fn(*args, **kwargs)
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()
    return fast, slow


@pytest.fixture
def photo():
    rng = np.random.default_rng(31)
    arr = rng.integers(0, 256, (67, 89, 4), dtype=np.uint8)
    arr[0, :, :3] = np.linspace(0, 255, 89).astype(np.uint8)[:, None]
    arr[1, :, :3] = 0
    arr[2, :, :3] = 255
    return arr


def _same(monkeypatch, fn, arr, *args, tolerance=0, **kwargs):
    before = arr.copy()
    fast, slow = _both(monkeypatch, fn, arr, *args, **kwargs)
    np.testing.assert_array_equal(arr, before)
    assert fast.dtype == slow.dtype and fast.shape == slow.shape
    diff = np.abs(fast.astype(np.int16) - slow.astype(np.int16))
    assert diff.max() <= tolerance
    np.testing.assert_array_equal(fast[..., 3], slow[..., 3])
    return fast


# ---------------------------------------------------------------------------
# 3D LUT
# ---------------------------------------------------------------------------
def _cube(path, size, *, domain=None, curve=lambda r, g, b: (r ** 0.8, g, b * 0.9)):
    grid = np.linspace(0.0, 1.0, size)
    lines = [f"LUT_3D_SIZE {size}"]
    if domain:
        lines += [f"DOMAIN_MIN {domain[0]} {domain[0]} {domain[0]}",
                  f"DOMAIN_MAX {domain[1]} {domain[1]} {domain[1]}"]
    for b in grid:
        for g in grid:
            for r in grid:
                red, green, blue = curve(r, g, b)
                lines.append(f"{red:.6f} {green:.6f} {blue:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("size", [2, 5, 17])
@pytest.mark.parametrize("intensity", [0.3, 1.0])
def test_lut3d_matches_numpy(size, intensity, photo, tmp_path, monkeypatch):
    from Imervue.image.lut import apply_cube_lut, clear_cache
    clear_cache()
    cube = _cube(tmp_path / f"c{size}.cube", size)
    _same(monkeypatch, apply_cube_lut, photo, cube, intensity=intensity)


def test_lut3d_with_a_narrow_domain(photo, tmp_path, monkeypatch):
    from Imervue.image.lut import apply_cube_lut, clear_cache
    clear_cache()
    cube = _cube(tmp_path / "d.cube", 9, domain=(0.1, 0.8), curve=lambda r, g, b: (b, r, g))
    _same(monkeypatch, apply_cube_lut, photo, cube, intensity=0.75)


def test_lut3d_validates_the_table(photo):
    from Imervue.native import _core
    out = np.empty_like(photo)
    with pytest.raises(ValueError, match="n x n x n x 3"):
        _core.lut3d(photo, out, np.zeros((2, 2, 3, 3), np.float32), (0, 0, 0), (1, 1, 1), 1.0)
    with pytest.raises(ValueError, match="n x n x n x 3"):
        _core.lut3d(photo, out, np.zeros((1, 1, 1, 3), np.float32), (0, 0, 0), (1, 1, 1), 1.0)
    with pytest.raises(TypeError):
        _core.lut3d(photo, out, np.zeros((2, 2, 2, 3), np.float32), (0, 0), (1, 1, 1), 1.0)


# ---------------------------------------------------------------------------
# Local masks
# ---------------------------------------------------------------------------
MASKS = {
    "radial": {"type": "radial", "params": {"cx": 40, "cy": 30, "rx": 25, "ry": 12}},
    "radial_hard": {"type": "radial", "params": {"cx": 40, "cy": 30, "rx": 25, "ry": 12},
                    "feather": 0.0},
    "linear": {"type": "linear", "params": {"x0": 3, "y0": 2, "x1": 60, "y1": 50}},
    "linear_sharp": {"type": "linear", "params": {"x0": 0, "y0": 0, "x1": 0, "y1": 66},
                     "feather": 0.0},
    "brush": {"type": "brush", "params": {"points": [
        {"x": 5 + 7 * i, "y": 20 + i, "r": 6 + i} for i in range(9)]
        + [{"x": -40, "y": 10, "r": 5}, {"x": 200, "y": 300, "r": 3}, [1, 2, 3], {"x": 30, "y": 30}]}},
    "brush_hard": {"type": "brush", "feather": 0.0,
                   "params": {"points": [{"x": 44.5, "y": 33.25, "r": 9.5}]}},
}


@pytest.mark.parametrize("name", sorted(MASKS))
@pytest.mark.parametrize("invert", [False, True])
def test_mask_alpha_matches_numpy(name, invert, monkeypatch):
    from Imervue.image.masks import Mask, generate_alpha
    mask = Mask.from_dict(MASKS[name] | {"invert": invert})
    fast, slow = _both(monkeypatch, generate_alpha, (67, 89), mask)
    assert fast.dtype == slow.dtype == np.float32
    np.testing.assert_array_equal(fast, slow)


def test_masks_with_every_adjustment_match_numpy(photo, monkeypatch):
    from Imervue.image.masks import apply_masks, masks_from_dict_list
    adjust = {"exposure": 0.4, "brightness": 0.1, "contrast": -0.2, "saturation": 0.3,
              "temperature": 0.2, "tint": -0.1, "highlights": -0.3, "shadows": 0.2}
    masks = masks_from_dict_list([dict(spec, adj=adjust) for spec in MASKS.values()])
    _same(monkeypatch, apply_masks, photo, masks)


def test_mask_alpha_validates_its_arguments():
    from Imervue.native import _core
    out = np.empty((4, 4), np.float32)
    points = np.zeros((0, 3))
    with pytest.raises(ValueError, match="kind"):
        _core.mask_alpha(out, 3, (), points, 0.5)
    with pytest.raises(ValueError, match="kind"):
        _core.mask_alpha(out, 2, (), np.zeros((2, 2)), 0.5)
    with pytest.raises(ValueError, match="too many"):
        _core.mask_alpha(out, 0, tuple(range(9)), points, 0.5)
    with pytest.raises(TypeError):
        _core.mask_alpha(out, 0, (1.0, "x"), points, 0.5)


def test_alpha_blend_refuses_mismatched_arrays(photo):
    assert effects.alpha_blend(photo, photo[:, :-1], np.zeros(photo.shape[:2])) is None
    from Imervue.native import _core
    with pytest.raises(ValueError, match="match base"):
        _core.alpha_blend(photo, np.empty_like(photo), photo, np.zeros((2, 2), np.float32))


# ---------------------------------------------------------------------------
# Film grain, lens flare, split toning, channel mixer
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("monochrome", [True, False])
@pytest.mark.parametrize("size", [1, 2, 5])
def test_film_grain_matches_numpy(monochrome, size, photo, monkeypatch):
    from Imervue.image.film_grain import FilmGrainOptions, apply_film_grain
    options = FilmGrainOptions(enabled=True, intensity=0.4, size=size, monochrome=monochrome,
                               seed=size)
    _same(monkeypatch, apply_film_grain, photo, options)


@pytest.mark.parametrize("shape", [(1, 1), (1, 9), (9, 1), (12, 7)])
@pytest.mark.parametrize("radius", [1, 3, 20])
def test_box_blur_matches_the_summed_area_blur(shape, radius, monkeypatch):
    from Imervue.image.film_grain import _box_blur
    field = np.random.default_rng(radius).normal(0, 30, shape).astype(np.float32)
    fast, slow = _both(monkeypatch, _box_blur, field, radius)
    np.testing.assert_array_equal(fast, slow)


def test_box_blur_and_noise_validate():
    from Imervue.native import _core
    with pytest.raises(ValueError, match="radius"):
        _core.box_blur(np.zeros((2, 2), np.float32), np.zeros((2, 2), np.float32), 0)
    rgba = np.zeros((2, 2, 4), np.uint8)
    with pytest.raises(ValueError, match="noise"):
        _core.add_noise(rgba, rgba.copy(), np.zeros((2, 2, 2), np.float32))
    assert effects.box_blur(np.zeros((0, 3), np.float32), 1) is None


@pytest.mark.parametrize("position", [[0.7, 0.3], [0.0, 0.0], [1.0, 1.0], [0.5, 0.5]])
@pytest.mark.parametrize("size", [0.1, 0.8])
def test_lens_flare_within_one_level(position, size, photo, monkeypatch):
    from Imervue.image.lens_flare import LensFlareOptions, apply_lens_flare
    options = LensFlareOptions(enabled=True, position=position, intensity=0.8, size=size,
                               colour=[255, 200, 120])
    _same(monkeypatch, apply_lens_flare, photo, options, tolerance=1)


@pytest.mark.parametrize("balance", [-1.0, 0.0, 0.6, 1.0])
def test_split_toning_matches_numpy(balance, photo, monkeypatch):
    from Imervue.image.split_toning import apply_split_toning
    _same(monkeypatch, apply_split_toning, photo, shadow_hue=200, shadow_saturation=0.6,
          highlight_hue=30, highlight_saturation=1.0, balance=balance)


@pytest.mark.parametrize("monochrome", [False, True])
def test_channel_mixer_matches_numpy(monochrome, photo, monkeypatch):
    from Imervue.image.channel_mixer import ChannelMixerOptions, apply_channel_mixer
    options = ChannelMixerOptions(enabled=True, red=[0.6, 0.5, -0.2], green=[0.1, 1.2, 0.0],
                                  blue=[-0.3, 0.2, 1.4], offsets=[0.1, -0.05, 0.0],
                                  monochrome=monochrome)
    _same(monkeypatch, apply_channel_mixer, photo, options)


# ---------------------------------------------------------------------------
# Threshold, posterize, levels, gradient map
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("level", [0, 1, 127, 128, 254, 255])
def test_threshold_matches_numpy(level, photo, monkeypatch):
    from Imervue.image.posterize import ThresholdOptions, apply_threshold
    _same(monkeypatch, apply_threshold, photo, ThresholdOptions(enabled=True, level=level))


@pytest.mark.parametrize("levels", [2, 3, 5, 16, 255])
def test_posterize_matches_the_former_per_pixel_formula(levels, photo, monkeypatch):
    from Imervue.image.posterize import (
        POSTERIZE_MAX_LEVELS,
        POSTERIZE_MIN_LEVELS,
        PosterizeOptions,
        apply_posterize,
    )
    options = PosterizeOptions(enabled=True, levels=levels)
    fast = _same(monkeypatch, apply_posterize, photo, options)
    divisor = max(POSTERIZE_MIN_LEVELS, min(POSTERIZE_MAX_LEVELS, levels)) - 1
    rgb = photo[..., :3].astype(np.float32)
    expected = np.clip(np.round(np.round(rgb / 255.0 * divisor) / divisor * 255.0), 0, 255)
    np.testing.assert_array_equal(fast[..., :3], expected.astype(np.uint8))


@pytest.mark.parametrize(("black", "white", "gamma"), [(0, 255, 1.6), (30, 200, 1.0), (5, 250, 0.4)])
def test_levels_matches_numpy(black, white, gamma, photo, monkeypatch):
    from Imervue.image.levels import LevelsOptions, apply_levels
    _same(monkeypatch, apply_levels, photo,
          LevelsOptions(enabled=True, black=black, white=white, gamma=gamma))


@pytest.mark.parametrize("intensity", [0.25, 0.9999995, 1.0])
@pytest.mark.parametrize("perceptual", [False, True])
def test_gradient_map_matches_numpy(intensity, perceptual, photo, monkeypatch):
    from Imervue.image.gradient_map import GradientMapOptions, apply_gradient_map
    options = GradientMapOptions(enabled=True, intensity=intensity, perceptual=perceptual)
    _same(monkeypatch, apply_gradient_map, photo, options)


def test_threshold_and_gradient_kernels_validate(photo):
    from Imervue.native import _core
    with pytest.raises(ValueError, match="256 x 3"):
        _core.gradient_map(photo, np.empty_like(photo), np.zeros((255, 3), np.uint8), 1.0, True)


# ---------------------------------------------------------------------------
# Brush "normal" blend
# ---------------------------------------------------------------------------
def test_brush_normal_matches_numpy_on_a_canvas_slice(monkeypatch):
    from Imervue.paint.brush_dab import _composite_normal_u8
    rng = np.random.default_rng(4)
    canvas = rng.integers(0, 256, (50, 60, 4), dtype=np.uint8)
    canvas[::5, :, 3] = 0                              # erased pixels take the brush colour
    alpha = rng.random((30, 40), dtype=np.float32) * 1.2 - 0.1   # outside 0..1 clips
    alpha[0, :3] = [np.nan, 0.0, 1.0]
    fast, slow = canvas.copy(), canvas.copy()
    _composite_normal_u8(fast[5:35, 10:50], alpha, (250, 10, 128))
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        with np.errstate(invalid="ignore"):      # NumPy casts the NaN weight with a warning
            _composite_normal_u8(slow[5:35, 10:50], alpha, (250, 10, 128))
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()
    np.testing.assert_array_equal(fast[1:], slow[1:])
    np.testing.assert_array_equal(fast[0, 3:], slow[0, 3:])
    np.testing.assert_array_equal(fast[:5], canvas[:5])          # outside the slice untouched


def test_brush_normal_declines_a_view_it_cannot_take():
    canvas = np.zeros((10, 10, 4), np.uint8)
    alpha = np.ones((10, 5), np.float32)
    assert effects.brush_normal(canvas[:, ::2], alpha, (1, 2, 3)) is False   # pixels apart
    assert effects.brush_normal(canvas[..., :3], alpha, (1, 2, 3)) is False
    assert effects.brush_normal(canvas.astype(np.float32), alpha, (1, 2, 3)) is False
    from Imervue.native import _core
    with pytest.raises(ValueError, match="contiguous rows"):
        _core.brush_normal(canvas[:, ::2], alpha, (1, 2, 3))
    with pytest.raises(ValueError, match="alpha must match"):
        _core.brush_normal(canvas, alpha, (1, 2, 3))


# ---------------------------------------------------------------------------
# Fallbacks
# ---------------------------------------------------------------------------
def test_wrappers_return_none_when_switched_off(monkeypatch, photo):
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        assert effects.radial_alpha((4, 4), 1, 1, 2, 2, 0.5) is None
        assert effects.box_blur(np.zeros((3, 3), np.float32), 1) is None
        assert effects.threshold(photo, 10) is None
        assert effects.brush_normal(np.zeros((2, 2, 4), np.uint8), np.ones((2, 2)), (0, 0, 0)) is False
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()


def test_non_uint8_input_falls_back(photo):
    assert effects.split_toning(photo.astype(np.float32), 0.5, (0, 0, 0), (1, 1, 1), 1, 1) is None
    assert effects.add_noise(photo[..., :3], np.zeros(photo.shape[:2], np.float32)) is None


# ---------------------------------------------------------------------------
# Brush blend modes and the layer stack (_blend.cpp)
# ---------------------------------------------------------------------------
def test_the_kernel_knows_every_paint_blend_mode_in_order():
    from Imervue.paint.blend_modes import BLEND_MODES
    assert effects._BRUSH_MODES == BLEND_MODES


def _paint_slice(monkeypatch, alpha, color, mode):
    from Imervue.paint.brush_dab import _composite_in_place
    rng = np.random.default_rng(8)
    canvas = rng.integers(0, 256, (60, 70, 4), dtype=np.uint8)
    canvas[::4, :, 3] = 0                              # erased pixels take the brush colour
    canvas[1, :, :3] = 0
    canvas[2, :, :3] = 255
    fast, slow = canvas.copy(), canvas.copy()
    _composite_in_place(fast[5:5 + alpha.shape[0], 8:8 + alpha.shape[1]], alpha, color, mode)
    monkeypatch.setenv("IMERVUE_NATIVE", "0")
    native.reset()
    try:
        _composite_in_place(slow[5:5 + alpha.shape[0], 8:8 + alpha.shape[1]], alpha, color, mode)
    finally:
        monkeypatch.delenv("IMERVUE_NATIVE")
        native.reset()
    return canvas, fast, slow


@pytest.mark.parametrize("mode", [
    "multiply", "screen", "overlay", "darken", "lighten", "color_dodge", "color_burn",
    "soft_light", "hard_light", "linear_burn", "linear_dodge", "normal"])
@pytest.mark.parametrize("color", [(250, 3, 128), (0, 0, 0), (255, 255, 255), (128, 64, 127)])
def test_brush_blend_matches_numpy(mode, color, monkeypatch):
    alpha = np.random.default_rng(9).random((40, 50), dtype=np.float32) * 1.2 - 0.1
    canvas, fast, slow = _paint_slice(monkeypatch, alpha, color, mode)
    np.testing.assert_array_equal(fast, slow)
    np.testing.assert_array_equal(fast[:5], canvas[:5])        # outside the slice untouched


def test_brush_blend_survives_a_nan_weight(monkeypatch):
    alpha = np.full((10, 10), 0.5, dtype=np.float32)
    alpha[3, 4] = np.nan
    with np.errstate(invalid="ignore"):
        _canvas, fast, slow = _paint_slice(monkeypatch, alpha, (10, 200, 30), "screen")
    mask = np.ones(fast.shape[:2], dtype=bool)
    mask[5 + 3, 8 + 4] = False                                  # NumPy's NaN cast is not defined
    np.testing.assert_array_equal(fast[mask], slow[mask])


def test_brush_blend_declines_what_it_cannot_take():
    canvas = np.zeros((6, 6, 4), np.uint8)
    alpha = np.ones((6, 6), np.float32)
    assert effects.brush_blend(canvas, alpha, (1, 2, 3), "dissolve") is False
    assert effects.brush_blend(canvas[:, ::2], alpha[:, :3], (1, 2, 3), "screen") is False
    from Imervue.native import _core
    with pytest.raises(ValueError, match="unknown blend mode"):
        _core.brush_blend(canvas, alpha, (1, 2, 3), 12)
    with pytest.raises(ValueError, match="alpha must match"):
        _core.brush_blend(canvas, alpha[:3], (1, 2, 3), 1)


@pytest.mark.parametrize("mode", ["normal", "multiply", "screen", "overlay", "not-a-mode"])
@pytest.mark.parametrize("opacity", [-0.5, 0.0, 0.35, 1.0, 2.0])
def test_layer_blend_matches_numpy(mode, opacity, photo, monkeypatch):
    from Imervue.image.layers import _blend
    overlay = np.random.default_rng(12).integers(0, 256, photo.shape, dtype=np.uint8)
    overlay[:3, :, 3] = 0
    _same(monkeypatch, _blend, photo, overlay, mode, opacity)


def test_text_layer_stack_matches_numpy(photo, monkeypatch):
    from Imervue.image.layers import apply_layers, layers_from_dict_list
    layers = layers_from_dict_list([
        {"kind": "text", "opacity": 0.8, "blend_mode": "overlay",
         "params": {"text": "Imervue", "font_fraction": 0.2}},
        {"kind": "text", "opacity": 0.5, "blend_mode": "screen", "params": {"text": "x"}}])
    _same(monkeypatch, apply_layers, photo, layers)


def test_layer_blend_refuses_mismatched_arrays(photo):
    assert effects.layer_blend(photo, photo[:, 1:], "screen", 1.0) is None
    from Imervue.native import _core
    with pytest.raises(ValueError, match="overlay must match"):
        _core.layer_blend(photo, np.empty_like(photo), photo[..., :3].copy(), 1, 1.0)
