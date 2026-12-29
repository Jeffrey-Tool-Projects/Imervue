"""Qt tests for the Video Edit tab body (``video_edit.workspace``).

The workspace is a plain QWidget (the preview is a QVideoSink painted with
QPainter, no GL), so it runs headless. The integration tests load a clip that
ffmpeg generates and probe it on the real worker thread.
"""
from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont, QImage, QKeyEvent, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QLineEdit, QPushButton, QScrollArea
from shiboken6 import isValid

from Imervue.gui import background_jobs, close_guard, dialog_rows
from Imervue.user_settings.user_setting_dict import user_setting_dict
from Imervue.video_edit import cut_lists, snapshot, workspace as vw
from Imervue.video_edit.ffmpeg_command import ProbeResult
from Imervue.video_edit.file_state import file_state
from Imervue.video_edit.project import SETTINGS_KEY, Segment, VideoExportSettings
from Imervue.video_edit.segment_history import MAX_STEPS, CutListState, SegmentHistory
from Imervue.video_edit.settings_panel import select_data
from Imervue.video_edit.time_dialog import GoToTimeDialog
from Imervue.video_edit.trim_dialog import TrimDialog
from Imervue.video_edit.workspace import VideoEditWorkspace

_PROBE = ProbeResult(3000, 160, 120, 25.0, has_video=True, has_audio=True)
_FRAME_SOURCE = "take.mp4"
_FRAME_NAME = "take_frame_00-01-000.png"


@pytest.fixture(autouse=True)
def _export_jobs(qapp, monkeypatch):
    """Keep simulated exports, including workers never started, out of later close checks."""
    registry = background_jobs.JobRegistry()
    monkeypatch.setattr(qapp, "_imervue_jobs", registry, raising=False)
    yield
    registry.drain()
    registry.poll()
    registry.deleteLater()


@pytest.fixture(autouse=True)
def _no_disk_save(monkeypatch):
    saves = []
    monkeypatch.setattr(vw, "schedule_save", lambda: saves.append(1))
    user_setting_dict.pop(SETTINGS_KEY, None)
    return saves


@pytest.fixture
def workspace(qapp, monkeypatch):
    # The probe worker is replaced by an inline answer unless a test needs ffmpeg.
    monkeypatch.setattr(VideoEditWorkspace, "_start_probe",
                        lambda self, path: self._on_probed(path, _PROBE, ""))
    widget = VideoEditWorkspace(None, current_video=lambda: None)
    widget._player._audio.setMuted(True)                     # noqa: SLF001
    yield widget
    widget.shutdown()
    widget.deleteLater()


def _seek(widget, ms, monkeypatch):
    monkeypatch.setattr(widget._player, "position_ms", lambda: ms)   # noqa: SLF001


@pytest.fixture
def focused_workspace(workspace, pump_until, monkeypatch, tmp_path):
    monkeypatch.setattr(workspace._player, "open", lambda *_args, **_kwargs: None)
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace.show()
    workspace.activateWindow()
    workspace.setFocus()
    assert pump_until(workspace.hasFocus)
    return workspace


def _hold_key(target, key, modifiers=Qt.KeyboardModifier.NoModifier):
    for repeat in (False, True, True, True):
        if repeat:
            release = QKeyEvent(QEvent.Type.KeyRelease, key, modifiers, "", True)
            QCoreApplication.sendEvent(target, release)
        press = QKeyEvent(QEvent.Type.KeyPress, key, modifiers, "", repeat)
        QCoreApplication.sendEvent(target, press)
    QCoreApplication.sendEvent(target, QKeyEvent(QEvent.Type.KeyRelease, key, modifiers))


@pytest.mark.parametrize("key", [Qt.Key.Key_Delete, Qt.Key.Key_D])
def test_holding_edit_or_history_keys_changes_one_cut_per_press(focused_workspace, key):
    editor = focused_workspace
    original = tuple(Segment(i * 300, i * 300 + 200) for i in range(8))
    editor._edit(original, select=2)
    delete = key == Qt.Key.Key_Delete
    expected = original[:2] + original[3:] if delete else original[:3] + original[2:]
    _hold_key(editor, key)
    assert editor.segments == expected
    QTest.keyClick(editor, key)
    twice = editor.segments
    assert len(twice) == (6 if delete else 10)

    ctrl = Qt.KeyboardModifier.ControlModifier
    _hold_key(editor, Qt.Key.Key_Z, ctrl)
    assert editor.segments == expected
    QTest.keyClick(editor, Qt.Key.Key_Z, ctrl)
    assert editor.segments == original
    if delete:
        _hold_key(editor, Qt.Key.Key_Y, ctrl)
    else:
        _hold_key(editor, Qt.Key.Key_Z, ctrl | Qt.KeyboardModifier.ShiftModifier)
    assert editor.segments == expected
    assert editor.redo() and editor.segments == twice


def test_only_the_four_stepping_shortcuts_repeat(focused_workspace, monkeypatch):
    editor = focused_workspace
    repeated = {s.key().toString(QKeySequence.SequenceFormat.PortableText)
                for s in editor._shortcuts if s.autoRepeat()}
    assert repeated == {"Left", "Right", "Shift+Left", "Shift+Right"}
    assert all(s.context() == Qt.ShortcutContext.WidgetWithChildrenShortcut
               for s in editor._shortcuts)
    steps = []
    monkeypatch.setattr(editor, "step", steps.append)
    for key, direction in ((Qt.Key.Key_Left, -1), (Qt.Key.Key_Right, 1)):
        _hold_key(editor, key)
        _hold_key(editor, key, Qt.KeyboardModifier.ShiftModifier)
        assert steps == [direction * 40] * 4 + [direction * 5000] * 4
        steps.clear()


def test_held_space_activates_the_playback_shortcut_once_per_tap(focused_workspace):
    editor = focused_workspace
    key = Qt.Key.Key_Space
    play = next(s for s in editor._shortcuts if s.key() == QKeySequence(key))
    taps = []
    play.activated.connect(lambda: taps.append(key))
    _hold_key(editor, key)
    assert taps == [key]
    QTest.keyClick(editor, key)
    assert taps == [key, key]


def test_held_delete_still_edits_text_in_a_focused_child(focused_workspace, pump_until):
    editor = focused_workspace
    field = QLineEdit("abcde", editor)
    field.show()
    field.setFocus()
    field.setCursorPosition(0)
    assert pump_until(field.hasFocus)
    _hold_key(field, Qt.Key.Key_Delete)
    assert field.text() == "e"
    assert editor.segments == (Segment(0, 3000),)


def test_go_to_time_uses_source_time_once_per_press_and_preserves_the_edit(
        focused_workspace, monkeypatch):
    editor = focused_workspace
    editor._on_settings_changed(VideoExportSettings(speed=2))
    _add_range(editor, 100, 600, monkeypatch)
    _add_range(editor, 900, 1400, monkeypatch)
    _seek(editor, 1245, monkeypatch)
    editor.mark_in()
    before = editor._cut_state(), editor.marks
    opened, seeks = [], []

    def enter(dialog):
        field = dialog.findChild(QLineEdit)
        opened.append(field.selectedText())
        field.setText("2,687")
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(GoToTimeDialog, "exec", enter)
    monkeypatch.setattr(editor._player, "seek", seeks.append)
    monkeypatch.setattr(editor._player, "pause", lambda: pytest.fail("unexpected pause"))
    action, = editor._timeline.actions()
    assert editor._timeline.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu
    assert action in editor.actions() and action.shortcut() == QKeySequence("Ctrl+G")
    assert action.shortcutContext() == Qt.ShortcutContext.WidgetWithChildrenShortcut
    assert action.isShortcutVisibleInContextMenu() and not action.autoRepeat()
    _hold_key(editor, Qt.Key.Key_G, Qt.KeyboardModifier.ControlModifier)
    assert opened == ["0:01.245"] and seeks == [2687]
    action.trigger()
    assert seeks == [2687, 2687]
    assert (editor._cut_state(), editor.marks) == before
    assert editor.undo() and editor.segments == before[0].segments[:1]


def test_go_to_time_needs_a_source_and_a_known_duration(workspace, monkeypatch, tmp_path):
    monkeypatch.setattr(GoToTimeDialog, "exec", lambda *_: pytest.fail("unexpected time dialog"))
    monkeypatch.setattr(workspace, "_start_probe", lambda path: None)
    monkeypatch.setattr(workspace._player, "open", lambda *_args, **_kwargs: None)
    duration = 0
    monkeypatch.setattr(workspace._player, "duration_ms", lambda: duration)
    assert not workspace._time_action.isEnabled() and not workspace.go_to_time()
    workspace.load(str(tmp_path / "clip.mp4"))
    assert not workspace._time_action.isEnabled() and not workspace.go_to_time()
    duration = 3000
    workspace._on_player_duration(duration)
    assert workspace._time_action.isEnabled()
    duration = 0
    workspace._on_player_duration(duration)
    assert not workspace._time_action.isEnabled()


@pytest.mark.parametrize("change", ["cancel", "replace", "reload", "duration", "hide", "shutdown"])
def test_go_to_time_rejects_cancelled_or_stale_source_requests(
        focused_workspace, monkeypatch, change, tmp_path):
    editor = focused_workspace
    seeks = []

    def enter(dialog):
        dialog.findChild(QLineEdit).setText("0.777")
        if change == "cancel":
            dialog.reject()
            return dialog.result()
        if change == "replace":
            editor.load(str(tmp_path / "another.mp4"))
        elif change == "reload":
            editor.load(editor.source)
        elif change == "duration":
            monkeypatch.setattr(editor, "_duration_ms", lambda: 2000)
        elif change == "hide":
            editor.hide()
        else:
            editor.shutdown()
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(GoToTimeDialog, "exec", enter)
    monkeypatch.setattr(editor._player, "seek", seeks.append)
    assert not editor.go_to_time()
    assert not seeks


