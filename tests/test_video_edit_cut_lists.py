"""Each video's cut list is kept between sessions and restored for the unchanged file."""
from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

from Imervue.user_settings.user_setting_dict import user_setting_dict
from Imervue.video_edit import cut_lists
from Imervue.video_edit.file_state import file_state
from Imervue.video_edit.project import Segment


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"video")
    return str(path)


def test_a_cut_list_round_trips_for_the_same_file(clip):
    cuts = (Segment(0, 1000), Segment(2000, 2500))
    os.utime(clip, ns=(0, 1_800_000_000_000_000_600))
    cut_lists.remember_cut_list(clip, cuts)
    saved = json.loads(json.dumps(user_setting_dict[cut_lists.CUT_LISTS_KEY]))
    user_setting_dict[cut_lists.CUT_LISTS_KEY] = saved
    entry, = saved.values()
    assert entry["mtime"] == os.stat(clip).st_mtime
    assert cut_lists.remembered_cut_list(clip, 3000) == cuts
    # Previous versions stored just size, float mtime and the segment data.
    saved[next(iter(saved))] = {key: entry[key] for key in ("size", "mtime", "segments")}
    assert cut_lists.remembered_cut_list(clip, 3000) == cuts


def test_replacement_is_detected_even_when_legacy_fields_match(clip, tmp_path):
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    _replace_with_same_size_and_time(clip, tmp_path)
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


def _replace_with_same_size_and_time(clip, tmp_path):
    before = os.stat(clip)
    other = tmp_path / "other.mp4"
    other.write_bytes(b"other")
    os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
    other.replace(clip)
    after = os.stat(clip)
    assert (after.st_size, after.st_mtime) == (before.st_size, before.st_mtime)
    assert after.st_ino != before.st_ino


@pytest.fixture
def legacy_list(clip, monkeypatch):
    key = os.path.normcase(str(Path(clip).resolve()))
    info = os.stat(clip)
    entry = {"mtime": info.st_mtime, "size": info.st_size,
             "segments": [Segment(100, 500).to_dict()]}
    stored = {key: entry, "unrelated": dict(entry)}
    monkeypatch.setitem(user_setting_dict, cut_lists.CUT_LISTS_KEY, json.loads(json.dumps(stored)))
    return stored


def test_a_verified_workspace_load_upgrades_only_the_legacy_entry_once(
        qapp, clip, legacy_list, monkeypatch, tmp_path):
    from Imervue.video_edit.workers import ProbeResult
    from Imervue.video_edit.workspace import VideoEditWorkspace

    def probe(path):
        result = ProbeResult(3000, 160, 120, 25.0, True, True, source_state=file_state(path))
        widget._on_probed(path, result, "")

    saved = []
    monkeypatch.setattr(cut_lists, "schedule_save", lambda: saved.append(1))
    widget = VideoEditWorkspace(None)
    monkeypatch.setattr(widget._player, "open", lambda *_a, **_kw: None)
    monkeypatch.setattr(widget, "_start_probe", probe)
    try:
        widget.load(clip)
        assert widget.segments == (Segment(100, 500),)
        widget.load(clip)
        assert widget.segments == (Segment(100, 500),)
        _replace_with_same_size_and_time(clip, tmp_path)
        assert cut_lists.remembered_cut_list(clip, 3000) == ()
        stored = user_setting_dict[cut_lists.CUT_LISTS_KEY]
        assert list(stored) == list(legacy_list)
        assert stored["unrelated"] == legacy_list["unrelated"]
        assert saved == [1]
    finally:
        widget.shutdown()
        widget.deleteLater()


def test_neither_standalone_reads_nor_stale_probes_upgrade_a_legacy_list(
        clip, legacy_list, monkeypatch, tmp_path):
    monkeypatch.setattr(cut_lists, "schedule_save", lambda: pytest.fail("unverified upgrade"))
    state = file_state(clip)
    assert cut_lists.remembered_cut_list(clip, 3000) == (Segment(100, 500),)
    _replace_with_same_size_and_time(clip, tmp_path)
    assert cut_lists.remembered_cut_list(clip, 3000, state=state) == ()
    assert user_setting_dict[cut_lists.CUT_LISTS_KEY] == legacy_list


def test_nanosecond_changes_within_the_same_float_timestamp(clip, monkeypatch):
    # Not every volume can represent a change of 100 ns.
    stamp = replace(file_state(clip), mtime_ns=1_800_000_000_000_000_000)
    monkeypatch.setattr(cut_lists, "source_file_state", lambda _path: stamp)
    cuts = (Segment(0, 1000),)
    assert cut_lists.remember_cut_list(clip, cuts)
    assert cut_lists.remembered_cut_list(clip, 3000) == cuts
    stamp = replace(stamp, mtime_ns=stamp.mtime_ns + 100)
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


@pytest.mark.parametrize("change", ["missing", "unreadable", "changed"])
def test_stale_updates_cannot_clear_or_overwrite_a_saved_list(clip, monkeypatch, change):
    before = file_state(clip)
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    saved = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    monkeypatch.setattr(cut_lists, "schedule_save", lambda: pytest.fail("stale save"))
    stat = os.stat

    def deny(path, **kwargs):
        if str(path) == clip:
            raise PermissionError("unreadable")
        return stat(path, **kwargs)

    if change == "missing":
        Path(clip).unlink()
    elif change == "unreadable":
        monkeypatch.setattr(os, "stat", deny)
    else:
        Path(clip).write_bytes(b"new video")
    for cuts in ((), (Segment(200, 900),)):
        assert not cut_lists.remember_cut_list(clip, cuts, expected=before)
    assert user_setting_dict[cut_lists.CUT_LISTS_KEY] is saved
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


@pytest.mark.parametrize("field", ["device", "inode", "mtime_ns"])
def test_partial_or_malformed_file_identity_is_not_a_legacy_entry(clip, field):
    cut_lists.remember_cut_list(clip, (Segment(0, 1000),))
    entry, = user_setting_dict[cut_lists.CUT_LISTS_KEY].values()
    del entry[field]
    assert cut_lists.remembered_cut_list(clip, 3000) == ()
    entry[field] = "invalid"
    assert cut_lists.remembered_cut_list(clip, 3000) == ()


def test_invalid_source_path_does_not_touch_stored_cuts(clip):
    cuts = (Segment(0, 1000),)
    assert cut_lists.remember_cut_list(clip, cuts)
    saved = user_setting_dict[cut_lists.CUT_LISTS_KEY]
    invalid = clip + "\x00"
    assert not cut_lists.remember_cut_list(invalid, cuts)
    assert cut_lists.remembered_cut_list(invalid, 3000) == ()
    assert user_setting_dict[cut_lists.CUT_LISTS_KEY] is saved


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
