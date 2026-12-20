"""Tests for the Preferences dialog — Phase 34d.

Covers:

* ``restore_defaults`` resets every widget to the documented baseline.
* Cancel after Restore Defaults persists nothing (transactional).
* OK persists every value through ``user_setting_dict``.
"""
from __future__ import annotations

import pytest

from Imervue.gui.preferences_dialog import (
    UI_SCALE_DEFAULT_PERCENT,
    VRAM_DEFAULT_MB,
    PreferencesDialog,
)
from Imervue.system.themes import DEFAULT_THEME_NAME
from Imervue.user_settings.user_setting_dict import user_setting_dict


@pytest.fixture(autouse=True)
def _reset_user_settings():
    """Strip every key the dialog touches before and after each test
    so the tests are independent."""
    keys = ("vram_limit_auto", "vram_limit_mb", "ui_scale_percent", "theme",
            "filmstrip_enabled", "image_transition_enabled",
            "smooth_navigation_enabled", "puppet_tab_enabled", "desktop_pet_tab_enabled")
    for k in keys:
        user_setting_dict.pop(k, None)
    yield
    for k in keys:
        user_setting_dict.pop(k, None)


def test_restore_defaults_resets_every_field(qapp):
    user_setting_dict["vram_limit_auto"] = False
    user_setting_dict["vram_limit_mb"] = 4096
    user_setting_dict["ui_scale_percent"] = 175
    user_setting_dict["theme"] = "anything-else"
    dlg = PreferencesDialog()
    try:
        dlg.restore_defaults()
        assert dlg._auto_vram.isChecked()           # noqa: SLF001
        assert dlg._vram_spin.value() == VRAM_DEFAULT_MB    # noqa: SLF001
        assert not dlg._vram_spin.isEnabled()       # noqa: SLF001
        assert dlg._ui_scale_spin.value() == UI_SCALE_DEFAULT_PERCENT   # noqa: SLF001
        assert dlg._theme_combo.currentData() == DEFAULT_THEME_NAME     # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_restore_defaults_then_cancel_persists_nothing(qapp):
    """Hitting Restore Defaults is purely cosmetic until OK confirms it.
    The dialog must therefore not write to ``user_setting_dict`` until
    the user clicks OK — Cancel after Restore should leave existing
    values intact on disk."""
    user_setting_dict["vram_limit_auto"] = False
    user_setting_dict["vram_limit_mb"] = 4096
    dlg = PreferencesDialog()
    try:
        dlg.restore_defaults()
        dlg.reject()
        # The original (non-default) values should still be in place —
        # restore_defaults touched the widgets, but reject discarded the form.
        assert user_setting_dict["vram_limit_auto"] is False
        assert user_setting_dict["vram_limit_mb"] == 4096
    finally:
        dlg.deleteLater()


def test_accept_persists_every_field(qapp):
    dlg = PreferencesDialog()
    try:
        dlg._auto_vram.setChecked(False)            # noqa: SLF001
        dlg._vram_spin.setValue(2048)               # noqa: SLF001
        dlg._ui_scale_spin.setValue(125)            # noqa: SLF001
        dlg._theme_combo.setCurrentIndex(0)         # noqa: SLF001
        dlg._accept()                               # noqa: SLF001
        assert user_setting_dict["vram_limit_auto"] is False
        assert user_setting_dict["vram_limit_mb"] == 2048
        assert user_setting_dict["ui_scale_percent"] == 125
        assert user_setting_dict["theme"] == dlg._theme_combo.itemData(0)   # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_accept_persists_browsing_flags(qapp):
    dlg = PreferencesDialog()
    try:
        dlg._filmstrip_check.setChecked(False)      # noqa: SLF001
        dlg._transition_check.setChecked(False)     # noqa: SLF001
        dlg._smooth_nav_check.setChecked(True)      # noqa: SLF001
        dlg._accept()                               # noqa: SLF001
        assert user_setting_dict["filmstrip_enabled"] is False
        assert user_setting_dict["image_transition_enabled"] is False
        assert user_setting_dict["smooth_navigation_enabled"] is True
    finally:
        dlg.deleteLater()


