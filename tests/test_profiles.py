"""Tests for the profile changes split out of the settings module."""
from __future__ import annotations

import json

from Imervue.user_settings import profiles
from Imervue.user_settings import user_setting_dict as settings


def test_the_settings_module_still_offers_the_profile_changes():
    for name in ("create_profile", "delete_profile", "rename_profile", "switch_profile"):
        assert getattr(settings, name) is getattr(profiles, name)


def test_profiles_payload_needs_a_multi_profile_file(tmp_path):
    path = tmp_path / "settings.json"
    assert profiles._profiles_payload(path) is None
    path.write_text(json.dumps({"language": "English"}), encoding="utf-8")
    assert profiles._profiles_payload(path) is None
    path.write_text("not json", encoding="utf-8")
    assert profiles._profiles_payload(path) is None
    container = {"current_profile": "default", "profiles": {"default": {}}}
    path.write_text(json.dumps(container), encoding="utf-8")
    assert profiles._profiles_payload(path) == container


def test_renamable_rules():
    assert profiles._renamable("a", "b", ["a"])
    assert not profiles._renamable("a", "", ["a"])
    assert not profiles._renamable("a", "a", ["a"])
    assert not profiles._renamable("a", "b", ["a", "b"])
    assert not profiles._renamable("x", "b", ["a"])


def test_a_patched_save_in_the_settings_module_is_honoured(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "_user_settings_path", lambda: path)
    monkeypatch.setitem(settings._profile_state, "available", ["default"])
    monkeypatch.setitem(settings._profile_state, "current", "default")
    calls = []
    monkeypatch.setattr(settings, "_save_settings", lambda p, payload: calls.append(p) or False)
    assert not profiles.create_profile("client")
    assert calls and settings._profile_state["available"] == ["default"]


def test_an_unknown_name_is_still_an_attribute_error():
    import pytest
    with pytest.raises(AttributeError, match="no_such_name"):
        _ = settings.no_such_name
