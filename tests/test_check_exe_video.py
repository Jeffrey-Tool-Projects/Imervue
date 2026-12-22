"""The check that plays a clip in the packaged program: its verdict, its run and its probe."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import check_exe_video  # noqa: E402

GOOD = {"error": "", "position_ms": 4086, "duration_ms": 20000, "frames": 125,
        "different_pictures": 125, "sound_buffers": 179, "sound_heard": True}


def test_a_clip_that_played_has_no_problems():
    assert check_exe_video.problems(GOOD) == []
    assert check_exe_video.problems({**GOOD, **check_exe_video.LEAST}) == []


@pytest.mark.parametrize("name", sorted(check_exe_video.LEAST))
def test_too_little_of_anything_is_a_problem(name):
    least = check_exe_video.LEAST[name]
    assert check_exe_video.problems({**GOOD, name: least - 1}) == [
        f"{name} is {least - 1}, at least {least} expected"]


def test_silence_an_error_and_an_empty_report_are_problems():
    assert check_exe_video.problems({**GOOD, "sound_heard": False}) == ["the sound is silent"]
    assert check_exe_video.problems({**GOOD, "error": "no backend"}) == [
        "the player reported: no backend"]
    assert len(check_exe_video.problems({})) == len(check_exe_video.LEAST) + 1


def test_the_program_runs_with_settings_of_its_own_and_no_window(monkeypatch, tmp_path):
    seen = []

    def run(command, *, env, check, timeout):
        seen.append((command, env, timeout))
        (tmp_path / "report.json").write_text(json.dumps(GOOD), "utf-8")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(check_exe_video.subprocess, "run", run)
    assert check_exe_video.play(["Imervue.exe"], tmp_path) == GOOD
    [(command, env, timeout)] = seen
    assert command == ["Imervue.exe", "--new-window"] and timeout == check_exe_video.TIMEOUT_S
    assert env["LOCALAPPDATA"] == str(tmp_path / "data") and env["QT_QPA_PLATFORM"] == "offscreen"
    assert env["IMERVUE_PROBE_CLIP"] == str(tmp_path / "clip.mp4")


def test_a_program_that_ends_early_is_a_problem(monkeypatch, tmp_path):
    monkeypatch.setattr(check_exe_video.subprocess, "run",
                        lambda command, **_o: subprocess.CompletedProcess(command, 0xC0000005))
    report = check_exe_video.play(["Imervue.exe"], tmp_path)
    assert "0xc0000005" in check_exe_video.problems(report)[0]


@pytest.mark.parametrize(("report", "code"), [(GOOD, 0), ({"error": "no backend"}, 1)])
def test_the_check_puts_its_probe_into_the_program(monkeypatch, tmp_path, capsys, report, code):
    program = tmp_path / "program"
    for folder in ("plugins", "imageio_ffmpeg/binaries"):
        (program / folder).mkdir(parents=True)
    (program / "imageio_ffmpeg/binaries/ffmpeg-win.exe").write_bytes(b"")
    monkeypatch.setattr(check_exe_video, "PROGRAM", program)
    monkeypatch.setattr(check_exe_video, "WORK", tmp_path / "work")
    monkeypatch.setattr(check_exe_video, "make_clip", lambda _ffmpeg, _target: None)
    monkeypatch.setattr(check_exe_video, "play", lambda _command, _work: report)
    assert check_exe_video.main() == code
    assert (program / "plugins/exe_video_probe.py").is_file()
    assert ("The clip played." in capsys.readouterr().out) is (code == 0)


# ---- the probe -----------------------------------------------------------------------------
class _EndedError(Exception):
    """Raised in place of ending the process."""


def _probe(monkeypatch, tmp_path, page):
    import exe_video_probe

    def end(code):
        raise _EndedError(code)

    monkeypatch.setenv("IMERVUE_PROBE_CLIP", str(tmp_path / "clip.mp4"))
    monkeypatch.setattr(exe_video_probe.os, "_exit", end)
    monkeypatch.setattr(exe_video_probe.QTimer, "singleShot", lambda *_a: None)
    probe = exe_video_probe.plugin_class(SimpleNamespace(video_edit_workspace=page, viewer=None))
    probe.on_plugin_loaded()
    return probe


def test_the_probe_finds_the_player_it_looks_into(qapp, monkeypatch, tmp_path):
    from PySide6.QtGui import QColor, QImage

    from Imervue.gpu_image_view.video_player import VideoPlayerOverlay
    overlay = VideoPlayerOverlay(None)
    try:
        probe = _probe(monkeypatch, tmp_path, SimpleNamespace(load=lambda _p: None, _player=overlay))
        probe._begin()
        for shade in (10, 10, 200):
            image = QImage(64, 36, QImage.Format.Format_RGB32)
            image.fill(QColor(shade, shade, shade))
            probe._on_frame(SimpleNamespace(toImage=lambda image=image: image))
        probe._on_frame(SimpleNamespace(toImage=QImage))
        probe._on_sound(SimpleNamespace(constData=lambda: b"\0\0"))
        assert not probe._loud
        probe._on_sound(SimpleNamespace(constData=lambda: b"\0\7"))
        with pytest.raises(_EndedError):
            probe._finish()
    finally:
        overlay.stop()
        overlay.deleteLater()
    report = json.loads((tmp_path / "report.json").read_text("utf-8"))
    assert (report["frames"], report["different_pictures"]) == (3, 2)
    assert (report["sound_buffers"], report["sound_heard"]) == (2, True)
    assert set(check_exe_video.LEAST) < set(report)


def test_the_probe_reports_what_went_wrong(qapp, monkeypatch, tmp_path):
    def load(_path):
        raise RuntimeError("no such page")

    probe = _probe(monkeypatch, tmp_path, SimpleNamespace(load=load))
    with pytest.raises(_EndedError):
        probe._begin()
    report = json.loads((tmp_path / "report.json").read_text("utf-8"))
    assert "no such page" in check_exe_video.problems(report)[0]


@pytest.mark.parametrize(("position", "error", "waited", "ends"), [
    (0, "", 0, False), (3999, "", 59_750, False), (4000, "", 0, True),
    (0, "no decoder", 0, True), (0, "", 60_000, True)])
def test_the_probe_ends_by_what_has_played(qapp, monkeypatch, tmp_path, position, error, waited, ends):
    probe = _probe(monkeypatch, tmp_path, None)
    finished, later = [], []
    monkeypatch.setattr(probe, "_finish", lambda: finished.append(True))
    monkeypatch.setattr("exe_video_probe.QTimer.singleShot", lambda ms, again: later.append((ms, again)))
    probe._media = SimpleNamespace(position=lambda: position, errorString=lambda: error)
    probe._look(waited)
    assert (bool(finished), len(later)) == (ends, 0 if ends else 1)
    if later:
        probe._media = SimpleNamespace(position=lambda: 4000, errorString=lambda: "")
        later[0][1]()
        assert finished