def test_restore_defaults_resets_browsing_flags(qapp):
    dlg = PreferencesDialog()
    try:
        dlg._filmstrip_check.setChecked(False)      # noqa: SLF001
        dlg._transition_check.setChecked(False)     # noqa: SLF001
        dlg._smooth_nav_check.setChecked(True)      # noqa: SLF001
        dlg.restore_defaults()
        assert dlg._filmstrip_check.isChecked() is True     # noqa: SLF001
        assert dlg._transition_check.isChecked() is True    # noqa: SLF001
        assert dlg._smooth_nav_check.isChecked() is False   # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_button_box_includes_restore_defaults(qapp):
    """Sanity check: the standard-button enum includes RestoreDefaults
    so the user has a discoverable trigger for the new method."""
    from PySide6.QtWidgets import QDialogButtonBox
    dlg = PreferencesDialog()
    try:
        # Find the embedded QDialogButtonBox — Qt names it the only
        # one in the dialog so a class-based query is safe.
        boxes = dlg.findChildren(QDialogButtonBox)
        assert boxes
        button = boxes[0].button(QDialogButtonBox.StandardButton.RestoreDefaults)
        assert button is not None
    finally:
        dlg.deleteLater()


def test_the_puppet_and_pet_are_no_longer_preferences(qapp):
    """They open from Extra Tools > Workspaces now; an old on/off setting is left alone."""
    user_setting_dict["puppet_tab_enabled"] = False
    dlg = PreferencesDialog()
    try:
        assert not hasattr(dlg, "_puppet_tab_check")
        assert not hasattr(dlg, "_pet_tab_check")
        dlg._accept()                                       # noqa: SLF001
        assert user_setting_dict["puppet_tab_enabled"] is False
        assert "desktop_pet_tab_enabled" not in user_setting_dict
    finally:
        dlg.deleteLater()


def test_ask_again_clears_the_skipped_confirmations(qapp):
    from Imervue.gui.dialog_rows import SKIPPED_CONFIRMATIONS_KEY, confirmation_skipped
    user_setting_dict[SKIPPED_CONFIRMATIONS_KEY] = ["modify_overwrite_original", "other"]
    dlg = PreferencesDialog()
    try:
        button = dlg._reset_confirmations_btn  # noqa: SLF001
        assert button.isEnabled()
        assert "2" in button.text()
        button.click()
        assert not confirmation_skipped("modify_overwrite_original")
        assert not button.isEnabled()
        assert "0" in button.text()
    finally:
        dlg.deleteLater()


def test_ask_again_is_disabled_when_nothing_is_skipped(qapp):
    dlg = PreferencesDialog()
    try:
        assert not dlg._reset_confirmations_btn.isEnabled()  # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_the_hover_preview_can_be_turned_off_and_delayed(qapp):
    from Imervue.gui.hover_preview import HOVER_DELAY_KEY, HOVER_ENABLED_KEY
    dlg = PreferencesDialog()
    try:
        assert dlg._hover_check.isChecked() and dlg._hover_delay_spin.value() == 500  # noqa: SLF001
        dlg._hover_check.setChecked(False)                    # noqa: SLF001
        assert not dlg._hover_delay_spin.isEnabled()          # noqa: SLF001
        dlg._hover_delay_spin.setValue(1200)                  # noqa: SLF001
        dlg._accept()                                         # noqa: SLF001
        assert user_setting_dict[HOVER_ENABLED_KEY] is False
        assert user_setting_dict[HOVER_DELAY_KEY] == 1200
        dlg.restore_defaults()
        assert dlg._hover_check.isChecked() and dlg._hover_delay_spin.value() == 500  # noqa: SLF001
    finally:
        dlg.deleteLater()


# --- sections, search and the live theme ---------------------------------------------

@pytest.mark.parametrize(("query", "texts", "expected"), [
    ("", ["anything"], True), ("vram", ["VRAM limit:"], True),
    ("hover", ["Show a larger preview when resting on a thumbnail"], False),
    ("theme", ["T&heme"], True),            # a menu accelerator does not split the word
])
def test_text_matches(query, texts, expected):
    from Imervue.gui.preferences_search import text_matches
    assert text_matches(query, texts) is expected


