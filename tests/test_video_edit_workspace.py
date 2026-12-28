"""Qt tests for the Video Edit tab body (``video_edit.workspace``).

The workspace is a plain QWidget (the preview is a QVideoSink painted with
QPainter, no GL), so it runs headless. The integration tests load a clip that
ffmpeg generates and probe it on the real worker thread.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton, QScrollArea

from Imervue.user_settings.user_setting_dict import user_setting_dict
from Imervue.video_edit import workspace as vw
from Imervue.video_edit.ffmpeg_command import ProbeResult
from Imervue.video_edit.project import SETTINGS_KEY, Segment, VideoExportSettings
from Imervue.video_edit.workspace import VideoEditWorkspace

_PROBE = ProbeResult(3000, 160, 120, 25.0, has_video=True, has_audio=True)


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


def test_starts_empty_with_editing_disabled(workspace):
    assert workspace.source is None and workspace.segments == ()
    assert not workspace._placeholder.isHidden()             # noqa: SLF001
    assert not workspace._export_button.isEnabled()          # noqa: SLF001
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
    assert workspace._segment_list.count() == 1              # noqa: SLF001
    assert workspace._segment_list.item(0).text() == "1.  0:00.000 – 0:03.000  (3.0 s)"  # noqa: SLF001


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


def test_editing_without_a_selection_does_nothing(workspace):
    workspace.remove_selected()
    workspace.move_selected(1)
    workspace.mark_in()
    assert workspace.segments == () and workspace.marks == (None, None)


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
    assert workspace.export_to(str(tmp_path / "out.mp4"))
    for key in (Qt.Key.Key_Delete, Qt.Key.Key_I, Qt.Key.Key_O, Qt.Key.Key_A, Qt.Key.Key_S):
        QTest.keyClick(workspace, key)
    assert workspace.segments == before
    assert workspace.marks == (None, None)
    assert workspace._status.text() == "Exporting…"


def test_previous_export_state_cleared_on_load_or_error(workspace, tmp_path):
    workspace.load(str(tmp_path / "a.mp4"))
    workspace._on_exported(True, "a_edit.mp4")
    assert not workspace._progress.isHidden()
    workspace.load(str(tmp_path / "b.mp4"))
    assert workspace._progress.isHidden() and workspace._reveal_button.isHidden()
    for error in (vw.CANCELLED, vw.TARGET_LOCKED, "disk full"):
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


def test_snapshot_needs_a_frame_then_saves_a_free_name(workspace, tmp_path, monkeypatch):
    workspace.load(str(tmp_path / "clip.mp4"))
    monkeypatch.setattr(workspace._player, "current_frame", lambda: None)   # noqa: SLF001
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


def test_choose_source_loads_the_picked_file(workspace, tmp_path, monkeypatch):
    picked = str(tmp_path / "pick.mkv")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a: (picked, ""))
    workspace.choose_source()
    assert workspace.source == picked
    assert "*.mkv" in vw.video_file_filter()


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
    from Imervue.video_edit.segment_history import MAX_STEPS, SegmentHistory
    history = SegmentHistory()
    for i in range(MAX_STEPS + 5):
        history.record(((i,), False))
        history.record(((i,), False))
    assert len(history.undo_states) == MAX_STEPS
    assert history.undo(((999,), False)) == ((MAX_STEPS + 4,), False)
    history.clear()
    assert history.undo(((0,), True)) is None and history.redo(((0,), True)) is None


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
