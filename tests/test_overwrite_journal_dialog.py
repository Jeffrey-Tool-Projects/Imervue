"""Tests for File > Restore Overwritten Files…."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from Imervue.gui.overwrite_journal_dialog import (
    OverwriteJournalDialog,
    entry_row,
    open_overwrite_journal,
    operation_name,
)
from Imervue.system import overwrite_journal as journal


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"original")
    return path


def test_operation_names_and_rows(photo):
    assert operation_name(journal.OP_STRIP) == "Metadata stripped"
    assert operation_name("mystery") == "mystery"
    entry = journal.keep_before_overwrite(photo, journal.OP_EDIT)
    when, name, change, folder = entry_row(entry)
    assert len(when) == len("2026-12-21 10:00") and name == "photo.jpg"
    assert change == "Edit saved over the original" and folder == str(photo.parent.resolve())


def test_an_empty_journal_shows_the_note_and_disables_the_buttons(qapp):
    dialog = OverwriteJournalDialog(None)
    try:
        assert dialog._list.topLevelItemCount() == 0
        assert not dialog._empty.isHidden()
        assert not dialog._restore.isEnabled() and not dialog._forget.isEnabled()
        assert dialog.restore_selected() is False and dialog.forget_selected() is False
    finally:
        dialog.deleteLater()


def test_restore_puts_the_copy_back_and_announces_it(qapp, photo):
    journal.keep_before_overwrite(photo, journal.OP_EDIT)
    photo.write_bytes(b"edited")
    dialog = OverwriteJournalDialog(None)
    restored = []
    dialog.restored.connect(restored.append)
    try:
        assert dialog._list.topLevelItemCount() == 1 and dialog._restore.isEnabled()
        assert dialog.restore_selected() is True
        assert photo.read_bytes() == b"original"
        assert restored == [str(photo.resolve())]
        # The photo as it was before the restore is now the one listed.
        item = dialog._list.topLevelItem(0)
        assert item.text(2) == "Before a restore"
    finally:
        dialog.deleteLater()


def test_forget_removes_the_row(qapp, photo):
    journal.keep_before_overwrite(photo, journal.OP_ROTATE)
    dialog = OverwriteJournalDialog(None)
    try:
        assert dialog.forget_selected() is True
        assert dialog._list.topLevelItemCount() == 0 and not dialog._empty.isHidden()
    finally:
        dialog.deleteLater()


def test_open_reloads_the_viewer_and_toasts_after_a_restore(qapp, photo, monkeypatch):
    from PySide6.QtWidgets import QWidget
    journal.keep_before_overwrite(photo, journal.OP_EDIT)
    host = QWidget()
    reloads, toasts = [], []
    host.viewer = SimpleNamespace(reload_current_image_with_recipe=lambda: reloads.append(1))
    host.toast = SimpleNamespace(success=toasts.append)
    try:
        dialog = open_overwrite_journal(host)
        assert open_overwrite_journal(host) is dialog          # one list at a time
        dialog.restore_selected()
        assert reloads == [1] and toasts == ["Restored photo.jpg"]
        dialog.close()
    finally:
        host.deleteLater()
