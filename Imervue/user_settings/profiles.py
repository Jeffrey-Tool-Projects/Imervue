"""Create, delete, rename and switch settings profiles.

Split out of :mod:`Imervue.user_settings.user_setting_dict`, which keeps the
settings dictionary, its debounced save and the file I/O; that module still
re-exports these functions. Every call goes through the module object
(``_store.read_json``, ``_store._save_settings`` …) at call time, so a test or
a caller that replaces one of them there is honoured here too.

Each change first saves the active profile, then rewrites the multi-profile
file; the in-memory profile list changes only once the file was written.
"""
from __future__ import annotations

from pathlib import Path

from Imervue.user_settings import user_setting_dict as _store


def _saved_current(path: Path) -> bool:
    """Drop a pending debounced save and write the active profile now."""
    _store.cancel_pending_save()
    return _store._save_current_profile(path)


def _profiles_payload(path: Path) -> dict | None:
    """The settings file as a multi-profile container, or None when it is not one."""
    if not path.exists():
        return None
    payload = _store.read_json(str(path))
    if not isinstance(payload, dict) or "profiles" not in payload:
        return None
    return payload


def create_profile(name: str, copy_from_current: bool = False) -> bool:
    """Create a new profile. Empty by default; ``copy_from_current`` clones the active one."""
    state = _store._profile_state
    with _store._lock:
        name = (name or "").strip()
        if not name or name in state["available"]:
            return False
        path = _store._user_settings_path()
        if not _saved_current(path):
            return False
        payload = _profiles_payload(path) or {
            "current_profile": _store.current_profile(), "profiles": {}}
        payload["profiles"][name] = dict(_store.user_setting_dict) if copy_from_current else {}
        if not _store._save_settings(path, payload):
            return False
        state["available"].append(name)
        return True


def delete_profile(name: str) -> bool:
    """Remove a profile from disk. The default + active profiles cannot be deleted."""
    state = _store._profile_state
    with _store._lock:
        if name in (_store.DEFAULT_PROFILE, _store.current_profile()):
            return False
        if name not in state["available"]:
            return False
        path = _store._user_settings_path()
        if not _saved_current(path):
            return False
        payload = _profiles_payload(path)
        if payload is not None:
            payload["profiles"].pop(name, None)
            if not _store._save_settings(path, payload):
                return False
        state["available"].remove(name)
        return True


def _renamable(old: str, new: str, available: list[str]) -> bool:
    return bool(new) and new not in available and old in available and old != new


def rename_profile(old: str, new: str) -> bool:
    """Rename ``old`` to ``new``. Default and active profiles can be renamed."""
    state = _store._profile_state
    with _store._lock:
        new = (new or "").strip()
        if not _renamable(old, new, state["available"]):
            return False
        path = _store._user_settings_path()
        if not _saved_current(path):
            return False
        payload = _profiles_payload(path)
        if payload is None or old not in payload["profiles"]:
            return False
        payload["profiles"][new] = payload["profiles"].pop(old)
        if payload.get("current_profile") == old:
            payload["current_profile"] = new
        if not _store._save_settings(path, payload):
            return False
        state["current"] = payload["current_profile"]
        available = state["available"]
        available[available.index(old)] = new
        return True


def switch_profile(name: str) -> bool:
    """Activate ``name``: persist the current profile, load the new one's data."""
    state = _store._profile_state
    with _store._lock:
        if name not in state["available"]:
            return False
        if name == _store.current_profile():
            return True
        path = _store._user_settings_path()
        if not _saved_current(path):
            return False
        payload = _profiles_payload(path)
        if payload is None:
            return False
        new_data = payload["profiles"].get(name, {})
        if not isinstance(new_data, dict):
            new_data = {}
        payload["current_profile"] = name
        if not _store._save_settings(path, payload):
            return False
        _store.user_setting_dict.clear()
        _store.user_setting_dict.update(new_data)
        state["current"] = name
        return True
