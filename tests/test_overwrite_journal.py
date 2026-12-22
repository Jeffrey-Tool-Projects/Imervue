"""Tests for the copies kept before Imervue writes over a photo."""
from __future__ import annotations

import json

import pytest

from Imervue.system import overwrite_journal as journal


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"original")
    return path


def test_a_copy_is_kept_and_listed(photo):
    entry = journal.keep_before_overwrite(photo, journal.OP_EDIT)
    assert entry is not None and entry.size == len(b"original")
    assert (journal.journal_dir() / entry.backup).read_bytes() == b"original"
    assert [e.entry_id for e in journal.list_entries()] == [entry.entry_id]


def test_restore_puts_the_copy_back_and_keeps_the_current_file(photo):
    entry = journal.keep_before_overwrite(photo, journal.OP_EDIT)
    photo.write_bytes(b"edited")
    assert journal.restore_entry(entry.entry_id) is True
    assert photo.read_bytes() == b"original"
    entries = journal.list_entries()
    assert [e.operation for e in entries] == [journal.OP_RESTORE]
    assert journal.restore_entry(entries[0].entry_id) is True     # the restore undone
    assert photo.read_bytes() == b"edited"


def test_restore_of_a_deleted_photo_recreates_it(photo):
    entry = journal.keep_before_overwrite(photo, journal.OP_STRIP)
    photo.unlink()
    assert journal.restore_entry(entry.entry_id) is True
    assert photo.read_bytes() == b"original"
    assert journal.list_entries() == []


def test_unknown_or_missing_copies(photo):
    assert journal.restore_entry("nope") is False
    assert journal.forget_entry("nope") is False
    entry = journal.keep_before_overwrite(photo, journal.OP_EDIT)
    (journal.journal_dir() / entry.backup).unlink()
    assert journal.list_entries() == []
    assert journal.restore_entry(entry.entry_id) is False


def test_forget_deletes_the_copy(photo):
    entry = journal.keep_before_overwrite(photo, journal.OP_ROTATE)
    assert journal.forget_entry(entry.entry_id) is True
    assert not (journal.journal_dir() / entry.backup).exists()
    assert journal.list_entries() == []


def test_the_oldest_copies_go_past_the_limits(photo, monkeypatch):
    monkeypatch.setattr(journal, "MAX_ENTRIES", 2)
    ticks = iter(range(1, 10))
    monkeypatch.setattr(journal.time, "time", lambda: float(next(ticks)))
    first = journal.keep_before_overwrite(photo, journal.OP_EDIT)
    journal.keep_before_overwrite(photo, journal.OP_EDIT)
    journal.keep_before_overwrite(photo, journal.OP_EDIT)
    entries = journal.list_entries()
    assert len(entries) == 2 and first.entry_id not in {e.entry_id for e in entries}
    assert not (journal.journal_dir() / first.backup).exists()
    monkeypatch.setattr(journal, "MAX_BYTES", len(b"original"))
    journal.keep_before_overwrite(photo, journal.OP_EDIT)
    assert len(journal.list_entries()) == 1


def test_a_file_bigger_than_the_whole_budget_is_not_copied(photo, monkeypatch):
    monkeypatch.setattr(journal, "MAX_BYTES", 3)
    assert journal.keep_before_overwrite(photo, journal.OP_EDIT) is None


def test_a_missing_photo_or_a_failed_copy_returns_none(tmp_path, monkeypatch, caplog):
    assert journal.keep_before_overwrite(tmp_path / "gone.jpg", journal.OP_EDIT) is None
    photo = tmp_path / "p.png"
    photo.write_bytes(b"x")

    def refuse(*_args, **_kwargs):
        raise PermissionError("locked")

    monkeypatch.setattr(journal.shutil, "copy2", refuse)
    with caplog.at_level("WARNING", logger="Imervue.overwrite_journal"):
        assert journal.keep_before_overwrite(photo, journal.OP_EDIT) is None
    assert "Could not keep a copy" in caplog.text


def test_an_unreadable_or_malformed_index_starts_over(photo, caplog):
    directory = journal.journal_dir()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "journal.json").write_text("{not json", encoding="utf-8")
    with caplog.at_level("WARNING", logger="Imervue.overwrite_journal"):
        assert journal.list_entries() == []
    (directory / "journal.json").write_text(json.dumps([{"bad\nFAKE": 1}]), encoding="utf-8")
    with caplog.at_level("WARNING", logger="Imervue.overwrite_journal"):
        assert journal.list_entries() == []
    assert "malformed overwrite journal entry 1" in caplog.text
    assert "FAKE" not in caplog.text        # what the file holds stays out of the log
    assert journal.keep_before_overwrite(photo, journal.OP_EDIT) is not None
    assert len(journal.list_entries()) == 1


def test_a_failed_restore_write_keeps_the_entry(photo, monkeypatch):
    entry = journal.keep_before_overwrite(photo, journal.OP_EDIT)

    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(journal, "replace_atomically", boom)
    assert journal.restore_entry(entry.entry_id) is False
    assert entry.entry_id in {e.entry_id for e in journal.list_entries()}


def test_the_data_folder_is_per_user(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert journal.user_data_dir("win32") == tmp_path / "Imervue"
    assert journal.user_data_dir("linux").parts[-2:] == (".cache", "imervue")


# ---------------------------------------------------------------------------
# The writers keep a copy first
# ---------------------------------------------------------------------------

def test_save_over_source_keeps_the_original(tmp_path):
    from PIL import Image

    from Imervue.image.in_place_save import save_over_source
    path = tmp_path / "shot.png"
    Image.new("RGB", (4, 4), (10, 20, 30)).save(path)
    before = path.read_bytes()
    save_over_source(path, Image.new("RGB", (4, 4), (200, 0, 0)))
    entries = journal.list_entries()
    assert [e.operation for e in entries] == [journal.OP_EDIT]
    assert (journal.journal_dir() / entries[0].backup).read_bytes() == before


def test_rewrite_exif_keeps_the_original(tmp_path):
    from PIL import Image

    from Imervue.image.in_place_save import rewrite_exif
    path = tmp_path / "shot.jpg"
    Image.new("RGB", (4, 4)).save(path, exif=Image.Exif())
    rewrite_exif(path, lambda exif: exif.__setitem__(0x010E, "caption"))
    assert [e.operation for e in journal.list_entries()] == [journal.OP_METADATA]
