"""Tests for tag_filter_dialog.combine_sets boolean logic."""
from __future__ import annotations

import pytest


@pytest.fixture
def mod():
    from Imervue.gui import tag_filter_dialog as m
    return m


class TestCombineSets:
    def test_empty_groups_returns_empty(self, mod):
        assert mod.combine_sets([], "or") == set()
        assert mod.combine_sets([], "and") == set()

    def test_or_is_union(self, mod):
        groups = [{"a.png", "b.png"}, {"b.png", "c.png"}]
        assert mod.combine_sets(groups, "or") == {"a.png", "b.png", "c.png"}

    def test_and_is_intersection(self, mod):
        groups = [{"a.png", "b.png"}, {"b.png", "c.png"}]
        assert mod.combine_sets(groups, "and") == {"b.png"}

    def test_and_with_disjoint_is_empty(self, mod):
        groups = [{"a.png"}, {"b.png"}]
        assert mod.combine_sets(groups, "and") == set()

    def test_single_group_both_modes_identical(self, mod):
        groups = [{"a", "b", "c"}]
        assert mod.combine_sets(groups, "and") == {"a", "b", "c"}
        assert mod.combine_sets(groups, "or") == {"a", "b", "c"}

    def test_unknown_mode_falls_back_to_or(self, mod):
        groups = [{"a"}, {"b"}]
        assert mod.combine_sets(groups, "xyz") == {"a", "b"}


class TestLoadGroups:
    def test_reads_tags_and_albums_from_settings(self, mod, monkeypatch):
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        monkeypatch.setitem(user_setting_dict, "image_tags", {"cats": ["a.png"]})
        monkeypatch.setitem(user_setting_dict, "albums", {"trip": ["b.png"]})
        assert mod.TagFilterDialog._load_tags() == {"cats": ["a.png"]}
        assert mod.TagFilterDialog._load_albums() == {"trip": ["b.png"]}

    @pytest.mark.parametrize("stored", [None, {}])
    def test_missing_or_empty_gives_empty_dict(self, mod, monkeypatch, stored):
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        for key in ("image_tags", "albums"):
            if stored is None:
                monkeypatch.delitem(user_setting_dict, key, raising=False)
            else:
                monkeypatch.setitem(user_setting_dict, key, stored)
        assert mod.TagFilterDialog._load_tags() == {}
        assert mod.TagFilterDialog._load_albums() == {}


def test_the_tag_and_album_submenus_list_what_exists_when_opened(qapp):
    """They were built once at start-up, so a tag added later was missing until a restart."""
    from types import SimpleNamespace

    from PySide6.QtWidgets import QMainWindow

    from Imervue.menu import filter_menu
    from Imervue.user_settings import tags
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    window = QMainWindow()
    window.viewer = SimpleNamespace()
    user_setting_dict["albums"] = {}
    try:
        menu = filter_menu.build_filter_menu(window)
        by_tag = next(a.menu() for a in menu.actions() if a.menu() and "Tag" in a.text())
        assert [a.text() for a in by_tag.actions()] == ["(No tags)"]
        tags.add_tag("sunset", "C:/p/a.jpg")
        by_tag.aboutToShow.emit()
        assert [a.text() for a in by_tag.actions()] == ["sunset  (1)"]
        tags.create_album("Trip")
        by_album = next(a.menu() for a in menu.actions() if a.menu() and "Album" in a.text())
        by_album.aboutToShow.emit()
        assert any(a.text().startswith("Trip") for a in by_album.actions())
    finally:
        window.deleteLater()
