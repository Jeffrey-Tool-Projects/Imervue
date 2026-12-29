"""The film scripts' own arithmetic, texts and sample pictures; the filming itself needs a GPU."""
from __future__ import annotations

import math
import contextlib
import subprocess
import sys
from dataclasses import fields
from pathlib import Path

import pytest
from PIL import Image

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import intro_photos  # noqa: E402
import intro_stage  # noqa: E402
import make_intro  # noqa: E402

from Imervue.image.exif_merge import get_exif_data  # noqa: E402
from Imervue.multi_language.language_wrapper import language_wrapper  # noqa: E402


# ---- texts ---------------------------------------------------------------------------------
@pytest.mark.parametrize("code", sorted(make_intro.LANGUAGES))
def test_every_language_says_everything_in_a_language_the_program_has(code):
    words = make_intro.LANGUAGES[code]
    assert words.interface in language_wrapper.choose_language_dict
    for field in fields(words):
        said = getattr(words, field.name)
        for part in (said if isinstance(said, tuple) else (said,)):
            assert part and part == part.strip(), field.name
        if isinstance(said, tuple):
            assert len(said) == 2 and len(said[0]) <= 24 and len(said[1]) <= 64, "fits the strip"


# ---- lines and movements -------------------------------------------------------------------
def test_a_curve_goes_through_its_points():
    points = [(0.0, 0.0), (10.0, 5.0), (20.0, -5.0)]
    line = make_intro.curve(points, steps=8)
    assert len(line) == 2 * 8 + 1
    for number, point in enumerate(points):
        assert line[number * 8] == pytest.approx(point)


def test_a_curve_of_two_points_stays_between_them():
    line = make_intro.curve([(0.0, 0.0), (10.0, 0.0)], steps=5)
    assert all(-1e-9 <= x <= 10 + 1e-9 and y == pytest.approx(0) for x, y in line)


def test_a_ring_lies_around_its_centre():
    found = make_intro.ring((3.0, 4.0), 10.0, 5, 0.3)
    assert len(found) == 5
    assert all(math.dist(point, (3.0, 4.0)) == pytest.approx(10.0) for point in found)


@pytest.mark.parametrize(("share", "eased"), [(-1, 0), (0, 0), (0.5, 0.5), (1, 1), (2, 1)])
def test_ease_starts_ends_and_stays_inside(share, eased):
    assert intro_stage.ease(share) == pytest.approx(eased)


def test_the_camera_reaches_its_target_and_never_leaves_the_window():
    camera = intro_stage.Camera(target=(0.0, 0.0, 2.0))
    for _ in range(300):
        camera.step(1 / 30)
        seen = camera.seen()
        assert seen.left() >= 0 and seen.right() <= intro_stage.WINDOW[0] + 1e-6
        assert seen.top() >= 0 and seen.bottom() <= intro_stage.WINDOW[1] + 1e-6
    assert camera.zoom == pytest.approx(2.0, abs=0.01)
    assert camera.seen().width() == pytest.approx(intro_stage.WINDOW[0] / 2, rel=0.01)


def test_the_loop_takes_its_parts_from_where_the_scenes_began():
    found = make_intro.loop_filter({"opening": 0.0, "rate": 20.0})
    assert "between(t,0.00,3.90)+between(t,20.90,25.00)" in found
    assert all(first < last for first, last in make_intro.LOOP.values())


def test_every_script_can_be_typed(qapp):
    from PySide6.QtWidgets import QLineEdit
    field = QLineEdit()
    stage = intro_stage.Stage(qapp, field, None, fps=30, font="")
    stage.hold = lambda _seconds, **_how: None      # nothing is filmed here
    try:
        for code, words in make_intro.LANGUAGES.items():
            field.clear()
            stage.type(field, words.query)
            assert field.text() == words.query, code
    finally:
        field.deleteLater()