def test_starts_empty_with_editing_disabled(workspace):
    assert workspace.source is None and workspace.segments == ()
    assert not workspace._placeholder.isHidden()             # noqa: SLF001
    assert not workspace._export_button.isEnabled()          # noqa: SLF001
    assert not workspace._preview_button.isEnabled()
    assert not workspace.preview_edit()
    assert not workspace._in_button.isEnabled()              # noqa: SLF001
    assert workspace._open_button.isEnabled()                # noqa: SLF001
    assert "black" not in workspace._preview.styleSheet()    # noqa: SLF001


@pytest.mark.parametrize(("index", "slot"), [(0, "choose_source"), (1, "load_viewer_video")])
def test_the_empty_page_offers_both_ways_to_open_a_video(qapp, monkeypatch, index, slot):
    called = []
    monkeypatch.setattr(VideoEditWorkspace, slot, lambda self, *_: called.append(slot))
    widget = VideoEditWorkspace(None, current_video=lambda: None)
    try:
        buttons = widget._placeholder.findChildren(QPushButton)      # noqa: SLF001
        assert [b.property("primary") for b in buttons] == [True, False]
        buttons[index].click()
        assert called == [slot]
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_loading_starts_with_the_whole_video(workspace, tmp_path):
    workspace.load(str(tmp_path / "clip.mp4"))
    assert workspace.segments == (Segment(0, 3000),)
    assert workspace.probe == _PROBE
    assert workspace._placeholder.isHidden()                 # noqa: SLF001
    assert "black" in workspace._preview.styleSheet()        # noqa: SLF001
    assert workspace._export_button.isEnabled()              # noqa: SLF001
    assert workspace._preview_button.isEnabled()
    assert workspace._segment_list.count() == 1              # noqa: SLF001
    assert workspace._segment_list.item(0).text() == "1.  0:00.000 – 0:03.000  (3.0 s)"  # noqa: SLF001


def test_preview_shortcut_keeps_source_and_uses_the_current_edit_and_settings(
        workspace, monkeypatch, tmp_path, qapp):
    from Imervue.video_edit.preview_dialog import EditPreviewDialog
    source = str(tmp_path / "clip.mp4")
    calls = []
    monkeypatch.setattr(workspace._player, "pause", lambda: calls.append("pause"))
    monkeypatch.setattr(EditPreviewDialog, "_start", lambda self: None)

    def view(dialog):
        calls.append((dialog._source, dialog._segments, dialog._settings, dialog._probe))
        dialog.reject()

    monkeypatch.setattr(EditPreviewDialog, "exec", view)
    workspace.load(source)
    _add_range(workspace, 2100, 2500, monkeypatch)
    _add_range(workspace, 100, 500, monkeypatch)
    settings = VideoExportSettings(speed=2, rotation=90)
    workspace._on_settings_changed(settings)
    workspace._last_output = "earlier.mp4"
    before = workspace.segments, workspace.marks, workspace._cut_state()
    workspace.show()
    qapp.processEvents()
    calls.clear()
    QTest.keyClick(workspace, Qt.Key.Key_P)
    assert calls == ["pause", (source, before[0], settings, _PROBE)]
    assert (workspace.segments, workspace.marks, workspace._cut_state()) == before
    assert workspace._last_output == "earlier.mp4" and not workspace.export_running
    assert workspace.undo() and workspace.segments == before[0][:1]
    workspace.remove_selected()
    assert not workspace.segments and not workspace._preview_button.isEnabled()
    assert not workspace.preview_edit()


