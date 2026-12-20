"""Each video's cut list is kept between sessions and restored for the unchanged file."""
from __future__ import annotations

import os

import pytest

from Imervue.user_settings.user_setting_dict import user_setting_dict
from Imervue.video_edit import cut_lists
from Imervue.video_edit.project import Segment


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"video")
    return str(path)


def test_a_cut_list_round_trips_for_the_same_file(clip):
    cuts = (Segment(0, 1000), Segment(2000, 2500))
    cut_lists.remember_cut_list(clip, cuts)
    assert cut_lists.remembered_cut_list(clip, 3000) == cuts


def test_an_empty_list_forgets_and_a_missing_file_is_not_kept(clip, tmp_path):
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    cut_lists.remember_cut_list(clip, ())
    assert cut_lists.remembered_cut_list(clip, 3000) == ()
    ghost = str(tmp_path / "ghost.mp4")
    cut_lists.remember_cut_list(ghost, (Segment(0, 1000),))
    assert cut_lists.remembered_cut_list(ghost, 3000) == ()


def test_an_edited_file_starts_over(clip):
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    stat = os.stat(clip)
    os.utime(clip, (stat.st_atime, stat.st_mtime + 10))
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


@pytest.mark.parametrize("entry", [
    "junk", {"size": 5}, {"size": 5, "mtime": 0, "segments": "x"},
    {"size": 5, "mtime": 0, "segments": [{"start_ms": 0}]},
])
def test_malformed_entries_are_ignored(clip, entry):
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    key = next(iter(user_setting_dict[cut_lists.CUT_LISTS_KEY]))
    if isinstance(entry, dict) and "segments" in entry:
        stat = os.stat(clip)
        entry = {**entry, "size": stat.st_size, "mtime": stat.st_mtime}
    user_setting_dict[cut_lists.CUT_LISTS_KEY][key] = entry
    assert cut_lists.remembered_cut_list(clip, 3000) == ()
    user_setting_dict[cut_lists.CUT_LISTS_KEY] = "junk"
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


def test_only_the_newest_fifty_are_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(cut_lists, "MAX_REMEMBERED", 3)
    paths = []
    for index in range(5):
        path = tmp_path / f"v{index}.mp4"
        path.write_bytes(b"v")
        paths.append(str(path))
        cut_lists.remember_cut_list(str(path), (Segment(0, 1000),))
    kept = [p for p in paths if cut_lists.remembered_cut_list(p, 3000)]
    assert kept == paths[2:]


def test_the_workspace_restores_the_last_cut_list(qapp, clip, monkeypatch):
    from Imervue.video_edit.workers import ProbeResult
    from Imervue.video_edit.workspace import VideoEditWorkspace
    probe = ProbeResult(3000, 160, 120, 25.0, has_video=True, has_audio=True)
    monkeypatch.setattr(VideoEditWorkspace, "_start_probe",
                        lambda self, path: self._on_probed(path, probe, ""))
    widget = VideoEditWorkspace(None, current_video=lambda: None)
    widget._player._audio.setMuted(True)
    try:
        widget.load(clip)
        assert widget.segments == (Segment(0, 3000),)
        assert cut_lists.remembered_cut_list(clip, 3000) == ()      # opening alone keeps nothing
        monkeypatch.setattr(widget._player, "position_ms", lambda: 1500)
        assert widget.split_at_playhead()
        assert cut_lists.remembered_cut_list(clip, 3000) == (Segment(0, 1500), Segment(1500, 3000))
        widget.load(clip)                                            # opened again later
        assert widget.segments == (Segment(0, 1500), Segment(1500, 3000))
        assert "Restored" in widget._status.text()
        widget.reset_segments()                                      # Whole Video forgets it
        assert cut_lists.remembered_cut_list(clip, 3000) == ()
    finally:
        widget.shutdown()
        widget.deleteLater()
