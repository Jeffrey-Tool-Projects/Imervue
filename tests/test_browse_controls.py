"""The location row's controls: thumbnail size, grid / list switch and folder location."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from Imervue.gui import browse_controls as mod
from Imervue.gui.browse_controls import (
    SIZE_STOPS, BrowseControls, show_folder_location, size_text,
)


@pytest.fixture(autouse=True)
def _english(monkeypatch):
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", {})


@pytest.fixture
def controls(qapp):
    widget = BrowseControls()
    widget.sizes, widget.modes = [], []
    widget.size_chosen.connect(widget.sizes.append)
    widget.mode_chosen.connect(widget.modes.append)
    yield widget
    widget.deleteLater()


@pytest.mark.parametrize(("size", "text"), [
    (128, "Thumbnail size: 128 x 128"), (1024, "Thumbnail size: 1024 x 1024"),
    (None, "Thumbnail size: Original size"),
])
def test_a_size_is_named_in_words(size, text):
    assert size_text(size) == text


def test_every_stop_of_the_slider_applies_its_size(controls):
    for stop in (0, 2, 3, 4, 1):
        controls.size_slider.setValue(stop)
    assert controls.sizes == [128, 512, 1024, None, 256]
    assert controls.size_slider.toolTip() == "Thumbnail size: 256 x 256"
    assert controls.size_slider.accessibleName() == controls.size_slider.toolTip()


def test_a_drag_names_the_size_and_applies_it_where_it_ends(controls):
    slider = controls.size_slider
    slider.setSliderDown(True)
    slider.setSliderPosition(3)
    assert slider.toolTip() == "Thumbnail size: 1024 x 1024"
    assert controls.sizes == []
    slider.setSliderDown(False)
    assert controls.sizes == [1024]


@pytest.mark.parametrize("size", SIZE_STOPS)
def test_showing_a_size_set_elsewhere_does_not_apply_it_again(controls, size):
    controls.show_size(size)
    assert SIZE_STOPS[controls.size_slider.value()] == size
    assert controls.size_slider.toolTip() == size_text(size)
    assert controls.sizes == []


def test_an_unknown_size_shows_as_the_default(controls):
    controls.show_size(333)
    assert SIZE_STOPS[controls.size_slider.value()] == mod.DEFAULT_THUMBNAIL_SIZE


def test_the_mode_buttons_ask_for_their_mode(controls):
    controls.mode_buttons["list"].click()
    controls.mode_buttons["grid"].click()
    assert controls.modes == ["list", "grid"]


def test_the_list_has_no_thumbnails_to_size(controls):
    controls.show_mode("list")
    assert controls.mode_buttons["list"].isChecked()
    assert not controls.mode_buttons["grid"].isChecked()
    assert controls.size_slider.isHidden()
    controls.show_mode("grid")
    assert not controls.size_slider.isHidden()
    assert controls.modes == []


def test_a_click_leaves_the_arrow_keys_with_the_photos(controls):
    for widget in (controls.size_slider, *controls.mode_buttons.values()):
        assert widget.focusPolicy() == Qt.FocusPolicy.TabFocus
        assert widget.toolTip() and widget.accessibleName()


def test_showing_a_folder_clears_the_photo_name():
    log = []
    window = SimpleNamespace(
        filename_label=SimpleNamespace(setText=lambda text: log.append(("label", text))),
        breadcrumb=SimpleNamespace(set_path=lambda path: log.append(("path", path))))
    show_folder_location(window, "D:/photos")
    assert log == [("label", ""), ("path", "D:/photos")]
    del window.breadcrumb          # a window still being built
    show_folder_location(window, "D:/other")
    assert log[2:] == [("label", "")]