def test_preview_refuses_muted_audio_only_output_and_a_running_export(workspace, tmp_path,
                                                                     monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace._on_settings_changed(VideoExportSettings(fmt="m4a", mute=True))
    assert not workspace.preview_edit()
    assert "audio-only" in workspace._status.text()
    workspace._on_settings_changed(VideoExportSettings())
    monkeypatch.setattr(VideoEditWorkspace, "export_running", property(lambda self: True))
    workspace._refresh()
    assert not workspace._preview_button.isEnabled() and not workspace.preview_edit()


def test_first_in_out_range_replaces_the_default_then_ranges_add_up(workspace, tmp_path,
                                                                   monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    assert workspace.add_in_out_segment() is False            # no marks yet
    _seek(workspace, 2000, monkeypatch)
    workspace.mark_in()
    _seek(workspace, 500, monkeypatch)
    workspace.mark_out()
    assert workspace.marks == (2000, 500)
    assert workspace.add_in_out_segment() is True
    assert workspace.segments == (Segment(500, 2000),)
    assert workspace.marks == (None, None)
    _seek(workspace, 2500, monkeypatch)
    workspace.mark_in()
    _seek(workspace, 2900, monkeypatch)
    workspace.mark_out()
    workspace.add_in_out_segment()
    assert workspace.segments == (Segment(500, 2000), Segment(2500, 2900))
    assert workspace._segment_list.currentRow() == 1         # noqa: SLF001


def test_too_short_range_is_refused(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    workspace.mark_in()
    workspace.mark_out()
    assert workspace.add_in_out_segment() is False
    assert workspace.segments == (Segment(0, 3000),)
    assert workspace._status.text() == "That range is too short."   # noqa: SLF001


def test_split_remove_move_and_reset(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    assert workspace.split_at_playhead() is True
    _seek(workspace, 2000, monkeypatch)
    workspace.split_at_playhead()
    assert workspace.segments == (Segment(0, 1000), Segment(1000, 2000), Segment(2000, 3000))
    _seek(workspace, 2000, monkeypatch)
    assert workspace.split_at_playhead() is False             # already a cut there
    workspace._segment_list.setCurrentRow(0)                  # noqa: SLF001
    workspace.move_selected(1)
    assert workspace.segments[1] == Segment(0, 1000)
    assert workspace._segment_list.currentRow() == 1          # noqa: SLF001
    workspace.remove_selected()
    assert workspace.segments == (Segment(1000, 2000), Segment(2000, 3000))
    workspace.reset_segments()
    assert workspace.segments == (Segment(0, 3000),)


def test_selecting_a_segment_seeks_to_it(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1500, monkeypatch)
    workspace.split_at_playhead()
    seeks = []
    monkeypatch.setattr(workspace._player, "seek", seeks.append)   # noqa: SLF001
    workspace._segment_list.setCurrentRow(1)                  # noqa: SLF001
    assert seeks == [1500]


def _add_range(widget, start, end, monkeypatch):
    _seek(widget, start, monkeypatch)
    widget.mark_in()
    _seek(widget, end, monkeypatch)
    widget.mark_out()
    assert widget.add_in_out_segment()


def test_split_prefers_the_selected_overlap(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _add_range(workspace, 0, 2000, monkeypatch)
    _add_range(workspace, 500, 2500, monkeypatch)
    _seek(workspace, 1100, monkeypatch)
    assert workspace.split_at_playhead()
    assert workspace.segments == (Segment(0, 2000), Segment(500, 1100), Segment(1100, 2500))
    assert workspace._segment_list.currentRow() == 1


def test_undo_and_redo_follow_the_moved_row(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1200, monkeypatch)
    workspace.split_at_playhead()
    workspace.move_selected(1)
    assert workspace._segment_list.currentRow() == 1
    assert workspace.undo()
    assert workspace._segment_list.currentRow() == 0
    assert workspace.redo()
    assert workspace._segment_list.currentRow() == 1
    workspace.remove_selected()
    assert workspace.undo()
    assert workspace._segment_list.currentRow() == 1
    assert workspace.segments[1] == Segment(0, 1200)


def test_impossible_move_keeps_the_default_and_redo(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace.move_selected(-1)
    assert not workspace.undo()
    _add_range(workspace, 500, 2000, monkeypatch)
    assert workspace.segments == (Segment(500, 2000),)
    assert workspace.undo()
    workspace.move_selected(1)
    assert workspace.redo()
    assert workspace.segments == (Segment(500, 2000),)


def test_editing_without_a_selection_does_nothing(workspace):
    workspace.remove_selected()
    workspace.move_selected(1)
    workspace.mark_in()
    assert not workspace.trim_selected()
    assert not workspace.duplicate_selected()
    assert workspace.segments == () and workspace.marks == (None, None)


def test_selection_controls_follow_the_row_and_recover_from_an_empty_list(
        workspace, tmp_path, monkeypatch):
    actions = [workspace._trim_button, workspace._duplicate_button, workspace._remove_button]
    assert all(not button.isEnabled() for button in actions)
    workspace.load(str(tmp_path / "clip.mp4"))
    assert all(button.isEnabled() for button in actions)
    assert not workspace._up_button.isEnabled() and not workspace._down_button.isEnabled()
    _seek(workspace, 1000, monkeypatch)
    workspace.split_at_playhead()
    assert not workspace._up_button.isEnabled() and workspace._down_button.isEnabled()
    workspace._segment_list.setCurrentRow(1)
    assert workspace._up_button.isEnabled() and not workspace._down_button.isEnabled()
    workspace.remove_selected()
    workspace.remove_selected()
    assert all(not button.isEnabled() for button in actions + [workspace._split_button])
    assert workspace._reset_button.isEnabled()
    workspace._reset_button.click()
    assert all(button.isEnabled() for button in actions)


def test_list_grows_for_more_ranges_and_marking_keeps_the_scroll_position(
        workspace, tmp_path, qapp):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace.show()
    qapp.processEvents()
    listing = workspace._segment_list
    initial = listing.height()
    for _ in range(5):
        workspace.duplicate_selected()
    expanded = listing.height()
    assert initial < expanded
    for _ in range(8):
        workspace.duplicate_selected()
    qapp.processEvents()
    assert listing.height() == expanded
    bar = listing.verticalScrollBar()
    assert bar.maximum() > 1
    bar.setValue(1)
    workspace.mark_in()
    workspace.mark_out()
    assert bar.value() == 1
    assert listing.currentRow() == len(workspace.segments) - 1


def test_duplicate_inserts_and_selects_an_independent_copy(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    workspace.split_at_playhead()
    original, tail = workspace.segments
    workspace._duplicate_button.click()
    assert workspace.segments == (original, original, tail)
    assert workspace._segment_list.currentRow() == 1
    assert workspace._length_label.text() == "Output length: 0:04.000"
    assert workspace.undo()
    assert workspace._segment_list.currentRow() == 0
    assert workspace.redo()
    assert workspace._segment_list.currentRow() == 1
    _seek(workspace, 400, monkeypatch)
    assert workspace.split_at_playhead()
    assert workspace.segments == (original, Segment(0, 400), Segment(400, 1000), tail)


def _type_trim(monkeypatch, first, last, *, accept=True):
    opened = []

    def edit(dialog):
        opened.append(dialog.segment())
        start, end = dialog.findChildren(QLineEdit)
        start.setText(first)
        end.setText(last)
        if accept:
            dialog.accept()
        else:
            dialog.reject()
        return dialog.result()

    monkeypatch.setattr(TrimDialog, "exec", edit)
    return opened


def test_trim_and_duplicate_keys_keep_the_new_range_at_the_chosen_position(
        workspace, tmp_path, qapp, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"unchanged")
    workspace.load(str(source))
    workspace.show()
    qapp.processEvents()
    _add_range(workspace, 100, 1200, monkeypatch)
    _add_range(workspace, 2000, 3000, monkeypatch)
    workspace._segment_list.setCurrentRow(0)
    QTest.keyClick(workspace, Qt.Key.Key_D)
    first, copy, tail = workspace.segments
    assert copy == first
    seeks = []
    monkeypatch.setattr(workspace._player, "seek", seeks.append)
    opened = _type_trim(monkeypatch, "0:00.333", "2,001")
    QTest.keyClick(workspace, Qt.Key.Key_T)
    assert opened == [copy]
    assert seeks == [333]
    edited = (first, Segment(333, 2001), tail)
    assert workspace.segments == edited
    assert workspace._segment_list.currentRow() == 1
    assert workspace._length_label.text() == "Output length: 0:03.768"
    assert workspace.undo() and workspace.segments == (first, copy, tail)
    assert workspace.redo() and workspace.segments == edited
    workspace.load(str(source))
    assert workspace.segments == edited
    assert source.read_bytes() == b"unchanged"


@pytest.mark.parametrize(("first", "last", "accept"), [
    ("1", "2", False), ("0", "3", True), ("2", "1", True), ("0", "4", True),
])
def test_cancelled_unchanged_and_invalid_trims_keep_marks_default_and_redo(
        workspace, tmp_path, monkeypatch, first, last, accept):
    workspace.load(str(tmp_path / "clip.mp4"))
    assert workspace.duplicate_selected()
    assert workspace.undo()
    _seek(workspace, 800, monkeypatch)
    workspace.mark_in()
    opened = _type_trim(monkeypatch, first, last, accept=accept)
    workspace._trim_button.click()
    assert opened == [Segment(0, 3000)]
    assert workspace.segments == (Segment(0, 3000),)
    assert workspace.marks == (800, None)
    assert not workspace.undo()
    assert workspace.redo()
    assert len(workspace.segments) == 2


def test_double_click_edits_the_clicked_row(workspace, tmp_path, qapp, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    workspace.split_at_playhead()
    workspace.show()
    qapp.processEvents()
    opened = _type_trim(monkeypatch, "1.2", "2.9")
    rows = workspace._segment_list
    point = rows.visualItemRect(rows.item(1)).center()
    QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    QTest.mouseDClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert opened == [Segment(1000, 3000)]
    assert workspace.segments == (Segment(0, 1000), Segment(1200, 2900))


def test_ctrl_click_deselects_without_leaving_hidden_edit_targets(
        workspace, tmp_path, qapp, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace.show()
    qapp.processEvents()
    opened = _type_trim(monkeypatch, "0.5", "2")
    listing = workspace._segment_list
    point = listing.visualItemRect(listing.item(0)).center()
    QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.ControlModifier, point)
    assert not listing.selectedItems()
    for key in (Qt.Key.Key_T, Qt.Key.Key_D, Qt.Key.Key_Delete):
        QTest.keyClick(workspace, key)
    assert not opened
    assert workspace.segments == (Segment(0, 3000),)
    assert not workspace._remove_button.isEnabled()
    assert not workspace._trim_button.isEnabled()
    assert not workspace._duplicate_button.isEnabled()
    assert not workspace.undo()
    QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert workspace._remove_button.isEnabled()
    QTest.keyClick(workspace, Qt.Key.Key_Delete)
    assert workspace.segments == ()


def test_settings_are_remembered(workspace, _no_disk_save):
    workspace._settings_panel._speed.setCurrentIndex(         # noqa: SLF001
        workspace._settings_panel._speed.findData(2.0))       # noqa: SLF001
    assert user_setting_dict[SETTINGS_KEY]["speed"] == 2.0
    assert _no_disk_save
    other = VideoEditWorkspace(None)
    try:
        assert other._settings_panel.settings().speed == 2.0  # noqa: SLF001
    finally:
        other.shutdown()
        other.deleteLater()


def test_m4a_previews_after_muting_and_remembers_the_video_mute(workspace, tmp_path, monkeypatch):
    from Imervue.video_edit.preview_dialog import EditPreviewDialog

    workspace.load(str(tmp_path / "clip.mp4"))
    panel = workspace._settings_panel
    panel._mute.click()
    select_data(panel._format, "m4a")
    previews = []
    monkeypatch.setattr(EditPreviewDialog, "_start", lambda self: None)
    monkeypatch.setattr(EditPreviewDialog, "exec", lambda dialog: previews.append(dialog._settings))
    assert workspace.preview_edit(), workspace._status.text()
    assert previews == [VideoExportSettings(fmt="m4a")]
    panel._volume.setValue(75)
    assert user_setting_dict[SETTINGS_KEY] == VideoExportSettings(
        fmt="m4a", mute=True, volume=75).to_dict()


def test_output_length_follows_segments_and_speed(workspace, tmp_path):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace._on_settings_changed(VideoExportSettings(speed=2.0))   # noqa: SLF001
    assert workspace._length_label.text() == "Output length: 0:01.500"   # noqa: SLF001


def test_viewer_video_is_used_only_when_it_is_a_video(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(VideoEditWorkspace, "_start_probe",
                        lambda self, path: self._on_probed(path, _PROBE, ""))
    current = {"path": str(tmp_path / "photo.jpg")}
    widget = VideoEditWorkspace(None, current_video=lambda: current["path"])
    try:
        assert widget.load_viewer_video() is False
        assert widget.source is None
        current["path"] = str(tmp_path / "clip.MOV")
        assert widget.load_viewer_video() is True
        assert widget.source == current["path"]
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_failed_probe_reports_and_keeps_export_off(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(VideoEditWorkspace, "_start_probe",
                        lambda self, path: self._on_probed(path, None, "bad data"))
    widget = VideoEditWorkspace(None)
    try:
        widget.load(str(tmp_path / "broken.mp4"))
        assert widget.probe is None
        assert "bad data" in widget._status.text()          # noqa: SLF001
        assert not widget._export_button.isEnabled()         # noqa: SLF001
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_a_late_probe_for_another_file_is_ignored(workspace, tmp_path):
    workspace.load(str(tmp_path / "b.mp4"))
    workspace._on_probed(str(tmp_path / "a.mp4"), ProbeResult(9000, 1, 1, 1.0, True, True), "")  # noqa: SLF001
    assert workspace.segments == (Segment(0, 3000),)


@pytest.fixture
def stamped_source(workspace, tmp_path, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"original")

    def probe(path):
        workspace._on_probed(path, replace(_PROBE, source_state=file_state(path)), "")

    monkeypatch.setattr(workspace._player, "open", lambda *_a, **_kw: None)
    monkeypatch.setattr(workspace, "_start_probe", probe)
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_source_changed",
                        "Reopen the source.")
    workspace.load(str(source))
    return source


@pytest.mark.parametrize("queued", [False, True])
def test_probe_rejects_a_change_before_the_gui_receives_it(
        workspace, stamped_source, monkeypatch, queued):
    result = workspace.probe if queued else None
    monkeypatch.setattr(workspace, "_start_probe", lambda path: None)
    workspace.load(str(stamped_source))
    stamped_source.write_bytes(b"replacement")
    workspace._on_probed(str(stamped_source), result, "" if queued else vw.SOURCE_CHANGED)
    assert workspace.probe is None and not workspace.segments
    assert not workspace._export_button.isEnabled() and not workspace._preview_button.isEnabled()
    assert workspace._status.text() == "Reopen the source."


def test_replacement_between_opening_the_player_and_starting_the_probe_requires_retry(
        workspace, stamped_source, monkeypatch):
    def open_then_replace(*_args, **_kwargs):
        stamped_source.write_bytes(b"replacement")

    monkeypatch.setattr(workspace._player, "open", open_then_replace)
    workspace.load(str(stamped_source))
    assert workspace.probe is None and workspace._status.text() == "Reopen the source."
    monkeypatch.setattr(workspace._player, "open", lambda *_a, **_kw: None)
    workspace.load(str(stamped_source))
    assert workspace.probe.source_state == file_state(stamped_source)


def test_changed_source_blocks_preview_and_export_without_losing_cuts_or_undo(
        workspace, stamped_source, monkeypatch):
    from Imervue.video_edit.preview_dialog import EditPreviewDialog
    monkeypatch.setattr(EditPreviewDialog, "_start", lambda _self: None)
    monkeypatch.setattr(EditPreviewDialog, "exec", lambda _self: pytest.fail("preview started"))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: pytest.fail("save dialog"))
    _add_range(workspace, 100, 500, monkeypatch)
    saved = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    original = workspace.segments
    stamped_source.unlink()
    assert not workspace.preview_edit() and workspace._status.text() == "Reopen the source."
    workspace._set_status("")
    workspace.choose_export()
    assert not workspace.export_running and workspace._status.text() == "Reopen the source."
    assert workspace.duplicate_selected()
    assert workspace._kept_segments == original and workspace.undo()
    workspace.reset_segments()
    assert workspace._kept_segments == original and workspace.undo()
    assert workspace.segments == original and user_setting_dict[cut_lists.CUT_LISTS_KEY] is saved


def test_reopening_a_changed_path_asks_before_replacing_the_cuts_and_player(
        workspace, stamped_source, monkeypatch):
    events = []
    monkeypatch.setattr(workspace._player, "stop", lambda: events.append("stop"))
    monkeypatch.setattr(workspace._player, "open", lambda *_a, **_kw: events.append("open"))
    monkeypatch.setattr(vw, "_ask_replace_cut_list",
                        lambda _parent, name: events.append(name) or False)
    _add_range(workspace, 100, 500, monkeypatch)
    workspace.load(str(stamped_source))
    assert events == ["stop", "open"] and workspace.segments == (Segment(100, 500),)
    events.clear()
    stamped_source.write_bytes(b"replacement")
    workspace.load(str(stamped_source))
    assert events == [stamped_source.name] and workspace.segments == (Segment(100, 500),)
    monkeypatch.setattr(vw, "_ask_replace_cut_list", lambda *_: True)
    workspace.load(str(stamped_source))
    assert events == [stamped_source.name, "stop", "open"]
    assert workspace.segments == (Segment(0, 3000),) and not workspace.undo()
    assert workspace.probe.source_state == file_state(stamped_source)


@pytest.fixture
def offline_cut(workspace, stamped_source, monkeypatch):
    _add_range(workspace, 100, 500, monkeypatch)
    monkeypatch.setattr(vw, "_ask_replace_cut_list", lambda *_: pytest.fail("same source"))
    return stamped_source.rename(stamped_source.with_name("away.mp4"))


_OFFLINE_EDITS = (VideoEditWorkspace.duplicate_selected, VideoEditWorkspace.reset_segments,
                  VideoEditWorkspace.remove_selected)


@pytest.mark.parametrize("edit", _OFFLINE_EDITS)
def test_cancelling_close_preserves_offline_edits_until_undo_or_reconnection(
        workspace, stamped_source, offline_cut, monkeypatch, edit):
    asked = []
    monkeypatch.setattr(dialog_rows, "confirm_paths",
                        lambda _w, _title, _text, paths, _label: asked.append(paths) or False)
    window = SimpleNamespace(_video_edit=workspace)
    other = stamped_source.with_name("other.mp4")
    other.write_bytes(b"other")
    assert cut_lists.remember_cut_list(str(other), (Segment(900, 1300),))
    saved = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    edit(workspace)
    edited = workspace.segments
    assert not close_guard.confirm_close_work(window, last_window=False)
    assert workspace.segments == edited and user_setting_dict[cut_lists.CUT_LISTS_KEY] is saved
    assert workspace.undo() and workspace.segments == (Segment(100, 500),)
    assert close_guard.confirm_close_work(window, last_window=False)
    assert workspace.redo() and workspace.segments == edited
    offline_cut.rename(stamped_source)
    assert close_guard.confirm_close_work(window, last_window=False)
    retried = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    assert close_guard.confirm_close_work(window, last_window=False)
    assert user_setting_dict[cut_lists.CUT_LISTS_KEY] is retried
    assert asked == [[str(stamped_source)]]
    expected = edited if edit is VideoEditWorkspace.duplicate_selected else ()
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == expected
    assert cut_lists.remembered_cut_list(str(other), 3000) == (Segment(900, 1300),)


def test_quit_anyway_keeps_pending_cuts_if_closing_is_interrupted(
        workspace, stamped_source, offline_cut, monkeypatch):
    window = SimpleNamespace(_video_edit=workspace)
    replies = iter((True, False))
    monkeypatch.setattr(dialog_rows, "confirm_paths", lambda *_: next(replies))
    assert workspace.duplicate_selected()
    stamped_source.write_bytes(b"replacement")
    assert close_guard.confirm_close_work(window, last_window=False)
    assert not close_guard.confirm_close_work(window, last_window=False)
    offline_cut.replace(stamped_source)
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == (Segment(100, 500),)
    workspace.shutdown()
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == (Segment(100, 500),) * 2


@pytest.mark.parametrize("edit", _OFFLINE_EDITS)
def test_reopening_the_returned_file_keeps_edits_made_while_away(
        workspace, stamped_source, offline_cut, edit):
    edit(workspace)
    expected = (Segment(100, 500),) * 2 if edit is VideoEditWorkspace.duplicate_selected else ()
    offline_cut.rename(stamped_source)
    workspace.load(str(stamped_source))
    assert workspace.segments == (expected or (Segment(0, 3000),))
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == expected


@pytest.mark.parametrize("action", ["viewer", "reuse", "switch", "shutdown"])
def test_retry_pending_edits_before_reusing_or_leaving_the_video(
        workspace, stamped_source, offline_cut, monkeypatch, action):
    assert workspace.duplicate_selected()
    original = str(offline_cut.rename(stamped_source))
    if action == "viewer":
        monkeypatch.setattr(workspace, "_current_video", lambda: original)
        assert workspace.load_viewer_video()
    elif action == "reuse":
        workspace.load(original, reuse_current=True)
    elif action == "switch":
        monkeypatch.setattr(vw, "_ask_replace_cut_list", lambda *_: True)
        other = stamped_source.with_name("other.mp4")
        other.write_bytes(b"other")
        workspace.load(str(other))
        assert workspace.source == str(other)
    else:
        workspace.shutdown()
    assert cut_lists.remembered_cut_list(original, 3000) == (Segment(100, 500),) * 2
    if action == "reuse":
        assert workspace._status.text() == ""
        assert workspace.undo() and workspace.segments == (Segment(100, 500),)


@pytest.mark.parametrize("edit", _OFFLINE_EDITS)
def test_declining_a_reload_when_the_save_still_fails_keeps_the_edit_and_undo(
        workspace, stamped_source, offline_cut, monkeypatch, edit):
    edit(workspace)
    edited = workspace.segments
    offline_cut.rename(stamped_source)
    monkeypatch.setattr(cut_lists, "source_file_state", lambda _path: None)
    asked = []
    monkeypatch.setattr(vw, "_ask_replace_cut_list",
                        lambda _parent, name: asked.append(name) or False)
    workspace.load(str(stamped_source))
    assert asked == [stamped_source.name] and workspace.segments == edited
    assert workspace.undo() and workspace.segments == (Segment(100, 500),)


def test_changed_source_warns_on_edit_without_overwriting_export_results(
        workspace, stamped_source, monkeypatch):
    _add_range(workspace, 100, 500, monkeypatch)
    before = stamped_source.stat()
    os.utime(stamped_source, (before.st_atime, before.st_mtime + 10))
    assert workspace.duplicate_selected()
    assert workspace._status.text() == "Reopen the source."
    workspace._on_exported(False, "disk full")
    assert workspace._status.text() == "Export failed: disk full"
    workspace._on_exported(True, "out.mp4")
    os.utime(stamped_source, ns=(before.st_atime_ns, before.st_mtime_ns))
    workspace.load(str(stamped_source), reuse_current=True)
    assert workspace._status.text() == "Saved out.mp4"
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == (Segment(100, 500),) * 2


def test_reset_cannot_erase_the_originals_saved_cuts_after_replacement(
        workspace, stamped_source, offline_cut, monkeypatch):
    saved = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    workspace.reset_segments()
    stamped_source.write_bytes(b"replacement")
    asked = []
    monkeypatch.setattr(vw, "_ask_replace_cut_list",
                        lambda _parent, name: asked.append(name) or True)
    workspace.load(str(stamped_source))
    assert asked == [stamped_source.name]
    assert user_setting_dict[cut_lists.CUT_LISTS_KEY] is saved
    offline_cut.replace(stamped_source)
    assert cut_lists.remembered_cut_list(str(stamped_source), 3000) == (Segment(100, 500),)


@pytest.fixture
def held_workers(qapp, monkeypatch, pump_until):
    from Imervue.plugin import worker_retirement

    opened, release = Event(), Event()
    workers = []
    widget = VideoEditWorkspace()
    monkeypatch.setattr(widget._player, "open", lambda *_args, **_kwargs: None)
    try:
        yield widget, workers, opened, release
    finally:
        release.set()
        if isValid(widget):
            widget.shutdown()
            widget.deleteLater()
        for worker in workers:
            if isValid(worker):
                worker.wait()
        assert pump_until(lambda: not worker_retirement._RETIRING)


def _deleted(worker):
    if isValid(worker):
        QCoreApplication.sendPostedEvents(worker, QEvent.Type.DeferredDelete)
    return not isValid(worker)


def test_reopening_the_same_path_replaces_a_blocked_probe_without_a_gui_wait(
        held_workers, monkeypatch, pump_until):
    widget, workers, entered, release = held_workers
    newer = ProbeResult(5000, 320, 200, 30.0, True, True)

    def read(worker):
        if not entered.is_set():
            entered.set()
            release.wait(3)
            worker.done.emit("clip.mp4", _PROBE, "")
        else:
            worker.done.emit("clip.mp4", newer, "")

    monkeypatch.setattr(vw.ProbeWorker, "run", read)
    widget.load("clip.mp4")
    first = widget._probe_worker
    workers.append(first)
    assert pump_until(entered.is_set)
    widget.load("clip.mp4")
    workers.append(widget._probe_worker)
    assert first.isRunning() and first.isInterruptionRequested()
    assert pump_until(lambda: widget.probe == newer)
    release.set()
    assert pump_until(lambda: _deleted(first))
    assert widget.probe == newer and widget.segments == (Segment(0, 5000),)


def _start_worker(held_workers, monkeypatch, tmp_path, export, run):
    widget, workers, _, _ = held_workers
    if export:
        monkeypatch.setattr(widget, "_start_probe", lambda path: widget._on_probed(path, _PROBE, ""))
    monkeypatch.setattr(vw.ExportWorker if export else vw.ProbeWorker, "run", run)
    widget.load("clip.mp4")
    if export:
        assert widget.export_to(str(tmp_path / "out.mp4"))
    worker = widget._export_worker if export else widget._probe_worker
    workers.append(worker)
    return worker


@pytest.mark.parametrize("export", [False, True])
def test_closing_releases_the_window_while_a_worker_is_still_stopping(
        held_workers, monkeypatch, pump_until, tmp_path, export):
    widget, _, entered, release = held_workers

    def hold(worker):
        entered.set()
        release.wait(3)

    worker = _start_worker(held_workers, monkeypatch, tmp_path, export, hold)
    assert pump_until(entered.is_set)
    widget.shutdown()
    assert worker.isRunning() and worker.isInterruptionRequested()
    widget.deleteLater()
    QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)
    assert not isValid(widget)
    release.set()
    assert pump_until(lambda: _deleted(worker))


def _emit_result(worker):
    if isinstance(worker, vw.ExportWorker):
        worker.progress.emit(60)
        worker.done.emit(True, "out.mp4")
    else:
        worker.done.emit("clip.mp4", _PROBE, "")


@pytest.mark.parametrize("export", [False, True])
def test_result_can_be_used_before_the_thread_returns(
        held_workers, monkeypatch, tmp_path, pump_until, export):
    widget, _, _, release = held_workers

    def slow_exit(worker):
        _emit_result(worker)
        release.wait(3)

    worker = _start_worker(held_workers, monkeypatch, tmp_path, export, slow_exit)
    assert pump_until(lambda: widget._last_output == "out.mp4" if export else widget.probe == _PROBE)
    assert worker.isRunning() and not worker.isInterruptionRequested()
    release.set()
    assert pump_until(lambda: _deleted(worker))


@pytest.mark.parametrize("export", [False, True])
def test_queued_results_are_ignored_after_shutdown(held_workers, monkeypatch, tmp_path, export):
    widget = held_workers[0]
    progress = []
    widget.export_progress.connect(progress.append)
    worker = _start_worker(held_workers, monkeypatch, tmp_path, export, _emit_result)
    assert worker.wait(5000)
    before = widget.probe, widget._status.text()
    widget.shutdown()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
    assert (widget.probe, widget._status.text()) == before
    assert widget._last_output is None
    assert progress == [] and widget._progress.value() == 0


@pytest.mark.parametrize("player_first", [True, False])
@pytest.mark.parametrize("probe_duration", [3000, 0])
def test_editing_waits_for_probe_and_duration(workspace, monkeypatch, player_first, probe_duration):
    monkeypatch.setattr(workspace, "_start_probe", lambda path: None)
    monkeypatch.setattr(workspace._player, "open", lambda *args, **kwargs: None)
    duration = 0
    monkeypatch.setattr(workspace._player, "duration_ms", lambda: duration)
    workspace.load("clip.mp4")
    probe = ProbeResult(probe_duration, 160, 120, 25, True, True)
    if player_first:
        duration = 3000
        workspace._on_player_duration(duration)
        assert not workspace._in_button.isEnabled()
        workspace.mark_in()
        assert workspace.marks == (None, None)
    workspace._on_probed("clip.mp4", probe, "")
    if not player_first:
        duration = 3000
        workspace._on_player_duration(duration)
    assert workspace.segments == (Segment(0, 3000),)
    assert workspace._in_button.isEnabled()
    workspace.remove_selected()
    workspace._on_player_duration(duration)
    assert workspace.segments == ()


def test_edit_keys_cannot_change_exporting_segments(workspace, qapp, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace.show()
    qapp.processEvents()
    _seek(workspace, 1000, monkeypatch)
    QTest.keyClick(workspace, Qt.Key.Key_S)
    assert len(workspace.segments) == 2
    before = workspace.segments
    monkeypatch.setattr(vw.ExportWorker, "start", lambda self: None)
    opened = _type_trim(monkeypatch, "0", "1", accept=False)
    assert workspace.export_to(str(tmp_path / "out.mp4"))
    for key in (Qt.Key.Key_Delete, Qt.Key.Key_I, Qt.Key.Key_O, Qt.Key.Key_A, Qt.Key.Key_S,
                Qt.Key.Key_D, Qt.Key.Key_T):
        QTest.keyClick(workspace, key)
    assert not workspace._trim_button.isEnabled() and not workspace._duplicate_button.isEnabled()
    assert not opened
    assert workspace.segments == before
    assert workspace.marks == (None, None)
    assert workspace._status.text() == "Exporting…"


def test_previous_export_state_cleared_on_load_or_error(workspace, tmp_path):
    workspace.load(str(tmp_path / "a.mp4"))
    workspace._on_exported(True, "a_edit.mp4")
    assert not workspace._progress.isHidden()
    workspace.load(str(tmp_path / "b.mp4"))
    assert workspace._progress.isHidden() and workspace._reveal_button.isHidden()
    for error in (vw.CANCELLED, vw.TARGET_CHANGED, vw.TARGET_LOCKED, "disk full"):
        workspace._progress.setValue(90)
        workspace._on_exported(False, error)
        assert workspace._progress.isHidden()
        assert workspace._status.text()


def test_export_controls_stay_in_view_while_scrolling(workspace, qapp, monkeypatch):
    workspace.setFont(QFont("Microsoft JhengHei", 12))
    workspace.resize(1024, 600)
    workspace.show()
    monkeypatch.setattr(VideoEditWorkspace, "export_running", property(lambda self: True))
    workspace._set_status("Exporting…")
    workspace._refresh()
    qapp.processEvents()
    scroll = workspace.findChild(QScrollArea)
    bar = scroll.verticalScrollBar()
    for position in (bar.minimum(), bar.maximum()):
        bar.setValue(position)
        for control in (workspace._export_button, workspace._cancel_button,
                        workspace._progress, workspace._status):
            assert control.visibleRegion().boundingRect() == control.rect()


def test_long_translated_settings_do_not_clip_the_segment_buttons(qapp, monkeypatch):
    words = vw.language_wrapper.language_word_dict
    monkeypatch.setitem(words, "video_edit_frame_rate", "Fotogramas por segundo:")
    monkeypatch.setitem(words, "video_edit_flip_h", "Voltear horizontalmente")
    monkeypatch.setitem(words, "video_edit_reset", "Vídeo completo")
    widget = VideoEditWorkspace()
    try:
        widget.setFont(QFont("Courier New", 13))
        widget.resize(1100, 640)
        widget.show()
        qapp.processEvents()
        area = widget.findChild(QScrollArea)
        assert area.widget().width() <= area.viewport().width()
        for button in (widget._trim_button, widget._duplicate_button, widget._reset_button):
            assert button.width() >= button.minimumSizeHint().width()
            assert button.visibleRegion().boundingRect() == button.rect()
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_long_marks_and_actions_wrap_without_widening_the_window(workspace, qapp):
    from itertools import combinations

    workspace.setFont(QFont("Courier New", 12))
    workspace._add_button.setText("Añadir entrada–salida")
    workspace._split_button.setText("Dividir en el cabezal")
    workspace._in_ms = 36_000_000
    workspace._out_ms = 91_000_000
    workspace._refresh_marks()
    controls = (workspace._open_button, workspace._use_viewer_button, workspace._snapshot_button,
                workspace._in_button, workspace._out_button, workspace._add_button,
                workspace._split_button, workspace._marks_label)
    workspace.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    workspace.show()
    wide = 1024 + sum(item.sizeHint().width() for item in controls[3:])
    for width in (1024, wide, 1024):
        workspace.resize(width, 600)
        qapp.processEvents()
        assert workspace.width() == width and workspace.height() == 600
        for item in controls:
            assert item.width() >= item.minimumSizeHint().width()
            assert workspace.rect().contains(item.geometry())
            assert item.geometry().right() <= workspace._timeline.geometry().right()
        for one, two in combinations((*controls, workspace._timeline), 2):
            assert not one.geometry().intersects(two.geometry())
        same_row = workspace._marks_label.y() == workspace._in_button.y()
        assert same_row == (width == wide)


def test_long_export_errors_leave_room_for_settings(workspace, qapp):
    workspace.resize(1024, 600)
    workspace.show()
    qapp.processEvents()
    height = workspace.height()
    error = "ffmpeg error\n" * 40
    workspace._on_exported(False, error)
    qapp.processEvents()
    assert workspace.height() == height
    assert workspace.findChild(QScrollArea).height() >= height // 2
    assert error in workspace._status.toolTip()


@pytest.fixture
def status(workspace):
    workspace.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    workspace.resize(1024, 600)
    workspace.show()
    yield workspace._status
    workspace.close()


@pytest.fixture
def revealed(monkeypatch):
    from Imervue.system import file_manager
    requests = []
    monkeypatch.setattr(file_manager, "reveal_in_file_manager",
                        lambda path, select=True: requests.append((path, select)))
    return requests


def test_long_export_directory_leaves_the_filename_and_reveal_target(workspace, revealed):
    status = workspace._status
    status.setFixedWidth(300)
    path = "directory/" * 24 + "clip.mp4"
    workspace._on_exported(True, path)
    assert status.text() == "Saved clip.mp4"
    assert status.toolTip() == status.accessibleName() == f"Saved {path}"
    workspace._reveal_button.click()
    assert revealed == [(path, True)]


@pytest.mark.parametrize("template", ["Guardado {path}", "{path} を保存しました"])
def test_export_keeps_a_filename_that_fits_on_its_own_line(
        workspace, status, qapp, monkeypatch, template):
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_saved", template)
    name = "mountain view.webm"
    path = "long folder/" * 13 + name
    font = status.font()
    font.setPointSize(18)
    status.setFont(font)
    status.setFixedWidth(status.fontMetrics().horizontalAdvance(name) + 8)
    workspace._on_exported(True, path)
    qapp.processEvents()
    assert status.text() == template.format(path=name)
    assert status.height() >= status.heightForWidth(status.width())
    assert status.toolTip() == status.accessibleName() == template.format(path=path)


def test_short_path_refits_after_style_changes_and_stays_cleared(workspace, status):
    path = "directory/<b>.mp4"
    full = f"Saved {path}"
    status.setFixedWidth(status.fontMetrics().horizontalAdvance(full) + 8)
    workspace._on_exported(True, path)
    assert status.textFormat() == Qt.TextFormat.PlainText
    assert status.text() == status.toolTip() == status.accessibleName() == full
    status.setStyleSheet("padding-left: 20px")
    assert status.text() == "Saved <b>.mp4"
    workspace._set_status("")
    status.setStyleSheet("")
    assert status.text() == status.toolTip() == status.accessibleName() == ""


def test_long_export_name_keeps_the_extension_and_translation_when_resized(
        workspace, status, monkeypatch):
    template = "{path} を保存しました"
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_saved", template)
    font = status.font()
    font.setPixelSize(12)
    status.setFont(font)
    status.setFixedWidth(260)
    path = "dir/" + "W" * 80 + "_end.mp4"
    full = template.format(path=path)
    workspace._on_exported(True, path)
    assert status.fontMetrics().horizontalAdvance(status.text()) <= status.contentsRect().width()
    assert "…" in status.text() and status.text().endswith(".mp4 を保存しました")
    assert status.toolTip() == status.accessibleName() == full
    status.setFixedWidth(status.fontMetrics().horizontalAdvance(full) + 8)
    assert status.text() == full
    font.setPixelSize(20)
    status.setFont(font)
    assert "…" in status.text() and status.text().endswith(".mp4 を保存しました")
    assert status.maximumHeight() == 4 * status.fontMetrics().lineSpacing()
    diagnostic = "Incomplete video: expected 55 frames, got 30."
    workspace._on_exported(False, diagnostic)
    status.setFixedWidth(300)
    assert "no media" in status.text()
    assert status.toolTip() == diagnostic
    assert status.accessibleName() == status.text()


@pytest.mark.parametrize("saved", [True, False])
def test_frame_status_shortens_long_paths_even_on_failure(
        workspace, status, qapp, monkeypatch, saved, tmp_path):
    source = tmp_path / ("W" * 70 + ".mp4")
    workspace.load(str(source))
    frame = QImage(8, 6, QImage.Format.Format_RGB32) if saved else QImage()
    if saved:
        frame.fill(0xFF00FF)
    monkeypatch.setattr(workspace._player, "current_frame", lambda: frame)
    _seek(workspace, 0, monkeypatch)
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_save_failed",
                        "No se pudo guardar {path}.")
    font = status.font()
    font.setPixelSize(20)
    status.setFont(font)
    status.setFixedWidth(260)
    path = str(source.with_name(f"{source.stem}_frame_00-00-000.png"))
    result = workspace.save_snapshot()
    qapp.processEvents()
    assert result == (path if saved else None)
    assert Path(path).exists() is saved
    assert status.height() >= status.heightForWidth(status.width())
    assert "WW" in status.text() and "…" in status.text()
    assert status.text().endswith(".png" if saved else ".png.")
    full = f"Saved {path}" if saved else f"No se pudo guardar {path}."
    assert status.toolTip() == status.accessibleName() == full
    assert workspace._reveal_button.isHidden() is not saved


def test_snapshot_needs_a_frame_then_saves_a_free_name(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    monkeypatch.setattr(workspace._player, "current_frame", lambda: None)   # noqa: SLF001
    workspace._snapshot_button.click()
    assert workspace._snapshot_job is None and workspace._snapshot_button.isEnabled()
    assert workspace._status.text() == "Play or seek the video first."
    assert workspace.save_snapshot() is None
    frame = QImage(8, 6, QImage.Format.Format_RGB32)
    frame.fill(0xFF00FF)
    monkeypatch.setattr(workspace._player, "current_frame", lambda: frame)  # noqa: SLF001
    _seek(workspace, 61_234, monkeypatch)
    first = workspace.save_snapshot()
    second = workspace.save_snapshot()
    assert Path(first).name == "clip_frame_01-01-234.png"
    assert Path(second).name == "clip_frame_01-01-234_1.png"
    assert QImage(first).width() == 8
    assert not workspace._reveal_button.isHidden()           # noqa: SLF001


def test_save_frame_button_encodes_off_the_gui_thread(workspace, monkeypatch, tmp_path, pump_until):
    frame = QImage(8, 6, QImage.Format.Format_RGB32)
    frame.fill(0x123456)
    gui = get_ident()
    encoded = []
    save = QImage.save

    def record_thread(image, path, fmt):
        encoded.append(get_ident())
        return save(image, path, fmt)

    workspace.load(str(tmp_path / "clip.mp4"))
    monkeypatch.setattr(workspace._player, "current_frame", lambda: frame)
    monkeypatch.setattr(QImage, "save", record_thread)
    workspace._snapshot_button.click()
    worker = workspace._snapshot_job
    try:
        assert pump_until(lambda: workspace._last_output is not None)
        assert len(encoded) == 1 and encoded[0] != gui
        assert QImage(workspace._last_output) == frame
    finally:
        if worker is not None and isValid(worker):
            worker.wait()


@pytest.fixture
def saving_frame(held_workers, monkeypatch, tmp_path, pump_until):
    widget, workers, entered, release = held_workers
    monkeypatch.setattr(widget, "_start_probe", lambda path: widget._on_probed(path, _PROBE, ""))
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_saving_frame",
                        "Guardando fotograma…")
    widget.load(str(tmp_path / _FRAME_SOURCE))
    frame = QImage(8, 6, QImage.Format.Format_RGB32)
    frame.fill(0x121212)
    monkeypatch.setattr(widget._player, "current_frame", lambda: frame)
    _seek(widget, 1000, monkeypatch)
    save = snapshot.save_snapshot
    gui = get_ident()
    calls = []

    def hold(image, source, ms):
        if get_ident() != gui:
            calls.append((source, ms))
            entered.set()
            if not release.wait(10):
                raise TimeoutError("test did not release the writer")
        return save(image, source, ms)

    monkeypatch.setattr(snapshot, "save_snapshot", hold)
    widget._snapshot_button.click()
    worker = widget._snapshot_job
    workers.append(worker)
    assert pump_until(entered.is_set)
    return widget, worker, release, frame, calls


def test_background_capture_keeps_the_edit_responsive_and_saves_the_clicked_frame(
        saving_frame, tmp_path, monkeypatch, pump_until):
    widget, worker, release, frame, calls = saving_frame
    expected = frame.copy()
    frame.fill(0xF0F0F0)
    _seek(widget, 1500, monkeypatch)
    widget._in_button.click()
    widget._refresh()
    assert widget.marks == (1500, None)
    assert widget._status.text() == "Guardando fotograma…"
    assert widget._open_button.isEnabled() and widget._export_button.isEnabled()
    assert not widget._snapshot_button.isEnabled()
    widget._snapshot_button.click()
    widget._save_frame(background=True)  # Even a queued request may not start a second writer.
    assert widget._snapshot_job is worker
    item = widget._segment_list.item(0)
    release.set()
    assert pump_until(lambda: _deleted(worker))
    assert widget._segment_list.item(0) is item
    assert widget._snapshot_button.isEnabled()
    assert calls == [(tmp_path / _FRAME_SOURCE, 1000)]
    target = str(tmp_path / _FRAME_NAME)
    assert widget._last_output == target and QImage(target) == expected
    assert widget._status.toolTip() == f"Saved {target}"
    assert not widget._reveal_button.isHidden()


@pytest.fixture
def frame_notices(saving_frame):
    widget = saving_frame[0]
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    widget.show()
    notices = []
    widget.toast = SimpleNamespace(
        success=lambda text, action=None: notices.append(("success", text, action)),
        error=lambda text: notices.append(("error", text, None)),
    )
    return notices


@pytest.mark.parametrize("action", [
    "load", "reopen", "save", "no_frame", "export", "exported", "cancel",
    "source_error", "target_error", "no_marks", "no_video",
])
def test_late_frame_does_not_overwrite_newer_output_or_status(
        saving_frame, frame_notices, revealed, tmp_path, monkeypatch, action, pump_until):
    widget, worker, release, _, _ = saving_frame
    if action in {"load", "reopen"}:
        widget.load(str(tmp_path / "other.mp4") if action == "load" else widget.source)
    elif action == "save":
        _seek(widget, 2000, monkeypatch)
        assert widget.save_snapshot() == str(tmp_path / "take_frame_00-02-000.png")
    elif action == "no_frame":
        monkeypatch.setattr(widget._player, "current_frame", lambda: None)
        assert widget.save_snapshot() is None
    elif action == "source_error":
        monkeypatch.setattr(vw, "source_matches", lambda *_: False)
        assert not widget.export_to(str(tmp_path / "changed.mp4"))
    elif action == "target_error":
        assert not widget.export_to(widget.source)
    elif action == "no_marks":
        assert not widget.add_in_out_segment()
    elif action == "no_video":
        assert not widget.load_viewer_video()
    else:
        monkeypatch.setattr(vw.ExportWorker, "start", lambda self: None)
        assert widget.export_to(str(tmp_path / "new.mp4"))
        if action == "exported":
            widget._export_worker.done.emit(True, str(tmp_path / "new.mp4"))
        elif action == "cancel":
            widget._export_worker.done.emit(False, vw.CANCELLED)
    before = widget._last_output, widget._status.toolTip()
    assert not widget._snapshot_button.isEnabled()
    release.set()
    assert pump_until(lambda: _deleted(worker))
    assert (tmp_path / _FRAME_NAME).is_file()
    assert (widget._last_output, widget._status.toolTip()) == before
    assert widget._snapshot_button.isEnabled() is not widget.export_running
    assert len(frame_notices) == (2 if action == "exported" else 1)
    level, text, (label, reveal) = frame_notices[-1]
    assert (level, text, label) == ("success", f"Saved {_FRAME_NAME}", "Show in Folder")
    reveal()
    assert revealed == [(str(tmp_path / _FRAME_NAME), True)]
    if action == "exported":
        _, _, (_, reveal_export) = frame_notices[0]
        reveal_export()
        assert revealed[-1] == (str(tmp_path / "new.mp4"), True)


@pytest.mark.parametrize("state", ["visible", "hidden", "another_clip"])
@pytest.mark.parametrize("saved", [True, False])
def test_frame_feedback_uses_the_actual_numbered_path_only_once(
        saving_frame, frame_notices, revealed, tmp_path, monkeypatch, pump_until, state, saved):
    widget, worker, release, _, _ = saving_frame
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_saved", "Guardado {path}")
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_save_failed",
                        "No se pudo guardar {path}.")
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_show_in_folder", "Mostrar")
    previous = tmp_path / _FRAME_NAME
    previous.write_bytes(b"previous frame")
    target = previous.with_name(previous.stem + "_1.png")
    publish = snapshot._publish

    def write(staged, path):
        if not saved and path == target:
            raise PermissionError("locked")
        publish(staged, path)

    monkeypatch.setattr(snapshot, "_publish", write)
    if state == "hidden":
        widget.hide()
    elif state == "another_clip":
        widget.load(str(tmp_path / "next.mp4"))
    old = widget._last_output, widget._status.toolTip()
    release.set()
    assert pump_until(lambda: _deleted(worker))
    assert previous.read_bytes() == b"previous frame" and target.is_file() is saved
    template = "Guardado {path}" if saved else "No se pudo guardar {path}."
    if state == "another_clip":
        assert (widget._last_output, widget._status.toolTip()) == old
    else:
        assert widget._last_output == (str(target) if saved else None)
        assert widget._status.toolTip() == template.format(path=target)
    if state == "visible":
        assert not frame_notices
        return
    (level, text, action), = frame_notices
    assert level == ("success" if saved else "error")
    assert text == template.format(path=target.name)
    if saved:
        label, reveal = action
        assert label == "Mostrar"
        widget._show_saved("later.mp4")
        reveal()
        assert revealed == [(str(target), True)]
    else:
        assert action is None


def test_shutting_down_during_a_frame_save_finishes_the_png_after_destruction(
        saving_frame, tmp_path, pump_until):
    widget, worker, release, frame, _ = saving_frame
    widget.shutdown()
    assert worker.isRunning() and not worker.isInterruptionRequested()
    widget.deleteLater()
    assert _deleted(widget)
    release.set()
    assert pump_until(lambda: _deleted(worker))
    assert QImage(str(tmp_path / _FRAME_NAME)) == frame


def test_shutdown_ignores_a_frame_already_waiting_for_delivery(saving_frame, frame_notices, pump_until):
    widget, worker, release, _, _ = saving_frame
    widget.hide()
    release.set()
    assert worker.wait(5000)
    old_status = widget._status.toolTip()
    widget.shutdown()
    assert pump_until(lambda: _deleted(worker))
    assert widget._last_output is None and widget._status.toolTip() == old_status
    assert not frame_notices


@pytest.mark.parametrize("failure", [OSError("disk full"), RuntimeError("encoder error")])
def test_frame_button_reports_failure_and_retains_reveal(
        workspace, monkeypatch, tmp_path, pump_until, failure):
    def fail(*_):
        raise failure

    workspace.load(str(tmp_path / _FRAME_SOURCE))
    _seek(workspace, 1000, monkeypatch)
    workspace._show_saved("previous.png")
    workspace._refresh()
    frame = QImage(2, 2, QImage.Format.Format_RGB32)
    frame.fill(0x121212)
    monkeypatch.setattr(workspace._player, "current_frame", lambda: frame)
    monkeypatch.setattr(snapshot, "save_snapshot", fail)
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_save_failed",
                        "Échec de l’enregistrement de {path}.")
    workspace._snapshot_button.click()
    worker = workspace._snapshot_job
    try:
        assert pump_until(lambda: _deleted(worker))
        assert workspace._last_output == "previous.png" and not workspace._reveal_button.isHidden()
        assert workspace._snapshot_button.isEnabled()
        path = tmp_path / _FRAME_NAME
        assert workspace._status.toolTip() == f"Échec de l’enregistrement de {path}."
    finally:
        if isValid(worker):
            worker.wait()


@pytest.mark.parametrize("failure", ["partial", "exception"])
def test_failed_snapshot_preserves_previous_reveal_and_reports_png(
        workspace, tmp_path, monkeypatch, failure):
    def fail(path, fmt):
        assert fmt == "PNG"
        Path(path).write_bytes(b"partial PNG")
        if failure == "exception":
            raise OSError("disk full")
        return False

    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1234, monkeypatch)
    previous = tmp_path / "previous.png"
    previous.write_bytes(b"previous frame")
    workspace._show_saved(str(previous))
    workspace._refresh()
    monkeypatch.setattr(workspace._player, "current_frame", lambda: SimpleNamespace(save=fail))
    monkeypatch.setitem(vw.language_wrapper.language_word_dict, "video_edit_save_failed",
                        "No se pudo guardar {path}.")
    assert workspace.save_snapshot() is None
    attempted = tmp_path / "clip_frame_00-01-234.png"
    assert workspace._status.toolTip() == f"No se pudo guardar {attempted}."
    assert workspace._last_output == str(previous)
    assert not workspace._reveal_button.isHidden()
    assert list(tmp_path.iterdir()) == [previous]
    assert previous.read_bytes() == b"previous frame"


@pytest.mark.parametrize("race", [True, False])
def test_snapshot_never_overwrites_a_concurrent_or_unlisted_file(
        workspace, tmp_path, monkeypatch, race):
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    original = tmp_path / "clip_frame_00-01-000.png"
    target = tmp_path / "clip_frame_00-01-000_1.png"
    other_frame = b"another writer"
    frame = QImage(8, 6, QImage.Format.Format_RGB32)
    frame.fill(0x12AB34)
    writes, scans = [], []
    listdir = os.listdir

    def unreadable(folder):
        if Path(folder) == tmp_path:
            scans.append(folder)
            raise PermissionError("cannot list this folder")
        return listdir(folder)

    def encode(path, fmt):
        writes.append(path)
        if race:
            original.write_bytes(other_frame)
        return frame.save(path, fmt)

    if not race:
        original.write_bytes(other_frame)
    monkeypatch.setattr(workspace._player, "current_frame", lambda: SimpleNamespace(save=encode))
    with monkeypatch.context() as patch:
        patch.setattr(os, "listdir", unreadable)
        result = workspace.save_snapshot()
    assert original.read_bytes() == other_frame
    assert result == workspace._last_output == str(target)
    assert QImage(result) == frame
    assert not scans and len(writes) == 1
    assert set(tmp_path.iterdir()) == {original, target}


def test_export_refused_reports_why(workspace, tmp_path):
    assert workspace.export_to(str(tmp_path / "o.mp4")) is False
    assert workspace._status.text() == "Open a video first."   # noqa: SLF001
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace._segment_list.setCurrentRow(0)                  # noqa: SLF001
    workspace.remove_selected()
    assert workspace.export_to(str(tmp_path / "o.mp4")) is False
    assert "no segments" in workspace._status.text()          # noqa: SLF001


def test_choose_export_adds_the_extension(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace._on_settings_changed(VideoExportSettings(fmt="gif"))   # noqa: SLF001
    asked = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        lambda _p, _t, start, _f: (asked.append(start), (str(tmp_path / "x"), ""))[1])
    started = []
    monkeypatch.setattr(workspace, "export_to", started.append)
    workspace.choose_export()
    assert asked == [str(tmp_path / "clip_edit.gif")]
    assert started == [str(tmp_path / "x.gif")]


def test_choose_export_protects_an_existing_video_after_adding_the_extension(
        workspace, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    workspace.load(str(tmp_path / "clip.mp4"))
    target = tmp_path / "previous.mp4"
    target.write_bytes(b"previous")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(target.with_suffix("")), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.No)
    started = []
    monkeypatch.setattr(workspace, "export_to", started.append)
    workspace.choose_export()
    assert started == []


@pytest.fixture
def queued_export(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    jobs = []
    monkeypatch.setattr(background_jobs, "job_registry",
                        lambda: SimpleNamespace(add=lambda worker, _title: jobs.append(worker)))
    monkeypatch.setattr(vw.ExportWorker, "start", lambda self: None)
    return jobs


@pytest.mark.parametrize("when", ["after_choice", "before_run"])
def test_export_remembers_the_destination_before_other_checks(
        workspace, queued_export, tmp_path, monkeypatch, when):
    target = tmp_path / "out.mp4"
    encoded = []

    def encode(worker, partial):
        encoded.append(partial)
        Path(partial).write_bytes(b"export")

    monkeypatch.setattr(vw.ExportWorker, "_encode", encode)
    if when == "after_choice":
        target.write_bytes(b"old")

        def check_again():
            target.write_bytes(b"new edit")
            return _PROBE

        def choose(*_args):
            monkeypatch.setattr(workspace, "_check_exportable", check_again)
            return str(target), ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
        workspace.choose_export()
    else:
        assert workspace.export_to(str(target))
        target.write_bytes(b"new edit")
    worker, = queued_export
    worker.run()
    assert target.read_bytes() == b"new edit" and not encoded
    assert worker.job_state.snapshot().items[0].error == vw.TARGET_CHANGED
    assert not workspace.export_running and "destination changed" in workspace._status.text()


@pytest.mark.parametrize("error", [PermissionError("locked"), OSError("unreadable")])
def test_inaccessible_export_target_does_not_queue_a_job(
        workspace, queued_export, tmp_path, monkeypatch, error):
    target = str(tmp_path / "out.mp4")
    stat = os.stat

    def deny(path, **kwargs):
        if path == target:
            raise error
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", deny)
    assert not workspace.export_to(target)
    assert not queued_export and not workspace.export_running
    assert ("another program" if isinstance(error, PermissionError) else "unreadable") in (
        workspace._status.text())


def test_choose_source_loads_the_picked_file(workspace, tmp_path, monkeypatch):
    picked = str(tmp_path / "pick.mkv")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: (picked, ""))
    workspace.choose_source()
    assert workspace.source == picked
    assert "*.mkv" in vw.video_file_filter()


def test_trimmed_copies_export_with_sound_and_survive_reopening(
        qapp, sample_video_clip, tmp_path, pump_until, monkeypatch):
    widget = VideoEditWorkspace(None)
    widget._player._audio.setMuted(True)
    original = Path(sample_video_clip).read_bytes()
    monkeypatch.setattr(vw, "_ask_replace_cut_list", lambda *args: True)
    try:
        widget.load(sample_video_clip)
        assert pump_until(lambda: widget.probe is not None, timeout=30)
        _type_trim(monkeypatch, "1.2", "1.6")
        assert widget.trim_selected()
        assert widget.duplicate_selected()
        _type_trim(monkeypatch, "0.08", "0.4")
        assert widget.trim_selected()
        cuts = (Segment(1200, 1600), Segment(80, 400))
        assert widget.segments == cuts
        output = str(tmp_path / "trim.mp4")
        assert widget.export_to(output)
        assert pump_until(lambda: not widget.export_running, timeout=60)
        assert Path(output).is_file()
        widget.load(output)
        assert pump_until(lambda: widget.probe is not None, timeout=30)
        assert widget.probe.duration_ms == pytest.approx(720, abs=40)
        assert widget.probe.has_audio
        widget.load(sample_video_clip)
        assert pump_until(lambda: widget.probe is not None, timeout=30)
        assert widget.segments == cuts
        assert Path(sample_video_clip).read_bytes() == original
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_real_clip_probes_exports_and_cancels(qapp, sample_video_clip, tmp_path, pump_until):
    widget = VideoEditWorkspace(None)
    widget._player._audio.setMuted(True)                     # noqa: SLF001
    try:
        widget.load(sample_video_clip)
        assert pump_until(lambda: widget.probe is not None, timeout=30)
        assert widget.segments and widget.segments[0].start_ms == 0
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        output = out_dir / "cut.mp4"
        assert widget.export_to(str(output)) is True
        assert widget.export_running
        assert not widget._settings_panel.isEnabled()         # noqa: SLF001
        assert widget.export_to(str(output)) is False         # one at a time
        assert pump_until(lambda: not widget.export_running, timeout=60)
        assert output.exists() and widget._status.text().startswith("Saved")   # noqa: SLF001
        widget._on_settings_changed(VideoExportSettings(speed=0.25))   # noqa: SLF001
        assert widget.export_to(str(out_dir / "slow.mp4"))
        widget.cancel_export()
        assert pump_until(lambda: not widget.export_running, timeout=60)
        assert widget._status.text() == "Export cancelled."   # noqa: SLF001
        assert not (out_dir / "slow.mp4").exists()
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_shutdown_during_an_export_stops_it(qapp, sample_video_clip, tmp_path, pump_until):
    widget = VideoEditWorkspace(None)
    widget.load(sample_video_clip)
    try:
        assert pump_until(lambda: widget.probe is not None, timeout=30)
        widget._on_settings_changed(VideoExportSettings(speed=0.25, quality="high"))  # noqa: SLF001
        widget.export_to(str(tmp_path / "x.mp4"))
    finally:
        widget.shutdown()
        widget.deleteLater()
    assert not widget.export_running


def test_loading_while_exporting_is_refused(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "a.mp4"))
    monkeypatch.setattr(VideoEditWorkspace, "export_running", property(lambda _self: True))
    workspace.load(str(tmp_path / "b.mp4"))
    assert workspace.source == str(tmp_path / "a.mp4")
    assert workspace._status.text() == "Wait for the export to finish."   # noqa: SLF001


def test_exporting_over_the_video_being_edited_is_refused(workspace, tmp_path, monkeypatch):
    source = tmp_path / "Clip.mp4"
    workspace.load(str(source))
    started = []
    monkeypatch.setattr(vw.ExportWorker, "start", lambda self: started.append(self))
    assert workspace.export_to(str(tmp_path / "clip.mp4").replace("\\", "/")) is False
    assert started == [] and not workspace.export_running
    assert "can't replace the video being edited" in workspace._status.text()   # noqa: SLF001
    assert workspace.export_to(str(tmp_path / "clip_edit.mp4")) is True
    assert len(started) == 1
    workspace._export_worker = None                            # noqa: SLF001 - never started


def test_a_locked_target_gets_a_plain_message(workspace, tmp_path):
    workspace.load(str(tmp_path / "clip.mp4"))
    workspace._on_exported(False, vw.TARGET_LOCKED)            # noqa: SLF001
    assert "open in another program" in workspace._status.text()   # noqa: SLF001
    workspace._on_exported(False, "disk full")                 # noqa: SLF001
    assert workspace._status.text() == "Export failed: disk full"   # noqa: SLF001


def test_source_changes_during_export_are_translated(
        workspace, queued_export, stamped_source, tmp_path):
    assert workspace.export_to(str(tmp_path / "out.mp4"))
    worker, = queued_export
    stamped_source.unlink()
    worker.run()
    assert workspace._status.text() == "Reopen the source."
    assert workspace._last_output is None and not workspace.export_running


def test_a_changed_target_offers_a_new_name_without_announcing_success(workspace):
    workspace._on_exported(False, vw.TARGET_CHANGED)
    assert workspace._status.text() == (
        "The destination changed during export. Choose another name or try again.")
    assert workspace._last_output is None and workspace._progress.isHidden()


@pytest.mark.parametrize("error", [
    "[vost#0:0/libx264 @ 000001] Empty output stream",
    "Could not open encoder before EOF\nNothing was written because a stream received no packets.",
    "Incomplete video: expected 55 frames, got 30.",
])
def test_incomplete_video_shows_an_actionable_hint_and_keeps_the_diagnostic(workspace, error):
    workspace._on_exported(False, error)
    hint = "Part of the selection has no media. Extend the segment or change its start."
    assert hint in workspace._status.text()
    assert error not in workspace._status.text()
    assert workspace._status.toolTip() == error
    assert workspace._progress.isHidden()


@pytest.mark.parametrize("error", [
    "Could not open encoder before EOF",
    "Encoder failed. The stream received no packets.",
    "Error opening output file Empty output stream.mp4",
])
def test_an_unrelated_encoder_failure_keeps_its_own_message(workspace, error):
    workspace._on_exported(False, error)
    assert workspace._status.text() == f"Export failed: {error}"


# ---------------------------------------------------------------------------
# Cut-list undo / redo and the replace question
# ---------------------------------------------------------------------------

def test_every_cut_list_edit_can_be_undone_and_redone(workspace, tmp_path, monkeypatch):
    """A stray Delete or "Whole Video" lost the cut list for good."""
    workspace.load(str(tmp_path / "clip.mp4"))
    _seek(workspace, 1000, monkeypatch)
    workspace.split_at_playhead()
    split = workspace.segments
    workspace._segment_list.setCurrentRow(0)                  # noqa: SLF001
    workspace.remove_selected()
    workspace.reset_segments()
    assert workspace.segments == (Segment(0, 3000),)
    assert workspace.undo() and workspace.segments == (Segment(1000, 3000),)
    assert workspace.undo() and workspace.segments == split
    assert workspace.undo() and workspace.segments == (Segment(0, 3000),)
    assert workspace.undo() is False
    assert workspace.redo() and workspace.segments == split
    keys = {s.key().toString() for s in workspace._shortcuts}   # noqa: SLF001
    assert {"Ctrl+Z", "Ctrl+Y", "Ctrl+Shift+Z"} <= keys


def test_opening_another_video_asks_before_dropping_a_cut_list(workspace, tmp_path, monkeypatch):
    asked: list = []
    monkeypatch.setattr(vw, "_ask_replace_cut_list",
                        lambda _parent, name: asked.append(name) or False)
    workspace.load(str(tmp_path / "a.mp4"))
    workspace.load(str(tmp_path / "b.mp4"))                   # nothing edited: no question
    assert asked == []
    _seek(workspace, 1000, monkeypatch)
    workspace.split_at_playhead()
    workspace.load(str(tmp_path / "c.mp4"))
    assert asked == ["b.mp4"]
    assert workspace.source == str(tmp_path / "b.mp4")       # kept after No
    assert len(workspace.segments) == 2


def test_segment_history_limits_and_ignores_repeats():
    history = SegmentHistory()
    for i in range(MAX_STEPS + 5):
        state = CutListState((Segment(i, i + 1000),), False, 0)
        history.record(state)
        history.record(state)
    assert len(history.undo_states) == MAX_STEPS
    current = CutListState((), False, -1)
    assert history.undo(current) == state
    history.clear()
    assert history.undo(current) is None and history.redo(current) is None


def test_a_finished_export_is_announced_with_a_show_in_folder_button(workspace, tmp_path, monkeypatch):
    """The result went only into this tab's status line, unseen from any other tab."""
    from types import SimpleNamespace
    calls: list = []
    toast = SimpleNamespace(success=lambda text, action=None: calls.append((text, action)))
    monkeypatch.setattr(workspace, "window", lambda: SimpleNamespace(toast=toast))
    progress: list = []
    workspace.export_progress.connect(progress.append)
    workspace._on_exported(True, str(tmp_path / "clip_edit.mp4"))   # noqa: SLF001
    (text, (label, _reveal)), = calls
    assert "clip_edit.mp4" in text and label == "Show in Folder"
    assert progress == [-1]


def test_the_video_tab_title_shows_the_export_percentage():
    from Imervue.gui.main_window_feature_tabs import video_tab_title
    assert video_tab_title("Video Edit", 42) == "Video Edit 42%"
    assert video_tab_title("Video Edit", -1) == "Video Edit"
