"""Tests for the support-bundle generator."""
from __future__ import annotations

import json
import zipfile

from Imervue.system.error_report import (
    _SENSITIVE_KEYS,
    _next_free_path,
    build_report,
    collect_system_info,
    sanitise_settings,
)
from Imervue.user_settings.user_setting_dict import user_setting_dict


# ---------------------------------------------------------------------------
# Sanitisation
# ---------------------------------------------------------------------------


def test_sanitise_strips_personal_data():
    raw = {
        "language": "English",
        "user_recent_folders": ["/home/me/secret"],
        "bookmarks": ["/home/me/photo.jpg"],
        "image_ratings": {"/some/path": 5},
        "macros": [{"name": "fast"}],
        "window_geometry": "AAAAAA==",
    }
    out = sanitise_settings(raw)
    assert out == {"language": "English"}


def test_sanitise_passes_through_safe_keys():
    """Anything not in the sensitive set is preserved verbatim."""
    raw = {
        "language": "English",
        "theme": "dracula",
        "ui_scale_percent": 120,
        "vram_limit_mb": 4096,
        "stack_raw_jpeg_pairs": True,
    }
    assert sanitise_settings(raw) == raw


def test_sensitive_keyset_is_frozen():
    """_SENSITIVE_KEYS is the contract — assert its members so accidental
    deletes show up as a test failure."""
    expected = {
        "user_recent_folders",
        "user_recent_images",
        "user_last_folder",
        "bookmarks",
        "image_ratings",
        "image_favorites",
        "image_color_labels",
        "macros",
        "macro_last_name",
        "external_editors",
        "window_geometry",
        "window_state",
    }
    assert expected.issubset(_SENSITIVE_KEYS)


# ---------------------------------------------------------------------------
# System info
# ---------------------------------------------------------------------------


def test_collect_system_info_has_required_keys():
    info = collect_system_info()
    for key in (
        "imervue_version", "python", "platform",
        "is_frozen", "report_generated_at",
    ):
        assert key in info


def test_collect_system_info_is_jsonable():
    info = collect_system_info()
    # Must round-trip through JSON without TypeError
    text = json.dumps(info)
    assert json.loads(text) == info


# ---------------------------------------------------------------------------
# Filename collision handling
# ---------------------------------------------------------------------------


def test_next_free_path_returns_input_when_not_taken(tmp_path):
    path = tmp_path / "report.zip"
    assert _next_free_path(path) == path


def test_next_free_path_appends_counter_on_collision(tmp_path):
    path = tmp_path / "report.zip"
    path.write_bytes(b"x")
    out = _next_free_path(path)
    assert out == tmp_path / "report-1.zip"


def test_next_free_path_skips_existing_counters(tmp_path):
    (tmp_path / "report.zip").write_bytes(b"x")
    (tmp_path / "report-1.zip").write_bytes(b"x")
    (tmp_path / "report-2.zip").write_bytes(b"x")
    out = _next_free_path(tmp_path / "report.zip")
    assert out == tmp_path / "report-3.zip"


# ---------------------------------------------------------------------------
# Bundle builder (end-to-end)
# ---------------------------------------------------------------------------


def test_build_report_produces_zip_with_expected_files(tmp_path):
    user_setting_dict["language"] = "English"
    user_setting_dict["bookmarks"] = ["/secret/path"]
    user_setting_dict["image_favorites"] = {"/secret/photo.jpg"}

    out_path = tmp_path / "bundle.zip"
    result = build_report(out_path)
    assert result == out_path
    assert out_path.exists()

    with zipfile.ZipFile(out_path) as zf:
        names = set(zf.namelist())
        assert "system_info.json" in names
        assert "user_settings_sanitised.json" in names
        # Personal data must NOT be in the bundle
        settings_text = zf.read("user_settings_sanitised.json").decode("utf-8")
    assert "/secret/path" not in settings_text
    assert "/secret/photo.jpg" not in settings_text


def test_build_report_handles_set_in_settings(tmp_path):
    """``set`` values used internally must not crash the JSON encoder."""
    user_setting_dict["theme"] = "nord"
    user_setting_dict["image_favorites"] = {"a", "b"}  # set, not list

    out_path = tmp_path / "bundle.zip"
    build_report(out_path)
    # Just opening the zip without raising is enough — the sanitise pass
    # drops `image_favorites` anyway, but the coercion path runs first.
    with zipfile.ZipFile(out_path) as zf:
        zf.namelist()


