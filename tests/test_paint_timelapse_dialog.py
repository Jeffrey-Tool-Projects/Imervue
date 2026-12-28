"""The Export Time-lapse dialog: length and speed go together, formats change the choices."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.paint import timelapse_dialog as td
from Imervue.paint.timelapse_dialog import TimelapseDialog, clock_text
from Imervue.paint.timelapse_video import TimelapseSettings


def _recording(seconds=600.0, size=(1600, 1200)):
    return SimpleNamespace(canvas_size=size, seconds=seconds, detail=0.4, change_bytes=lambda _: 0)


@pytest.fixture
def dialog(qapp):
    made = TimelapseDialog(_recording(), TimelapseSettings())
    yield made
    made.deleteLater()


def _choose(combo, data) -> None:
    combo.setCurrentIndex(combo.findData(data))


@pytest.mark.parametrize(("seconds", "text"), [
    (0, "0:00"), (59.6, "1:00"), (754, "12:34"), (3600, "1:00:00"), (4521, "1:15:21")])
def test_clock_text(seconds, text):
    assert clock_text(seconds) == text


def test_ten_minutes_in_half_a_minute_is_twenty_times_as_fast(dialog):
    assert dialog._length.value() == 30 and dialog._speed.value() == 20


def test_length_and_speed_follow_each_other(dialog):
    dialog._length.setValue(60)
    assert dialog._speed.value() == 10
    dialog._speed.setValue(40)
    assert dialog._length.value() == 15 and dialog._speed.value() == 40


def test_the_summary_says_what_comes_out(dialog):
    dialog._length.setValue(60)
    dialog._hold.setValue(5)
    _choose(dialog._side, 640)
    assert "1:05" in dialog._summary.text() and "640 × 480" in dialog._summary.text()


def test_estimated_size_and_frame_count_follow_export_settings(qapp, monkeypatch):
    def estimate(_store, settings):
        assert settings.fps is not None
        return (settings.frames + settings.side + int(settings.quality == "high")) * 1024

    monkeypatch.setattr(td, "estimated_bytes", estimate)
    dialog = TimelapseDialog(_recording(60), TimelapseSettings())
    try:
        assert "990 frames" in dialog._summary.text() and "991.0 KB" in dialog._summary.text()
        _choose(dialog._quality, "low")
        assert "990.0 KB" in dialog._summary.text()
        _choose(dialog._rate, 24)
        assert "792 frames" in dialog._summary.text() and "792.0 KB" in dialog._summary.text()
        _choose(dialog._format, "gif")
        assert "495.0 KB" in dialog._summary.text()
        dialog._hold.setValue(0)
        dialog._speed.setValue(3)
        assert "300.0 KB" in dialog._summary.text()
        _choose(dialog._side, 640)
        assert "940.0 KB" in dialog._summary.text()
    finally:
        dialog.deleteLater()


def test_sizes_the_canvas_does_not_reach_are_not_offered(dialog):
    sides = [dialog._side.itemData(i) for i in range(dialog._side.count())]
    assert sides == [0, 1280, 960, 640]
    assert dialog.settings().side == 0                    # 1920 was asked for


def test_a_gif_has_its_own_rates_and_no_quality(dialog):
    _choose(dialog._format, "gif")
    assert dialog.settings().fps == 15 and not dialog._quality.isEnabled()
    _choose(dialog._format, "webm")
    assert dialog.settings().fps == 30 and dialog._quality.isEnabled()


def test_switching_formats_keeps_the_chosen_video_and_gif_rates(dialog):
    _choose(dialog._rate, 60)
    _choose(dialog._format, "gif")
    _choose(dialog._rate, 25)
    _choose(dialog._format, "webm")
    assert dialog.settings().fps == 60
    _choose(dialog._rate, 24)
    _choose(dialog._format, "mp4")
    assert dialog.settings().fps == 24
    _choose(dialog._format, "gif")
    assert dialog.settings().fps == 25


def test_the_dialog_starts_with_the_given_settings(qapp):
    given = TimelapseSettings(fmt="gif", fps=25, hold_s=1.5, side=960, quality="low",
                              show_brush=True, length_s=30.0, pace="painted")
    dialog = TimelapseDialog(_recording(), given)
    try:
        assert dialog.settings() == given
    finally:
        dialog.deleteLater()


def test_a_recording_of_no_time_can_still_be_exported(qapp):
    dialog = TimelapseDialog(_recording(0.0, (10, 10)), TimelapseSettings())
    try:
        assert dialog.settings().length_s == 5
    finally:
        dialog.deleteLater()


def test_the_pace_is_even_until_another_is_chosen(dialog):
    assert dialog.settings().pace == "even"
    _choose(dialog._pace, "painted")
    assert dialog.settings().pace == "painted" and dialog._length.value() == 30
    assert "2" in dialog._pace.toolTip() and "{" not in dialog._pace.toolTip()


def test_at_1x_the_video_is_as_long_as_the_painting(dialog):
    _choose(dialog._pace, "painted")
    dialog._speed.setValue(1)
    assert dialog.settings().length_s == 600


def test_slow_motion_speed_matches_the_selected_duration(dialog):
    dialog._length.setValue(60_000)
    assert dialog._speed.value() == pytest.approx(0.01)
    assert dialog._speed.cleanText() == dialog._speed.locale().toString(0.01, "f", 2)
    dialog._speed.setValue(0.005)
    assert dialog.settings().length_s == 120_000


def test_speed_accepts_a_local_decimal_separator(dialog):
    from PySide6.QtCore import QLocale, Qt
    from PySide6.QtTest import QTest

    dialog.setLocale(QLocale("de_DE"))
    dialog._speed.selectAll()
    QTest.keyClicks(dialog._speed, "0,005")
    QTest.keyClick(dialog._speed, Qt.Key.Key_Return)
    assert dialog._speed.cleanText() == "0,005"
    assert dialog.settings().length_s == 120_000


def test_very_short_painting_can_reach_the_longest_duration(qapp):
    dialog = TimelapseDialog(_recording(0.1), TimelapseSettings())
    try:
        assert dialog._speed.value() == pytest.approx(0.02)
        dialog._speed.setValue(0)
        assert dialog._speed.value() > 0
        speed, ok = dialog._speed.locale().toDouble(dialog._speed.cleanText())
        assert ok and speed == pytest.approx(0.1 / 360_000, rel=0.001)
        assert dialog.settings().length_s == 360_000
    finally:
        dialog.deleteLater()


@pytest.mark.parametrize(("painting_s", "asked", "speed", "length"), [
    (3 * 3600.0, 1.0, 1.0, 3 * 3600.0),         # as long as three hours of painting took
    (200 * 3600.0, 1.0, 2.0, 100 * 3600.0),     # the longest there is
    (90.0, 500.0, 90.0, 1.0)])                  # and the shortest
def test_length_and_speed_agree_at_the_ends(qapp, painting_s, asked, speed, length):
    dialog = TimelapseDialog(_recording(painting_s), TimelapseSettings())
    try:
        dialog._speed.setValue(asked)
        assert (dialog._speed.value(), dialog._length.value()) == pytest.approx((speed, length))
    finally:
        dialog.deleteLater()