def _visible_rows(dlg):
    return {box.title(): [r for r in range(form.rowCount()) if form.isRowVisible(r)]
            for box, form in dlg._sections if not box.isHidden()}  # noqa: SLF001


def test_search_narrows_rows_and_sections(qapp):
    dlg = PreferencesDialog()
    try:
        titles = [box.title() for box, _form in dlg._sections]  # noqa: SLF001
        assert titles == ["Performance", "Interface", "Theme", "Browsing", "Confirmations"]
        dlg._search.setText("filmstrip")  # noqa: SLF001
        shown = _visible_rows(dlg)
        assert list(shown) == ["Browsing"] and len(shown["Browsing"]) == 1
        dlg._search.setText("browsing")   # noqa: SLF001 - a section title keeps every row
        form = next(f for b, f in dlg._sections if b.title() == "Browsing")  # noqa: SLF001
        assert _visible_rows(dlg)["Browsing"] == list(range(form.rowCount()))
        dlg._search.setText("")  # noqa: SLF001
        assert all(not box.isHidden() for box, _f in dlg._sections)  # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_the_theme_applies_at_once_and_cancel_puts_it_back(qapp, monkeypatch):
    from Imervue.system import themes
    applied: list = []
    monkeypatch.setattr(themes, "apply_theme", lambda app, name: applied.append(name) or name)
    dlg = PreferencesDialog()
    try:
        start = dlg._theme_combo.currentData()  # noqa: SLF001
        other = next(dlg._theme_combo.itemData(i) for i in range(dlg._theme_combo.count())  # noqa: SLF001
                     if dlg._theme_combo.itemData(i) != start)  # noqa: SLF001
        dlg._theme_combo.setCurrentIndex(dlg._theme_combo.findData(other))  # noqa: SLF001
        assert applied == [other]
        dlg.reject()
        assert applied == [other, start]
    finally:
        dlg.deleteLater()


def test_cancel_without_a_theme_change_applies_nothing(qapp, monkeypatch):
    from Imervue.system import themes
    applied: list = []
    monkeypatch.setattr(themes, "apply_theme", lambda app, name: applied.append(name))
    dlg = PreferencesDialog()
    try:
        dlg.reject()
        assert applied == []
    finally:
        dlg.deleteLater()


# ---------------------------------------------------------------------------
# The RAW+JPEG stacking and clipboard settings are gathered here too
# ---------------------------------------------------------------------------

def test_stacking_is_saved_from_preferences(qapp):
    user_setting_dict.pop("stack_raw_jpeg_pairs", None)
    dlg = PreferencesDialog()
    try:
        assert not dlg._stack_check.isChecked()
        assert not dlg._clipboard_check.isEnabled()        # no window, no monitor
        dlg._stack_check.setChecked(True)
        dlg._accept()
        assert user_setting_dict["stack_raw_jpeg_pairs"] is True
    finally:
        dlg.deleteLater()


def test_clipboard_monitor_follows_preferences(qapp, monkeypatch):
    from types import SimpleNamespace

    class _Monitor:
        def __init__(self):
            self.enabled = False

        def is_enabled(self):
            return self.enabled

        def set_enabled(self, value):
            self.enabled = value

    # The dialog reads the window it was opened from; give it one without
    # parenting it to a transient widget.
    host = SimpleNamespace(clipboard_monitor=_Monitor())
    monkeypatch.setattr(PreferencesDialog, "parent", lambda self: host)
    dlg = PreferencesDialog()
    again = None
    try:
        assert dlg._clipboard_check.isEnabled() and not dlg._clipboard_check.isChecked()
        dlg._clipboard_check.setChecked(True)
        dlg._accept()
        assert host.clipboard_monitor.enabled is True
        again = PreferencesDialog()
        assert again._clipboard_check.isChecked()
        again.restore_defaults()
        assert not again._clipboard_check.isChecked() and not again._stack_check.isChecked()
    finally:
        dlg.deleteLater()
        if again is not None:
            again.deleteLater()