def test_build_report_does_not_overwrite_existing(tmp_path):
    target = tmp_path / "bundle.zip"
    target.write_bytes(b"existing")
    out = build_report(target)
    # Build should land at bundle-1.zip, leaving the existing untouched
    assert out != target
    assert target.read_bytes() == b"existing"


# ---------------------------------------------------------------------------
# Credentials nested anywhere in the settings are masked
# ---------------------------------------------------------------------------

_FAKE_TOKEN = "fake-webhook-token-for-tests"  # noqa: S105 - test fixture, not a credential
_FAKE_OAUTH = "oauth:fake-twitch-token-for-tests"  # noqa: S105 - test fixture


def test_credential_key_names():
    from Imervue.system.error_report import is_credential_key
    for name in ("webhook_token", "obs_password", "twitch_oauth", "api_key",
                 "openai_api_key", "imgur_client_id", "secret", "token", "bearer_token"):
        assert is_credential_key(name), name
    for name in ("token_rename_template", "tokens_used", "client_idle", "language",
                 "passwordless", "theme"):
        assert not is_credential_key(name), name


def test_nested_credentials_are_redacted_but_keys_stay():
    from Imervue.system.error_report import REDACTED
    raw = {
        "language": "English",
        "desktop_pet": {"webhook_token": _FAKE_TOKEN, "twitch_oauth": _FAKE_OAUTH,
                        "obs_password": "", "scale": 1.5},
        "profiles": [{"name": "work", "api_key": "k-123"}],
        "token_rename_template": "{date}_{n}",
    }
    out = sanitise_settings(raw)
    assert out["desktop_pet"] == {"webhook_token": REDACTED, "twitch_oauth": REDACTED,
                                  "obs_password": "", "scale": 1.5}
    assert out["profiles"] == [{"name": "work", "api_key": REDACTED}]
    assert out["token_rename_template"] == "{date}_{n}"  # noqa: S105 - not a secret
    assert raw["desktop_pet"]["webhook_token"] == _FAKE_TOKEN   # input untouched


def test_build_report_never_contains_pet_credentials(tmp_path):
    user_setting_dict["desktop_pet"] = {"webhook_token": _FAKE_TOKEN, "twitch_oauth": _FAKE_OAUTH}
    out_path = tmp_path / "bundle.zip"
    build_report(out_path)
    with zipfile.ZipFile(out_path) as zf:
        blob = b"".join(zf.read(name) for name in zf.namelist())
    assert _FAKE_TOKEN.encode() not in blob
    assert _FAKE_OAUTH.encode() not in blob


def test_the_bundle_carries_this_run_and_the_previous_run_log(tmp_path, monkeypatch):
    """A crash's traceback is in the previous run's log; the bundle had only the current one."""
    from Imervue.system import error_report, log_setup
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "imervue.log").write_text("now running", encoding="utf-8")
    (logs / "imervue.previous.log").write_text("Traceback: crashed last time", encoding="utf-8")
    monkeypatch.setattr(log_setup, "current_log_file", lambda: logs / "imervue.log")
    assert error_report.log_files() == [("imervue.log", logs / "imervue.log"),
                                        ("imervue.previous.log", logs / "imervue.previous.log")]
    out = build_report(tmp_path / "bundle.zip")
    with zipfile.ZipFile(out) as zf:
        assert zf.read("imervue.log").decode() == "now running"
        assert "crashed last time" in zf.read("imervue.previous.log").decode()


def test_a_missing_previous_log_is_left_out(tmp_path, monkeypatch):
    from Imervue.system import log_setup
    (tmp_path / "imervue.log").write_text("only this run", encoding="utf-8")
    monkeypatch.setattr(log_setup, "current_log_file", lambda: tmp_path / "imervue.log")
    out = build_report(tmp_path / "bundle.zip")
    with zipfile.ZipFile(out) as zf:
        assert "imervue.previous.log" not in zf.namelist()


def test_the_help_menu_asks_where_to_save_and_offers_the_folder(qapp, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from PySide6.QtWidgets import QFileDialog

    from Imervue.menu import tip_menu
    calls: list = []
    toast = SimpleNamespace(success=lambda text, action=None: calls.append((text, action)),
                            error=lambda text: calls.append(("error", text)))
    ui = SimpleNamespace(toast=toast)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: ("", ""))
    tip_menu._generate_error_report(ui)                  # cancelled: nothing written
    assert calls == [] and not list(tmp_path.glob("*.zip"))
    target = tmp_path / "mine.zip"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    tip_menu._generate_error_report(ui)
    (text, (label, _reveal)), = calls
    assert target.exists() and str(target) in text and label == "Show in Folder"
