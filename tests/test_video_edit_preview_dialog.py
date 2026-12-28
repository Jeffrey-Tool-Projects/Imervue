"""Exercise edited playback, timeline navigation and cancellation with a temporary output."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from threading import Event

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from Imervue.gui.background_jobs import job_registry
from Imervue.plugin.worker_retirement import drain_retiring_workers
from Imervue.video_edit import preview_dialog as pd
from Imervue.video_edit.ffmpeg_command import ProbeResult
from Imervue.video_edit.file_state import file_state
from Imervue.video_edit.project import Segment, VideoExportSettings
from Imervue.video_edit.workers import ExportWorker

_PROBE = ProbeResult(2000, 160, 120, 25, True, True)
_WHOLE = (Segment(0, 2000),)
_DEFAULTS = VideoExportSettings()


@pytest.fixture
def preview(qapp, pump_until):
    instances = []

    def make(source="clip.mp4", cuts=_WHOLE, settings=_DEFAULTS, probe=_PROBE):
        dialog = pd.EditPreviewDialog(source, cuts, settings, probe)
        dialog._player._audio.setMuted(True)
        closed = []
        dialog.finished.connect(closed.append)
        instances.append((dialog, closed))
        dialog.show()
        return dialog

    yield make
    for dialog, closed in instances:
        if not closed:
            dialog.reject()
        assert pump_until(lambda closed=closed: bool(closed))
        dialog.deleteLater()


@pytest.mark.parametrize("fmt", ["mp4", "webm", "gif", "m4a"])
def test_preview_plays_a_real_clip_outside_background_jobs_and_releases_it(
        preview, sample_video_clip, pump_until, fmt):
    data = Path(sample_video_clip).read_bytes()
    jobs = list(job_registry().jobs)
    cuts = (Segment(1160, 1800), Segment(80, 520), Segment(1160, 1800))
    settings = VideoExportSettings(fmt=fmt, speed=1.5, rotation=90)
    dialog = preview(sample_video_clip, cuts, settings)
    assert pump_until(lambda: dialog._player.duration_ms() > 0, timeout=30)
    path = Path(dialog._player.path)
    assert path.is_file() and path != Path(sample_video_clip)
    assert path.suffix == (".m4a" if fmt == "m4a" else ".mp4")
    assert dialog._player.duration_ms() == pytest.approx(1147, abs=150)
    assert dialog._player.is_playing
    if fmt == "m4a":
        assert not dialog._player.current_frame() and "M4A" in dialog._message.text()
    else:
        assert pump_until(lambda: dialog._player.current_frame() is not None)
        assert dialog._player.current_frame().size().toTuple() == (120, 160)
    assert not dialog._progress.isVisible()
    assert not dialog._player._time_label.isVisible()
    assert not dialog._full.isVisible()
    assert dialog._timeline._segments == (Segment(0, 427), Segment(427, 720), Segment(720, 1147))
    assert job_registry().jobs == jobs
    dialog.reject()
    assert pump_until(lambda: not path.parent.exists())
    assert Path(sample_video_clip).read_bytes() == data


def test_seek_within_the_rendered_edit_uses_the_existing_player(
        preview, sample_video_clip, pump_until, monkeypatch):
    dialog = preview(sample_video_clip, (Segment(1000, 2000), Segment(0, 1000)))
    assert pump_until(lambda: dialog._player.duration_ms() > 0, timeout=30)
    player = dialog._player
    player.pause()
    monkeypatch.setattr(ExportWorker, "start", lambda *_: pytest.fail("unnecessary render"))
    dialog._timeline.seek_requested.emit(1250)
    assert pump_until(lambda: player.position_ms() == pytest.approx(1250, abs=40))
    assert not player.is_playing
    assert dialog._timeline._selected == 1
    assert "0:02.000" in dialog._time.text()
    dialog._jump.menu().actions()[1].trigger()
    assert pump_until(lambda: player.is_playing and player.position_ms() < 1000)
    QTest.keyClick(dialog, Qt.Key.Key_Space)
    assert not player.is_playing


def test_real_jump_reopens_at_the_join_lead_in(preview, tmp_path, sample_video_clip, pump_until):
    import subprocess

    from Imervue.image.video_frames import find_ffmpeg
    source = tmp_path / "long.mp4"
    subprocess.run([find_ffmpeg(), "-loglevel", "error", "-stream_loop", "34", "-i",
                    sample_video_clip, "-c", "copy", str(source)],
                   check=True, capture_output=True, timeout=30)
    dialog = preview(str(source), (Segment(35_000, 65_000), Segment(0, 35_000)))
    player = dialog._player
    assert pump_until(lambda: player.current_frame() is not None, timeout=30)
    player.pause()
    start = player.position_ms()
    dialog._timeline.seek_requested.emit(60_000)
    assert dialog._timeline._position_ms == 60_000
    dialog._timeline.seek_requested.emit(start)
    assert dialog._timeline._position_ms == start and not dialog._scrub.isActive()
    dialog._jump.menu().actions()[1].trigger()
    assert pump_until(lambda: dialog._worker is None and player.current_frame() is not None
                      and 12_950 <= player.position_ms() < 15_000, timeout=30)
    player.pause()
    assert dialog._plan.start_ms == 15_000
    assert dialog._timeline._selected == 0
    dialog._timeline.seek_requested.emit(58_000)
    assert pump_until(lambda: dialog._plan.end_ms == 65_000 and player.current_frame() is not None
                      and player.position_ms() == pytest.approx(23_000, abs=60), timeout=30)
    assert not player.is_playing


def test_jump_to_a_cut_and_full_preview_use_the_correct_window(
        preview, pump_until, monkeypatch):
    def prepared(worker):
        worker.done.emit(True, worker.output)

    monkeypatch.setattr(ExportWorker, "run", prepared)
    opened = []
    monkeypatch.setattr(pd.VideoPlayerOverlay, "open",
                        lambda _self, path, **kwargs: opened.append(path))
    dialog = preview(cuts=(Segment(60_000, 110_000), Segment(0, 50_000)))
    assert pump_until(lambda: len(opened) == 1)
    assert dialog._plan.segments == (Segment(60_000, 90_000),)
    assert dialog._full.isVisible()
    seeks = []
    monkeypatch.setattr(dialog._player, "seek", seeks.append)
    dialog._jump.menu().actions()[1].trigger()
    assert pump_until(lambda: len(opened) == 2)
    assert dialog._plan.segments == (Segment(95_000, 110_000), Segment(0, 15_000))
    assert dialog._timeline._in_ms == 35_000 and dialog._timeline._out_ms == 65_000
    assert seeks == [13_000]
    dialog._full.click()
    assert pump_until(lambda: len(opened) == 3)
    assert dialog._plan.segments == dialog._segments and not dialog._full.isVisible()
    assert dialog._timeline._in_ms is None and dialog._timeline._out_ms is None


def test_repeated_requests_while_preparing_play_only_the_latest(
        preview, monkeypatch, pump_until):
    started, release = Event(), Event()
    rendered, opened = [], []

    def stalled(worker):
        rendered.append(worker._segments)
        if not started.is_set():
            started.set()
            release.wait(5)
        worker.done.emit(True, worker.output)

    monkeypatch.setattr(ExportWorker, "run", stalled)
    monkeypatch.setattr(pd.VideoPlayerOverlay, "open",
                        lambda _self, path, **kwargs: opened.append(path))
    dialog = preview(cuts=(Segment(0, 120_000),))
    try:
        assert pump_until(started.is_set)
        worker = dialog._worker
        dialog._timeline.seek_requested.emit(40_000)
        dialog._timeline.seek_requested.emit(80_000)
        assert pump_until(worker.isInterruptionRequested)
        dialog._full.click()
    finally:
        release.set()
    assert pump_until(lambda: bool(opened))
    assert rendered == [(Segment(0, 30_000),), (Segment(0, 120_000),)]
    assert len(opened) == 1 and dialog._worker is None


def test_closing_a_preview_waits_off_the_gui_thread_and_never_plays_a_late_result(
        preview, monkeypatch, pump_until):
    entered, release = Event(), Event()
    opened = []

    def stalled(worker):
        entered.set()
        release.wait(5)
        Path(worker.output).write_bytes(b"too late")
        worker.done.emit(True, worker.output)

    monkeypatch.setattr(ExportWorker, "run", stalled)
    monkeypatch.setattr(pd.VideoPlayerOverlay, "open",
                        lambda _self, path, **kwargs: opened.append(path))
    dialog = preview()
    worker = dialog._worker
    folder = Path(worker.output).parent
    try:
        assert pump_until(entered.is_set)
        dialog.close()
        assert worker.isInterruptionRequested() and worker.isRunning()
        assert not dialog.isEnabled() and folder.exists()
    finally:
        release.set()
    assert pump_until(lambda: not dialog.isVisible())
    assert not folder.exists()
    assert not opened


def test_workspace_shutdown_cancels_an_open_preview(qapp, monkeypatch, tmp_path, pump_until):
    from Imervue.video_edit.workspace import VideoEditWorkspace
    started, release = Event(), Event()
    workspace = VideoEditWorkspace()

    def hold(_worker):
        started.set()
        release.wait(5)

    def close_parent(dialog):
        closed = []
        dialog.finished.connect(closed.append)
        worker = dialog._worker
        folder = Path(worker.output).parent
        try:
            assert pump_until(started.is_set)
            workspace.shutdown()
            assert worker.isRunning() and worker.isInterruptionRequested()
            assert not closed
        finally:
            release.set()
            dialog.reject()
            assert pump_until(lambda: bool(closed))
        assert not folder.exists()

    monkeypatch.setattr(ExportWorker, "run", hold)
    monkeypatch.setattr(pd.EditPreviewDialog, "exec", close_parent)
    monkeypatch.setattr(workspace, "_start_probe", lambda path: workspace._on_probed(path, _PROBE, ""))
    monkeypatch.setattr(workspace._player, "open", lambda *args, **kwargs: None)
    try:
        workspace.load(str(tmp_path / "clip.mp4"))
        assert workspace.preview_edit()
    finally:
        workspace.shutdown()
        workspace.deleteLater()


def test_final_drain_cleans_preview_without_another_gui_event(preview, monkeypatch, pump_until):
    entered, release = Event(), Event()

    def stalled(worker):
        Path(worker.output).write_bytes(b"previous preview")
        entered.set()
        release.wait(5)
        worker.done.emit(False, "cancelled")

    monkeypatch.setattr(ExportWorker, "run", stalled)
    dialog = preview()
    folder = Path(dialog._worker.output).parent
    try:
        assert pump_until(entered.is_set)
        dialog.reject()
    finally:
        release.set()
        drain_retiring_workers()
    assert not folder.exists()


def test_encoder_failure_is_plain_text_and_cleanup_still_runs(preview, monkeypatch, pump_until):
    monkeypatch.setattr(ExportWorker, "_encode", lambda *_: "<bad data>")
    dialog = preview()
    folder = Path(dialog._worker.output).parent
    assert pump_until(lambda: "<bad data>" in dialog._message.text())
    assert dialog._message.textFormat() == Qt.TextFormat.PlainText
    assert not dialog._progress.isVisible() and not dialog._player.is_active
    dialog.reject()
    assert not folder.exists()


def test_preview_rejects_a_changed_source_before_playback(
        preview, monkeypatch, tmp_path, pump_until):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"original")
    probe = replace(_PROBE, source_state=file_state(source))

    def encode(_worker, partial):
        Path(partial).write_bytes(b"draft")
        source.unlink()

    monkeypatch.setitem(pd.language_wrapper.language_word_dict, "video_edit_source_changed",
                        "Reopen the changed source.")
    monkeypatch.setattr(ExportWorker, "_encode", encode)
    dialog = preview(str(source), probe=probe)
    folder = Path(dialog._folder.name)
    assert pump_until(lambda: dialog._worker is None)
    assert "Reopen the changed source." in dialog._message.text()
    assert pd.SOURCE_CHANGED not in dialog._message.toolTip()
    assert not dialog._player.is_active and not dialog._progress.isVisible()
    assert not list(folder.iterdir())


@pytest.mark.parametrize("error", [
    "[vost#0:0/libx264 @ 000001] Empty output stream",
    "Incomplete video: expected 55 frames, got 30.",
])
def test_incomplete_preview_shows_the_translated_hint_and_keeps_the_diagnostic(
        preview, monkeypatch, pump_until, error):
    monkeypatch.setitem(pd.language_wrapper.language_word_dict, "video_edit_empty_output",
                        "Try a longer cut.")
    monkeypatch.setattr(ExportWorker, "_encode", lambda *_: error)
    dialog = preview()
    assert pump_until(lambda: dialog._worker is None)
    assert "Try a longer cut." in dialog._message.text()
    assert error not in dialog._message.text()
    assert dialog._message.toolTip() == error
    assert not dialog._progress.isVisible() and not dialog._player.is_active


def test_unavailable_temporary_folder_can_be_retried(preview, monkeypatch, pump_until):
    def unavailable(**_kwargs):
        raise OSError("no local space")

    folder = pd.TemporaryDirectory
    monkeypatch.setattr(pd, "TemporaryDirectory", unavailable)
    dialog = preview()
    assert dialog._worker is None and not dialog._progress.isVisible()
    assert "no local space" in dialog._message.text()
    monkeypatch.setattr(pd, "TemporaryDirectory", folder)
    monkeypatch.setattr(ExportWorker, "_encode", lambda *_: "no file")
    dialog._jump.menu().actions()[0].trigger()
    assert pump_until(lambda: "no file" in dialog._message.text())


def test_completed_render_cannot_play_over_a_newer_scrub(preview, monkeypatch, pump_until):
    renders, opened = [], []

    def finish(worker):
        renders.append(worker._segments)
        worker.done.emit(True, worker.output)

    monkeypatch.setattr(ExportWorker, "run", finish)
    monkeypatch.setattr(pd.VideoPlayerOverlay, "open",
                        lambda _self, path, **kwargs: opened.append(path))
    dialog = preview(cuts=(Segment(0, 100_000),))
    assert dialog._worker.wait(5000)
    dialog._timeline.seek_requested.emit(60_000)
    assert pump_until(lambda: len(renders) == 2 and dialog._worker is None)
    assert renders[-1] == (Segment(45_000, 75_000),)
    assert len(opened) == 1
