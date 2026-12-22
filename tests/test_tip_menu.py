"""Tests for the Help menu's report and cheat-sheet commands in ``tip_menu``."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QFileDialog

from Imervue.menu import tip_menu


class _Toast:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []
        self.actions: list = []

    def info(self, text):
        self.calls.append(("info", text))

    def success(self, text, action=None):
        self.calls.append(("success", text))
        self.actions.append(action)

    def error(self, text):
        self.calls.append(("error", text))


@pytest.fixture
def ui():
    return SimpleNamespace(toast=_Toast())


@pytest.fixture(autouse=True)
def _english(monkeypatch):
    monkeypatch.setattr(tip_menu.language_wrapper, "language_word_dict", {})


def _save_to(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, **_k: (str(path), ""))


def test_cheat_sheet_saved(qapp, ui, monkeypatch, tmp_path):
    out = tmp_path / "keys.pdf"
    _save_to(monkeypatch, out)
    tip_menu._export_cheat_sheet(ui)  # noqa: SLF001
    assert ui.toast.calls == [("info", f"Cheat sheet saved to {out}")]
    assert out.read_bytes().startswith(b"%PDF-")


def test_cheat_sheet_unwritable_target_reports_failure(qapp, ui, monkeypatch, tmp_path):
    out = tmp_path / "missing_dir" / "keys.pdf"
    _save_to(monkeypatch, out)
    tip_menu._export_cheat_sheet(ui)  # noqa: SLF001
    ((kind, text),) = ui.toast.calls
    assert kind == "error" and text.startswith("Export failed: ") and "missing_dir" in text


def test_cheat_sheet_cancelled_does_nothing(qapp, ui, monkeypatch):
    _save_to(monkeypatch, "")
    tip_menu._export_cheat_sheet(ui)  # noqa: SLF001
    assert ui.toast.calls == []


def test_cheat_sheet_unexpected_error_propagates(qapp, ui, monkeypatch, tmp_path):
    from Imervue.export import cheat_sheet

    def boom(*_a):
        raise RuntimeError("bug")

    _save_to(monkeypatch, tmp_path / "keys.pdf")
    monkeypatch.setattr(cheat_sheet, "generate_cheat_sheet", boom)
    with pytest.raises(RuntimeError):
        tip_menu._export_cheat_sheet(ui)  # noqa: SLF001
    assert ui.toast.calls == []


def _report_outcome(monkeypatch, outcome):
    from PySide6.QtWidgets import QFileDialog

    from Imervue.system import error_report

    def fake_build(_chosen):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(error_report, "build_report", fake_build)
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda *_a, **_k: ("C:/reports/r.zip", "ZIP (*.zip)"))


def test_error_report_saved(ui, monkeypatch):
    _report_outcome(monkeypatch, "C:/reports/r.zip")
    tip_menu._generate_error_report(ui)  # noqa: SLF001
    assert ui.toast.calls == [("success", "Support bundle saved to C:/reports/r.zip")]
    assert ui.toast.actions[-1][0] == "Show in Folder"


@pytest.mark.parametrize("exc", [OSError("disk full"), ValueError("bad settings")])
def test_error_report_failure_is_toasted(ui, monkeypatch, exc):
    _report_outcome(monkeypatch, exc)
    tip_menu._generate_error_report(ui)  # noqa: SLF001
    assert ui.toast.calls == [("error", f"Report failed: {exc}")]


def test_error_report_unexpected_error_propagates(ui, monkeypatch):
    _report_outcome(monkeypatch, RuntimeError("bug"))
    with pytest.raises(RuntimeError):
        tip_menu._generate_error_report(ui)  # noqa: SLF001


# ---------------------------------------------------------------------------
# The Keyboard tab shows the keys as bound now
# ---------------------------------------------------------------------------

@pytest.fixture
def restore_bindings():
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    yield
    shortcut_manager.reset_to_defaults()


def test_keys_text():
    from Imervue.menu.tip_menu import keys_text
    keys = {"a": "A", "b": "Shift+B", "none": ""}
    assert keys_text("Esc", keys.get) == "Esc"
    assert keys_text(("a",), keys.get) == "A"
    assert keys_text(("a", "b"), keys.get) == "A  /  Shift+B"
    assert keys_text(("none", "b"), keys.get) == "Shift+B"
    assert keys_text(("none",), keys.get) == "\u2013"


def test_every_named_action_is_a_remappable_one():
    from Imervue.gui.shortcut_settings_dialog import DEFAULT_SHORTCUTS
    from Imervue.menu.tip_menu import KEYBOARD_ROWS
    named = {action for spec, _tip in KEYBOARD_ROWS if isinstance(spec, tuple) for action in spec}
    assert named <= set(DEFAULT_SHORTCUTS)


def test_the_tab_follows_a_remap(qapp, restore_bindings):
    from PySide6.QtCore import Qt

    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    from Imervue.menu.tip_menu import _keyboard_shortcuts
    rows = dict((tip, keys) for keys, tip in _keyboard_shortcuts())
    assert rows["keyboard_f_tip"] == "F"
    shortcut_manager.set_key("fullscreen", Qt.Key.Key_F11.value, 0)
    rows = dict((tip, keys) for keys, tip in _keyboard_shortcuts())
    assert rows["keyboard_f_tip"] == "F11"
    assert rows["keyboard_control_esc_tip"] == "Esc"        # a fixed key stays as written


def test_the_mouse_page_names_each_action_in_words(monkeypatch):
    """The page used to show the string keys (``tip_mouse_middle``) themselves."""
    from Imervue.multi_language.english import english_word_dict
    names = [name for name, _key in tip_menu._mouse_shortcuts({})]  # noqa: SLF001
    assert names == ["Middle Button", "Left Click", "Left Drag", "Right Click", "Wheel"]
    translated = tip_menu._mouse_shortcuts({"tip_mouse_scroll": "滾輪"})  # noqa: SLF001
    assert translated[-1][0] == "滾輪"
    assert all(key in english_word_dict for _name, key in translated)