# ---- sample pictures -----------------------------------------------------------------------
def test_a_grab_ignores_a_dialog_deleted_since_the_last_picture(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog, QWidget

    window = QWidget()
    window.viewer = QWidget(window)
    dialog = QDialog(window)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    stage = intro_stage.Stage(qapp, window, None, fps=30, font="")
    try:
        stage.open(dialog, 0)
        assert not stage.grab().isNull() and len(stage._dialogs) == 1
        dialog.close()
        dialog.deleteLater()
        assert not stage.grab().isNull() and not stage._dialogs
    finally:
        window.deleteLater()


def test_a_sample_picture_has_readable_camera_data_and_is_drawn_once(tmp_path):
    [path] = intro_photos.make_photos(tmp_path, count=1)
    with Image.open(path) as image:
        assert image.size == (2400, 1600)
    data = get_exif_data(path)
    assert float(data["ExposureTime"]) == pytest.approx(1 / 250)
    assert float(data["FNumber"]) == pytest.approx(8)
    written = path.stat().st_mtime_ns
    assert written // 10**9 == int(intro_photos.taken(0).timestamp())
    path.write_bytes(b"kept")
    assert intro_photos.make_photos(tmp_path, count=1) == [path]
    assert path.read_bytes() == b"kept"


def test_the_pictures_are_taken_one_after_another():
    times = [intro_photos.taken(number) for number in range(len(intro_photos.SCENES))]
    assert times == sorted(set(times))


# ---- the sample drive ----------------------------------------------------------------------
class _Subst:
    """Stands in for ``subst``: the first *busy* letters are taken by somebody else meanwhile."""

    def __init__(self, busy: int) -> None:
        self.busy, self.calls = busy, []

    def __call__(self, command, **_options):
        self.calls.append(command)
        refused = command[-1] != "/D" and len(self.calls) <= self.busy
        return subprocess.CompletedProcess(command, 1 if refused else 0)


def _windows_with_c(monkeypatch, subst: _Subst) -> None:
    monkeypatch.setattr(make_intro.sys, "platform", "win32")
    monkeypatch.setattr(make_intro.os.path, "exists", lambda path: path == "C:\\")
    monkeypatch.setattr(make_intro.subprocess, "run", subst)


def test_the_sample_folder_gets_a_free_drive_and_gives_it_back(monkeypatch, tmp_path):
    subst = _Subst(busy=1)
    _windows_with_c(monkeypatch, subst)
    with make_intro.sample_drive(tmp_path) as drive:
        assert str(drive).startswith("Y:")
    assert subst.calls == [["subst", "Z:", str(tmp_path)], ["subst", "Y:", str(tmp_path)],
                           ["subst", "Y:", "/D"]]


def test_no_free_drive_is_said(monkeypatch, tmp_path):
    subst = _Subst(busy=26)
    _windows_with_c(monkeypatch, subst)
    with pytest.raises(OSError, match="no free drive"), make_intro.sample_drive(tmp_path):
        pass
    assert ["subst", "C:", str(tmp_path)] not in subst.calls


def test_elsewhere_the_folder_is_used_as_it_is(monkeypatch, tmp_path):
    monkeypatch.setattr(make_intro.sys, "platform", "linux")
    with make_intro.sample_drive(tmp_path) as place:
        assert place == tmp_path


# ---- one process per film -------------------------------------------------------------------
class _Filming:
    """Stands in for the processes that film; each leaves a file open in its scratch folder."""

    def __init__(self, exitcode: int) -> None:
        self.exitcode, self.jobs = exitcode, []

    def get_context(self, method: str):
        assert method == "spawn"        # a forked Qt or OpenGL would not work
        return self

    def Process(self, *, target, args):     # noqa: N802 - the name of multiprocessing
        assert target is make_intro.film_one
        job, scratch, drive = args
        assert [path.name for path in (drive / make_intro.ALBUM).iterdir()] == ["DSC_2101.jpg"]
        (scratch / "left open.db").write_bytes(b"x")
        self.jobs.append(job)
        return self

    def start(self) -> None:
        """Nothing to start."""

    def join(self) -> None:
        """Nothing to wait for."""


@pytest.mark.parametrize("ends", [0, 0xC0000409, -11])
def test_a_film_leaves_nothing_behind_however_it_ends(monkeypatch, tmp_path, ends):
    filming, drives = _Filming(ends), []

    @contextlib.contextmanager
    def drive(folder):
        yield folder
        drives.append(folder)

    monkeypatch.setattr(make_intro, "sample_drive", drive)
    monkeypatch.setattr(make_intro, "multiprocessing", filming)
    monkeypatch.setattr(make_intro.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(intro_photos, "make_photos",
                        lambda folder: (folder / "DSC_2101.jpg").write_bytes(b"a picture"))
    monkeypatch.setattr(make_intro.sys, "argv", [
        "make_intro.py", "--language", "en", "ja", "--draft", "--scene", "paint"])
    assert make_intro.main() == (1 if ends else 0)
    output = make_intro.ROOT / "Description"
    assert filming.jobs == [make_intro.Job(code, output, draft=True, scenes=("paint",))
                            for code in ("en", "ja")]
    assert len(drives) == 2 and list(tmp_path.iterdir()) == []


def test_a_finished_film_ends_its_process_at_once_and_well():
    code = ("import sys, atexit; sys.path.insert(0, 'scripts'); atexit.register(print, 'late');"
            "import make_intro; make_intro.end_process(); print('still here')")
    done = subprocess.run([sys.executable, "-c", code], cwd=make_intro.ROOT, check=False,
                          capture_output=True, text=True, timeout=60)
    assert (done.returncode, done.stdout) == (0, "")
