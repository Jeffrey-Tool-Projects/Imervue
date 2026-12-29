"""Relocate a photo through the viewer popup and its nested file chooser."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMenu, QWidget
from shiboken6 import isValid

from Imervue.gpu_image_view import deep_zoom_loading
from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.key_input_handler import KeyInputHandler
from Imervue.gpu_image_view.thumbnail_queue import ThumbnailQueue
from Imervue.gpu_image_view.view_browse_actions import ViewBrowseActionsMixin
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.image.browser_state import ImageMetadataIndex
from Imervue.library import image_index
from Imervue.menu.right_click_recovery import _relocate_missing_action
from Imervue.menu.right_click_target import bind_menu_target
from Imervue.user_settings.user_setting_dict import user_setting_dict


class _Window(QWidget, MainWindowMissingMixin, MainWindowFilterMixin, MainWindowBrowseMixin):
    _browse_mode = "grid"


class _Viewer(QWidget, ViewBrowseActionsMixin, deep_zoom_loading.DeepZoomLoadingMixin):
    def keyPressEvent(self, event):
        KeyInputHandler(self).handle(event)


@pytest.fixture
def recovery(qapp, image_folder):
    folder = Path(image_folder)
    old, new, other = (str(folder / name) for name in ("gone.png", "alpha.png", "gamma.png"))
    window, view, menu = _Window(), _Viewer(), QMenu()
    window.viewer = view
    window._image_metadata_index = ImageMetadataIndex()
    view.main_window = window
    view.model = ImageModel()
    view._unfiltered_images = [old, other]
    view.model.set_images(view._unfiltered_images)
    view.current_index = 1
    view.tile_grid_mode = True
    view.tile_selection_mode = False
    view.selected_tiles = set()
    view._input = SimpleNamespace(tile_at=lambda *_args: old)
    view.offline_paths = {old}
    view.tile_errors = {old: "missing", other: "busy"}
    view._deep_zoom_error = (old, "missing")
    loaded, cleared = [], []
    view.load_deep_zoom_image = loaded.append
    window.image_issue_panel = SimpleNamespace(clear_issue=cleared.append)
    user_setting_dict["image_ratings"] = {old: 5, new: 2}
    image_index.add_image_tag(old, "holiday")
    image_index.set_note(old, "sunrise")
    try:
        yield window, view, menu, old, new, other, loaded, cleared
    finally:
        for widget in (menu, view, window):
            if isValid(widget):
                widget.deleteLater()


def _relocate(view, menu, monkeypatch, choose, *, source):
    target = bind_menu_target(view, menu, QPoint(), keyboard=source == "focus")
    assert target.source == source
    _relocate_missing_action(view, menu)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    menu.actions()[0].trigger()


@pytest.mark.parametrize("source", ["pointer", "selection", "focus", "zoom"])
@pytest.mark.parametrize("destination", ["listed", "hidden", "new"])
def test_popup_opens_the_confirmed_replacement_once(recovery, monkeypatch, source, destination):
    window, view, menu, old, new, other, loaded, cleared = recovery
    if destination != "new":
        view._unfiltered_images.append(new)
    if destination == "listed":
        view.model.set_images(view._unfiltered_images)
    else:
        window.image_filter = SimpleNamespace(text=lambda: "g")
    if source == "selection":
        view.tile_selection_mode = True
        view.selected_tiles = {old}
        view._selection_anchor = old
    elif source == "focus":
        view.focused_tile_index = 0
        view.focus_ring_visible = True
    elif source == "zoom":
        view.current_index = 0
        view._deep_zoom_path = old
        view.tile_grid_mode = False
    alternate = os.path.join(os.path.dirname(new), ".", os.path.basename(new))
    _relocate(view, menu, monkeypatch, lambda *_args: (alternate, ""), source=source)

    expected = [new, other] if destination == "new" else [other, new]
    assert view._unfiltered_images == view.model.images == expected
    assert loaded == [new] and not view.tile_grid_mode
    assert view._current_path() == new
    assert cleared == [old] and not view.offline_paths
    assert view.tile_errors == {other: "busy"} and view._deep_zoom_error is None
    assert image_index.get_note(old) == "" and image_index.get_note(new) == "sunrise"
    assert user_setting_dict["image_ratings"][new] == 2
    assert image_index.tags_of_image(new) == ["holiday"] and not image_index.tags_of_image(old)
    if source == "selection":
        assert view.selected_tiles == {new} and view._selection_anchor == new
    if source == "focus":
        assert view.model.images[view.focused_tile_index] == new


@pytest.mark.parametrize(("failure", "preview"), [
    (None, True), ("Invalid PNG file", False), ("locked", False), ("locked", True),
])
def test_escape_after_relocation_keeps_the_warm_wall_and_any_issue(recovery, monkeypatch, failure, preview):
    window, view, menu, old, new, other, loaded, cleared = recovery
    retries, issues = [], []
    monkeypatch.setattr(deep_zoom_loading, "call_later", lambda _ms, _owner, fn: retries.append(fn))
    window.image_issue_panel.add_issue = lambda path, message: issues.append((path, message))
    view._load_generation = 1
    view._tile_queue = ThumbnailQueue(view.model.images, view._load_generation)
    view.tile_cache = {other: object()}
    view._tile_size_dirty = False
    view._saved_tile_state = None
    view._cancel_deep_zoom_worker = view._cancel_all_prefetch = view._clear_deep_zoom = Mock()
    view.load_tile_grid_async = Mock()
    view._unfiltered_images.append(new)
    window.image_filter = SimpleNamespace(text=lambda: "g")

    _relocate(view, menu, monkeypatch, lambda *_args: (new, ""), source="pointer")
    assert loaded == [new] and not view.tile_grid_mode
    view.deep_zoom = object() if preview else None
    view.active_deep_zoom_worker = None
    if failure:
        view._deep_zoom_request_id = 7
        view._deep_zoom_loading = new
        view._deep_zoom_retry_counts = {}
        view._on_deep_zoom_failed(new, failure)
        assert view._deep_zoom_error == (new, failure)
    assert len(retries) == (1 if failure == "locked" else 0)

    QTest.keyClick(view, Qt.Key.Key_Escape)
    for retry in retries:
        retry()

    assert view.tile_grid_mode and view.model.images == [other, new]
    assert view._deep_zoom_error is None and loaded == [new]
    assert issues == ([(new, failure)] if failure else []) and cleared == [old]
    assert view.focused_tile_index == 1
    view.load_tile_grid_async.assert_not_called()


@pytest.mark.parametrize("change", [
    "cancel", "restored", "vanished", "removed", "selection", "zoom",
    "detached", "reparented", "closed-view", "closed-window", "changed-model",
])
def test_popup_discards_a_stale_choice(recovery, monkeypatch, change):
    window, view, menu, old, new, other, loaded, cleared = recovery
    if change == "zoom":
        view.tile_grid_mode = False
        view.current_index = 0
        view._deep_zoom_path = old
    chosen = []

    def choose(*_args):
        chosen.append(True)
        if change == "restored":
            Path(old).touch()
        elif change == "vanished":
            Path(new).unlink()
        elif change == "removed":
            view.model.set_images([other])
        elif change == "selection":
            view.tile_selection_mode = True
            view.selected_tiles = {other}
        elif change == "zoom":
            view._deep_zoom_loading = other
        elif change == "detached":
            window.viewer = None
        elif change == "reparented":
            view.main_window = SimpleNamespace(viewer=view, _apply_missing_replacements=window._apply_missing_replacements)
        elif change == "changed-model":
            view.model = ImageModel()
            view.model.set_images([old, other])
        elif change.startswith("closed"):
            widget = window if change == "closed-window" else view
            widget.deleteLater()
            QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)
        return ("" if change == "cancel" else new), ""

    _relocate(view, menu, monkeypatch, choose, source="zoom" if change == "zoom" else "pointer")

    assert chosen == [True]
    assert not loaded and not cleared
    assert view.model.images == ([other] if change == "removed" else [old, other])
    assert view._unfiltered_images == [old, other]
    assert view.offline_paths == {old} and old in view.tile_errors
    assert view._deep_zoom_error == (old, "missing")
    assert image_index.get_note(old) == "sunrise" and image_index.get_note(new) == ""
    assert image_index.tags_of_image(old) == ["holiday"] and not image_index.tags_of_image(new)
