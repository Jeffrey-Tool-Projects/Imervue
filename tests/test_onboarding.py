"""Tests for the onboarding tour registry and dialog."""
from __future__ import annotations

from Imervue.system.onboarding import (
    ONBOARDING_STEPS,
    OnboardingStep,
    step_count,
)
from Imervue.user_settings.user_setting_dict import user_setting_dict


# ---------------------------------------------------------------------------
# Step registry
# ---------------------------------------------------------------------------


def test_steps_exist():
    assert step_count() >= 1
    assert step_count() == len(ONBOARDING_STEPS)


def test_each_step_has_title_and_body():
    for step in ONBOARDING_STEPS:
        assert isinstance(step, OnboardingStep)
        assert step.title_key
        assert step.title_fallback
        assert step.body_key
        assert step.body_fallback


def test_keys_are_unique():
    """Title and body keys should be unique so the dialog never reuses a string."""
    title_keys = [s.title_key for s in ONBOARDING_STEPS]
    body_keys = [s.body_key for s in ONBOARDING_STEPS]
    assert len(title_keys) == len(set(title_keys))
    assert len(body_keys) == len(set(body_keys))


# ---------------------------------------------------------------------------
# Dialog (Qt)
# ---------------------------------------------------------------------------


def test_dialog_starts_on_first_step(qapp):
    from Imervue.gui.onboarding_dialog import OnboardingDialog
    dlg = OnboardingDialog()
    first = ONBOARDING_STEPS[0]
    # Title shows the first step's fallback when no translation is loaded
    assert dlg._title_label.text() in (first.title_fallback,
                                       first.title_key)


def test_dialog_back_disabled_at_start(qapp):
    from Imervue.gui.onboarding_dialog import OnboardingDialog
    dlg = OnboardingDialog()
    assert dlg._back_btn.isEnabled() is False


def test_dialog_advances_with_next(qapp):
    from Imervue.gui.onboarding_dialog import OnboardingDialog
    dlg = OnboardingDialog()
    initial = dlg._index
    dlg._go_next()
    assert dlg._index == initial + 1
    assert dlg._back_btn.isEnabled() is True


def test_dialog_back_returns_to_previous(qapp):
    from Imervue.gui.onboarding_dialog import OnboardingDialog
    dlg = OnboardingDialog()
    dlg._go_next()
    dlg._go_back()
    assert dlg._index == 0


def test_dialog_finish_marks_completed(qapp, monkeypatch):
    from Imervue.gui.onboarding_dialog import OnboardingDialog, _COMPLETED_KEY
    user_setting_dict.pop(_COMPLETED_KEY, None)
    dlg = OnboardingDialog()
    # Skip ahead to the last step then advance to "finish"
    dlg._index = step_count() - 1
    accepted = {"value": False}
    monkeypatch.setattr(dlg, "accept",
                        lambda: accepted.update(value=True))
    dlg._go_next()
    assert accepted["value"] is True
    assert user_setting_dict.get(_COMPLETED_KEY) is True


def test_skip_marks_completed(qapp, monkeypatch):
    from Imervue.gui.onboarding_dialog import OnboardingDialog, _COMPLETED_KEY
    user_setting_dict.pop(_COMPLETED_KEY, None)
    dlg = OnboardingDialog()
    dlg._skip()
    assert dlg.result() == OnboardingDialog.DialogCode.Rejected
    assert user_setting_dict.get(_COMPLETED_KEY) is True
    dlg.deleteLater()


def test_closing_with_esc_or_the_title_bar_counts_as_seen(qapp):
    """Only Skip marked the tour seen, so closing it any other way brought it back every launch."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from Imervue.gui.onboarding_dialog import OnboardingDialog, _COMPLETED_KEY
    user_setting_dict.pop(_COMPLETED_KEY, None)
    dlg = OnboardingDialog()
    dlg.show()
    QTest.keyClick(dlg, Qt.Key.Key_Escape)
    assert user_setting_dict.get(_COMPLETED_KEY) is True
    user_setting_dict.pop(_COMPLETED_KEY, None)
    dlg.show()
    dlg.close()
    assert user_setting_dict.get(_COMPLETED_KEY) is True
    dlg.deleteLater()


def test_the_view_step_matches_how_a_tile_opens():
    """It said "Double-click a tile"; a single click opens one."""
    view = next(step for step in ONBOARDING_STEPS if step.body_key == "onboarding_step_view_body")
    assert "Double-click" not in view.body_fallback


def test_the_tour_mentions_paint_and_video_edit():
    bodies = " ".join(step.body_fallback for step in ONBOARDING_STEPS)
    assert "Paint" in bodies and "Video Edit" in bodies


# ---------------------------------------------------------------------------
# Auto-popup gating
# ---------------------------------------------------------------------------


def test_show_onboarding_skips_when_completed(qapp, monkeypatch):
    from Imervue.gui import onboarding_dialog as mod
    user_setting_dict[mod._COMPLETED_KEY] = True
    called = {"value": False}
    monkeypatch.setattr(mod.OnboardingDialog, "exec",
                        lambda self: called.update(value=True))
    shown = mod.show_onboarding_if_first_run()
    assert shown is False
    assert called["value"] is False


def test_show_onboarding_runs_first_time(qapp, monkeypatch):
    from Imervue.gui import onboarding_dialog as mod
    user_setting_dict.pop(mod._COMPLETED_KEY, None)
    monkeypatch.setattr(mod.OnboardingDialog, "exec", lambda self: 1)
    shown = mod.show_onboarding_if_first_run()
    assert shown is True


def test_no_startup_popup_after_the_settings_could_not_be_read(monkeypatch):
    """The welcome tour stacked on top of the "settings could not be read" warning."""
    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.gui import onboarding_dialog, whats_new_dialog
    from Imervue.user_settings import user_setting_dict as settings_mod
    shown: list[str] = []
    monkeypatch.setattr(onboarding_dialog, "show_onboarding_if_first_run",
                        lambda _p: shown.append("tour") or True)
    monkeypatch.setattr(whats_new_dialog, "show_whats_new_if_upgraded",
                        lambda _p: shown.append("news"))
    monkeypatch.setattr(settings_mod, "unreadable_settings_file", lambda: "settings.json")
    ImervueMainWindow._maybe_show_whats_new(object())
    assert shown == []
    monkeypatch.setattr(settings_mod, "unreadable_settings_file", lambda: None)
    ImervueMainWindow._maybe_show_whats_new(object())
    assert shown == ["tour"]
