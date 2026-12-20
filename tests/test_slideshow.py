"""Tests for SlideshowController start/stop mode handling.

A slideshow started from the thumbnail wall drops into deep zoom; stopping it
must hand the user back to the wall instead of stranding them in single-image
view. A fake viewer records the mode flips so no Qt OpenGL widget is needed
(only ``QTimer``, which the ``qapp`` fixture covers).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gpu_image_view.actions.slideshow import SlideshowController


class _FakeGui:
    def __init__(self, images, tile_grid_mode):
        self.model = SimpleNamespace(images=list(images))
        self.tile_grid_mode = tile_grid_mode
        self.current_index = 7
        self._slideshow_opacity = 1.0
        self.loaded: list[str] = []
        self.cleared = 0
        self.updates = 0
        self.tile_selection_mode = False
        self.selected_tiles: set[str] = set()

    def load_deep_zoom_image(self, path):
        self.loaded.append(path)

    def _clear_deep_zoom(self):
        self.cleared += 1

    def update(self):
        self.updates += 1


def _controller(qapp, images, tile_grid_mode):
    gui = _FakeGui(images, tile_grid_mode)
    return SlideshowController(gui, interval_ms=1000, fade=False), gui


def test_start_from_grid_enters_deep_zoom(qapp):
    ctrl, gui = _controller(qapp, ["a.png", "b.png"], tile_grid_mode=True)
    ctrl.start()
    assert ctrl.running is True
    assert gui.tile_grid_mode is False
    assert gui.current_index == 0
    assert gui.loaded == ["a.png"]
    ctrl.stop()  # don't leave a live QTimer running


def test_stop_returns_to_grid_when_started_from_grid(qapp):
    ctrl, gui = _controller(qapp, ["a.png", "b.png"], tile_grid_mode=True)
    ctrl.start()
    ctrl.stop()
    assert ctrl.running is False
    assert gui.tile_grid_mode is True       # back on the wall
    assert gui.cleared == 1                  # deep-zoom state released
    assert gui._slideshow_opacity == pytest.approx(1.0)


def test_stop_stays_in_deep_zoom_when_started_from_deep_zoom(qapp):
    ctrl, gui = _controller(qapp, ["a.png"], tile_grid_mode=False)
    ctrl.start()
    assert gui.loaded == []                  # already in deep zoom; no re-enter
    ctrl.stop()
    assert gui.tile_grid_mode is False       # left where the user was
    assert gui.cleared == 0


def test_start_with_no_images_is_a_noop(qapp):
    ctrl, gui = _controller(qapp, [], tile_grid_mode=True)
    ctrl.start()
    assert ctrl.running is False
    assert gui.tile_grid_mode is True
    assert gui.loaded == []


def test_stop_after_images_cleared_does_not_force_grid(qapp):
    ctrl, gui = _controller(qapp, ["a.png"], tile_grid_mode=True)
    ctrl.start()
    gui.model.images = []                    # folder emptied mid-show
    ctrl.stop()
    assert gui.tile_grid_mode is False       # nothing to show -> no forced wall
    assert gui.cleared == 0


def test_stop_clears_wall_selection_when_returning_to_grid(qapp):
    # Slideshow started from the wall while tiles were selected. Returning must
    # land on a click-to-open wall, not one still stuck in multi-select where
    # every click just toggles a selection.
    ctrl, gui = _controller(qapp, ["a.png", "b.png"], tile_grid_mode=True)
    gui.tile_selection_mode = True
    gui.selected_tiles = {"a.png", "b.png"}
    ctrl.start()
    ctrl.stop()
    assert gui.tile_grid_mode is True
    assert gui.tile_selection_mode is False
    assert gui.selected_tiles == set()


def test_stop_keeps_selection_when_started_from_deep_zoom(qapp):
    # Started from deep zoom (not the wall) → don't touch the wall's selection
    # state; there's no wall round-trip to clean up.
    ctrl, gui = _controller(qapp, ["a.png"], tile_grid_mode=False)
    gui.tile_selection_mode = True
    gui.selected_tiles = {"a.png"}
    ctrl.start()
    ctrl.stop()
    assert gui.tile_selection_mode is True
    assert gui.selected_tiles == {"a.png"}


def test_resume_flag_is_reset_after_stop(qapp):
    ctrl, gui = _controller(qapp, ["a.png"], tile_grid_mode=True)
    ctrl.start()
    ctrl.stop()
    # A second start from deep zoom must not be flagged to resume to the grid.
    gui.tile_grid_mode = False
    ctrl.start()
    ctrl.stop()
    assert gui.tile_grid_mode is False


# --- remembered options, start tile, Space pause ------------------------------------

from Imervue.gpu_image_view.actions import slideshow as slideshow_mod  # noqa: E402
from Imervue.user_settings.user_setting_dict import user_setting_dict  # noqa: E402


def test_the_options_are_remembered_and_bad_values_fall_back():
    assert slideshow_mod.saved_slideshow_options() == (3, True)
    slideshow_mod.remember_slideshow_options(8, False)
    assert slideshow_mod.saved_slideshow_options() == (8, False)
    for bad in (0, 61, True, "5", None):
        user_setting_dict[slideshow_mod.INTERVAL_KEY] = bad
        assert slideshow_mod.saved_slideshow_options()[0] == 3
    user_setting_dict[slideshow_mod.INTERVAL_KEY] = 60
    user_setting_dict[slideshow_mod.FADE_KEY] = "no"
    assert slideshow_mod.saved_slideshow_options() == (60, True)


@pytest.mark.parametrize(("focused", "selected", "expected"), [
    (-1, set(), 0),                    # nothing focused: the first image
    (2, set(), 2),                     # the focused tile
    (9, set(), 0),                     # a stale focus past the end
    (0, {"c.png", "b.png"}, 1),        # the first selected tile, in folder order
    (2, {"gone.png"}, 2),              # a selection no longer in the folder
])
def test_the_start_tile(focused, selected, expected):
    images = ["a.png", "b.png", "c.png"]
    assert slideshow_mod.slideshow_start_index(images, focused, selected) == expected


def test_a_slideshow_from_the_wall_starts_on_the_focused_tile(qapp):
    ctrl, gui = _controller(qapp, ["a.png", "b.png", "c.png"], tile_grid_mode=True)
    gui.focused_tile_index = 2
    ctrl.start()
    try:
        assert gui.current_index == 2 and gui.loaded == ["c.png"]
    finally:
        ctrl.stop()


def test_space_pauses_and_resumes_with_a_notice(qapp):
    ctrl, gui = _controller(qapp, ["a.png", "b.png"], tile_grid_mode=False)
    notices: list[str] = []
    gui.main_window = SimpleNamespace(toast=SimpleNamespace(info=notices.append))
    assert slideshow_mod.toggle_slideshow_pause(gui) is False     # none yet
    gui._slideshow = ctrl
    ctrl.start()
    try:
        assert slideshow_mod.toggle_slideshow_pause(gui) is True
        assert ctrl.paused and not ctrl._timer.isActive()
        slideshow_mod.toggle_slideshow_pause(gui)
        assert not ctrl.paused and ctrl._timer.isActive()
        assert notices == ["Slideshow — Space pauses, Esc stops",
                           "Slideshow paused — Space to resume", "Slideshow resumed"]
    finally:
        ctrl.stop()
    assert not ctrl.paused and ctrl.toggle_pause() is False


def test_the_dialog_opens_with_the_remembered_options(qapp):
    slideshow_mod.remember_slideshow_options(7, False)
    gui = SimpleNamespace(main_window=None)
    dialog = slideshow_mod.SlideshowDialog(gui)
    try:
        assert dialog._interval_spin.value() == 7
        assert dialog._fade_check.isChecked() is False
    finally:
        dialog.deleteLater()
