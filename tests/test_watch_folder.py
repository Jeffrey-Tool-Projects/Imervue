"""Tests for watched-folder automation (detection + dispatch)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest

from Imervue.gui import watch_folder_dialog as watch
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_store import RecipeStore

from Imervue.system.watch_folder import (
    WatchFolderService,
    is_image,
    scan_images,
    select_new,
)


def test_is_image_extension_filter():
    assert is_image("photo.JPG")
    assert is_image("scan.tiff")
    assert not is_image("notes.txt")
    assert not is_image("archive.zip")


def test_scan_images_lists_only_images(tmp_path):
    (tmp_path / "a.png").write_bytes(b"\x00")
    (tmp_path / "b.jpg").write_bytes(b"\x00")
    (tmp_path / "c.txt").write_text("x")
    found = scan_images(str(tmp_path))
    assert any(p.endswith("a.png") for p in found)
    assert any(p.endswith("b.jpg") for p in found)
    assert not any(p.endswith("c.txt") for p in found)


def test_scan_images_leaves_out_mac_companions(tmp_path):
    # A Mac copies "._a.png" in beside "a.png"; running the watch's action on it fails.
    (tmp_path / "a.png").write_bytes(b"\x00")
    (tmp_path / "._a.png").write_bytes(b"\x00")
    assert scan_images(str(tmp_path)) == {str(tmp_path / "a.png")}


def test_a_tethered_raw_is_an_image():
    """A camera drops RAW into a watched folder; it used to be ignored."""
    for name in ("IMG_0001.CR3", "DSC_1.NEF", "P1.RW2", "shot.dng", "photo.heic", "a.avif"):
        assert is_image(name), name


def test_scan_images_finds_raw(tmp_path):
    (tmp_path / "IMG_0001.CR3").write_bytes(b"x")
    assert {Path(p).name for p in scan_images(str(tmp_path))} == {"IMG_0001.CR3"}


def test_scan_images_missing_dir_is_empty():
    assert scan_images("/no/such/folder/here") == set()


def test_select_new_is_set_difference():
    assert select_new({"a", "b"}, {"a", "b", "c"}) == ["c"]
    assert select_new({"a"}, {"a"}) == []


def test_service_dispatches_only_new_files(qapp, tmp_path):
    seen: list[str] = []
    service = WatchFolderService(processor=seen.append)
    emitted: list[int] = []
    service.processed.connect(emitted.append)

    (tmp_path / "first.png").write_bytes(b"\x00")
    service._root = str(tmp_path)
    service._seen = scan_images(str(tmp_path))  # prime — "first" is already known

    # A new image arrives.
    (tmp_path / "second.jpg").write_bytes(b"\x00")
    service._dispatch()
    assert [p.replace("\\", "/").split("/")[-1] for p in seen] == ["second.jpg"]
    assert emitted == [1]

    # No further files → no extra dispatch, no extra signal.
    service._dispatch()
    assert len(seen) == 1
    assert emitted == [1]


def test_service_processor_error_does_not_stop_batch(qapp, tmp_path):
    def boom(_path):
        raise RuntimeError("bad file")

    service = WatchFolderService(processor=boom)
    (tmp_path / "x.png").write_bytes(b"\x00")
    service._root = str(tmp_path)
    service._seen = set()
    # Must swallow the processor error and still report the batch.
    emitted: list[int] = []
    service.processed.connect(emitted.append)
    service._dispatch()
    assert emitted == [1]


def test_dialog_smoke(qapp):
    from Imervue.gui.watch_folder_dialog import WatchFolderDialog

    dialog = WatchFolderDialog(object())
    try:
        assert dialog._service.root == ""
        assert dialog._toggle is not None
    finally:
        dialog._service.stop()
        dialog.deleteLater()


class _Observer:
    def schedule(self, handler, root, *, recursive):
        self.handler = handler
        self.root = root
        self.recursive = recursive

    def start(self):
        self.stopped = self.joined = False

    def stop(self):
        self.stopped = True

    def join(self, timeout):
        self.joined = True


@pytest.fixture
def observers(monkeypatch):
    from watchdog import observers

    started = []

    def build():
        observer = _Observer()
        started.append(observer)
        return observer

    monkeypatch.setattr(observers, "Observer", build)
    return started


def test_recursive_arrivals_are_one_group_but_each_processor_is_attempted(
        qapp, tmp_path, observers):
    nested = tmp_path / "nested"
    nested.mkdir()
    hidden = tmp_path / ".hidden"
    hidden.mkdir()
    (nested / "known.png").write_bytes(b"old")
    calls, groups, counts = [], [], []

    def process(path):
        calls.append(path)
        if len(calls) == 1:
            raise ValueError("bad photo")

    service = WatchFolderService(processor=process)
    try:
        service.arrived.connect(groups.append)
        service.processed.connect(counts.append)
        assert service.start(str(tmp_path), recursive=True)
        assert observers[0].recursive
        for path in (nested / "z.png", tmp_path / "a.jpg", nested / "._z.png",
                     hidden / "x.jpg", tmp_path / ".private.jpg"):
            path.write_bytes(b"x")
        service._dispatch()
        service._dispatch()
        assert scan_images(str(tmp_path)) == {str(tmp_path / "a.jpg")}
        assert calls == [str(tmp_path / "a.jpg"), str(nested / "z.png")]
        assert groups == [calls] and counts == [2]
    finally:
        service.stop()
        service.deleteLater()


@pytest.mark.parametrize("recursive", [False, True])
@pytest.mark.parametrize("partial", [False, True])
def test_incomplete_scan_neither_primes_nor_forgets_earlier_photos(
        qapp, tmp_path, observers, monkeypatch, recursive, partial):
    folder = tmp_path / "album" if recursive else tmp_path
    folder.mkdir(exist_ok=True)
    (folder / "existing.png").write_bytes(b"old")
    scan = os.scandir
    unavailable = True

    class PartialScan:
        def __init__(self):
            self.entries = scan(folder)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.entries.close()

        def __iter__(self):
            return self

        def __next__(self):
            entry = next(self.entries, None)
            if entry is None:
                raise PermissionError(str(folder))
            return entry

    def interrupted(root):
        if not unavailable or os.fspath(root) != str(folder):
            return scan(root)
        if partial:
            return PartialScan()
        raise PermissionError(str(folder))

    monkeypatch.setattr(os, "scandir", interrupted)
    calls = []
    service = WatchFolderService(calls.append)
    try:
        assert not service.start(str(tmp_path), recursive=recursive)
        assert not observers and not service.root
        unavailable = False
        assert service.start(str(tmp_path), recursive=recursive)
        (tmp_path / "arrived.jpg").write_bytes(b"new")
        unavailable = True
        service._dispatch()
        assert not calls
        unavailable = False
        service._dispatch()
        assert calls == [str(tmp_path / "arrived.jpg")]
    finally:
        service.stop()
        service.deleteLater()


def test_startup_and_events_from_a_previous_session(
        qapp, tmp_path, observers, monkeypatch, pump_until):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    start = _Observer.start

    def during_start(observer):
        start(observer)
        (Path(observer.root) / "starting.png").write_bytes(b"new")

    monkeypatch.setattr(_Observer, "start", during_start)
    calls = []
    service = WatchFolderService(calls.append)
    service._debounce.setInterval(1)
    try:
        assert service.start(str(a))
        assert pump_until(lambda: calls == [str(a / "starting.png")])
        old = observers[0]
        assert not old.recursive
        worker = Thread(target=old.handler.on_any_event, args=(None,))
        worker.start()
        worker.join()
        assert service.start(str(b))
        assert old.stopped and old.joined
        service._debounce.stop()
        delivered = []
        QTimer.singleShot(0, lambda: delivered.append(True))
        assert pump_until(lambda: delivered)
        old.handler.on_any_event(None)
        assert not service._debounce.isActive() and len(calls) == 1
        observers[1].handler.on_any_event(None)
        assert pump_until(lambda: len(calls) == 2)
        assert calls[-1] == str(b / "starting.png")
    finally:
        service.stop()
        service.deleteLater()


@pytest.mark.parametrize("interrupt", ["processor", "arrived"])
def test_restarted_watch_stops_the_previous_delivery(qapp, tmp_path, observers, interrupt):
    calls, groups, counts = [], [], []
    other = tmp_path / "other"
    other.mkdir()

    def process(path):
        calls.append(path)
        if interrupt == "processor" and len(calls) == 1:
            service.start(str(other))

    def arrived(paths):
        groups.append(paths)
        if interrupt == "arrived" and len(groups) == 1:
            service.start(str(other))

    service = WatchFolderService(process)
    service.arrived.connect(arrived)
    service.processed.connect(counts.append)
    try:
        assert service.start(str(tmp_path))
        for name in ("a.png", "b.png"):
            (tmp_path / name).touch()
        service._dispatch()
        assert service.root == str(other) and not counts
        assert (len(calls), len(groups)) == ((1, 0) if interrupt == "processor" else (2, 1))
        (other / "c.png").touch()
        service._dispatch()
        assert counts == [1] and groups[-1] == [str(other / "c.png")]
    finally:
        service.stop()
        service.deleteLater()


@pytest.mark.parametrize("signal", ["scan_status_changed", "arrived", "processed", "restart"])
def test_nested_recheck_keeps_the_latest_snapshot_and_delivers_each_photo_once(
        qapp, tmp_path, observers, signal):
    folder = tmp_path / "watch"
    folder.mkdir()
    known, fresh, late = (folder / name for name in ("known.png", "fresh.png", "late.png"))
    known.touch()
    calls, nested = [], []
    service = WatchFolderService(calls.append)

    def recheck(*_args):
        if signal == "restart":
            service.start(str(tmp_path))
        elif not late.exists():
            late.touch()
            nested.append(service.recheck())

    try:
        assert service.start(str(folder))
        offline = folder.rename(tmp_path / "offline")
        assert service.recheck() is None and service.scan_failed
        offline.rename(folder)
        fresh.touch()
        event = service.scan_status_changed if signal == "restart" else getattr(service, signal)
        event.connect(recheck)
        result = service.recheck()
        if signal == "restart":
            assert result is None and service.root == str(tmp_path) and not calls
        else:
            expected = frozenset(map(str, (known, fresh, late)))
            assert result == service.recheck() == expected
            assert nested == [expected]
            assert sorted(calls) == [str(fresh), str(late)]
    finally:
        service.stop()
        service.deleteLater()


@pytest.fixture
def dialog(qapp, tmp_path, monkeypatch, observers, request):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    store = RecipeStore(tmp_path / "recipes.json")
    defaults = {"Night": Recipe(exposure=-1).to_dict()}
    settings = {"develop_presets": getattr(request, "param", defaults)}
    monkeypatch.setattr(watch, "user_setting_dict", settings)
    monkeypatch.setattr(watch, "recipe_store", store)
    monkeypatch.setattr(watch.language_wrapper, "language_word_dict", {
        "annotation_save_failed": "Cannot save", "image_issues_retry": "Try again",
        "jobs_pending": "Waiting", "duplicate_recursive": "Watch albums",
        "watch_folder_preset_required": "Save or choose a preset.",
        "watch_folder_preset_missing": "Select a working preset and try again.",
    })
    updates = []
    view = SimpleNamespace(reload_recipe_changes=updates.append)
    window = watch.WatchFolderDialog(view)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window._folder_edit.setText(str(incoming))
    window.show()
    try:
        yield window, incoming, store, updates
    finally:
        window._service.stop()
        window.close()
        window.deleteLater()


@pytest.mark.parametrize("dialog", [{}, {"Broken": "unreadable"}], indirect=True)
def test_watch_requires_a_readable_preset_before_start(dialog, observers):
    window, _, _, _ = dialog
    assert not window._toggle.isEnabled() and window._preset_combo.isEnabled()
    assert window._status.text() == "Save or choose a preset."
    window._toggle_watching()
    assert not window._service.root and not observers and not window._retry.isVisible()


@pytest.mark.parametrize("dialog", [
    {"A": {"exposure": "bad"}, "B": {"exposure": 1}},
    {"A": {"tone_curve_rgb": [[0]]}, "B": {"exposure": 1}},
    {"A": {"tone_curve_rgb": None}, "B": {"exposure": 1}},
], indirect=True)
def test_watch_can_switch_from_a_broken_preset_and_rechecks_on_start(dialog, observers):
    window, _, _, _ = dialog
    assert not window._toggle.isEnabled()
    window._preset_combo.setCurrentText("B")
    assert window._toggle.isEnabled() and not window._status.text()
    window._preset_store.delete("B")
    window._toggle.click()
    assert not observers and not window._toggle.isEnabled()
    window._preset_store.save("A", Recipe(exposure=1))
    window._preset_combo.setCurrentText("A")
    window._toggle.click()
    assert window._service.root and len(observers) == 1


def test_long_preset_names_do_not_widen_the_watch_dialog(dialog):
    from Imervue.gui.live_language import retranslate_widgets

    window, _, _, _ = dialog
    name = "A" * 200
    window._preset_store.save(name, Recipe(exposure=1))
    other = watch.WatchFolderDialog(None)
    try:
        combo = other._preset_combo
        assert combo.minimumSizeHint().width() <= window._preset_combo.minimumSizeHint().width()
        assert other.minimumSizeHint().width() <= window.minimumSizeHint().width()
        assert combo.currentText() == combo.toolTip() == name
        combo.setCurrentText("Night")
        retranslate_widgets([other], {"Night": "夜"})
        assert combo.currentText() == combo.toolTip() == "Night"
    finally:
        other.deleteLater()


def test_preset_loss_holds_arrivals_until_manual_retry_with_new_choice(dialog):
    window, incoming, store, updates = dialog
    window._toggle.click()
    window._preset_store.delete("Night")
    window._preset_store.save("Day", Recipe(exposure=1))
    first, gone, late, next_photo = (
        incoming / path for path in ("first.png", "gone.png", "late.png", "next.png"))
    first.write_bytes(b"first")
    gone.write_bytes(b"gone")
    window._service.recheck()
    assert "Select a working preset and try again." in window._status.text()
    assert "Waiting 2" in window._status.text() and window._retry.isVisible()
    assert window._toggle.isEnabled() and window._preset_combo.isEnabled()
    assert not window._preset_combo.currentText()
    window._retry.click()
    window._preset_combo.setCurrentText("Day")
    late.write_bytes(b"late")
    window._service.recheck()
    assert "Waiting 3" in window._status.text() and not updates and not len(store)
    gone.rename(incoming / "removed.txt")
    window._retry.click()
    assert [update.paths for update in updates] == [[str(first), str(late)]]
    assert not window._retry.isVisible() and window._count == 2
    assert all(store.get_for_path(str(p)).exposure == 1 for p in (first, late))
    window._preset_store.save("Day", Recipe(exposure=2))
    next_photo.write_bytes(b"next")
    window._service.recheck()
    assert window._count == 3 and store.get_for_path(str(next_photo)).exposure == 2
    window._preset_store.delete("Day")
    (incoming / "pending.png").write_bytes(b"pending")
    window._service.recheck()
    window._toggle.click()
    assert not window._service.root and window._pending is None and not window._toggle.isEnabled()


def test_watch_applies_one_sorted_group_including_selected_subfolders(
        dialog, observers, monkeypatch):
    window, incoming, store, updates = dialog
    album = incoming / "album"
    album.mkdir()
    old = album / "old.png"
    old.write_bytes(b"before")
    assert window._recursive.text() == "Watch albums" and not window._recursive.isChecked()
    window._recursive.setChecked(True)
    window._toggle.click()
    assert observers[0].recursive
    browse = window.layout().itemAt(0).layout().itemAt(2).widget()
    assert not any(c.isEnabled() for c in [browse, window._folder_edit, window._recursive])
    paths = [album / "b.png", incoming / "z.jpg", incoming / "a.jpg"]
    for path in paths:
        path.write_bytes(path.name.encode())
    writes = []
    save = store._write_entries_locked

    def count(entries):
        writes.append(len(entries))
        save(entries)

    monkeypatch.setattr(store, "_write_entries_locked", count)
    window._service._dispatch()
    window._service._dispatch()
    assert window._count == 3 and writes == [3] and len(updates) == 1
    assert updates[0].paths == sorted(map(str, paths))
    assert store.get_for_path(str(old)) is None
    assert updates[0].identities == {store.identity_for(path) for path in paths}
    window._preset_store.delete("Night")
    (incoming / "no-preset.png").write_bytes(b"no")
    window._service._dispatch()
    assert window._count == 3 and writes == [3] and len(updates) == 1


def test_observer_start_failure_keeps_the_folder_editable(dialog, observers, monkeypatch):
    window, _, _, _ = dialog

    def failed(_observer):
        raise RuntimeError("observer refused to start")

    monkeypatch.setattr(_Observer, "start", failed)
    window._toggle.click()
    assert observers[0].stopped and observers[0].joined
    assert not window._service.root and not window._service._debounce.isActive()
    assert window._status.text() == "Could not watch this folder."
    assert window._folder_edit.isEnabled() and window._recursive.isEnabled()


@pytest.mark.parametrize("failure", [PermissionError, ValueError, RuntimeError])
def test_refused_save_holds_arrivals_and_retries_the_frozen_preset(
        dialog, monkeypatch, failure):
    window, incoming, store, updates = dialog
    window._toggle.click()
    first, gone, late = (incoming / name for name in ("first.png", "gone.png", "late.jpg"))
    first.write_bytes(b"first")
    gone.write_bytes(b"gone")
    attempts = []
    write = store._write_entries_locked

    def refuse(entries):
        attempts.append(len(entries))
        raise failure("write blocked")

    monkeypatch.setattr(store, "_write_entries_locked", refuse)
    window._service._dispatch()
    assert attempts == [2] and not updates and not window._count
    assert not store.path.exists() and not len(store)
    assert "Cannot save" in window._status.text() and "Waiting" in window._status.text()
    assert window._retry.isVisible() and window._retry.text() == "Try again"
    assert not window._preset_combo.isEnabled()
    window._preset_store.save("Night", Recipe(exposure=1))
    late.write_bytes(b"late")
    window._service._dispatch()
    assert attempts == [2] and "3" in window._status.text()
    gone.rename(incoming / "removed.txt")
    monkeypatch.setattr(store, "_write_entries_locked", write)
    window._retry.click()
    assert window._count == 2 and not window._retry.isVisible()
    assert window._preset_combo.isEnabled() and "Cannot save" not in window._status.text()
    assert [update.paths for update in updates] == [[str(first), str(late)]]
    reopened = RecipeStore(store.path)
    assert all(reopened.get_for_path(str(p)).exposure == -1 for p in (first, late))


def test_unready_photos_retry_without_clobbering_a_successful_edit(dialog, monkeypatch):
    from Imervue.image import recipe_file_identity

    window, incoming, store, updates = dialog
    window._toggle.click()
    good, locked, empty = (incoming / name for name in ("ok.png", "busy.png", "copy.png"))
    good.write_bytes(b"ready")
    locked.write_bytes(b"writing")
    empty.touch()
    chunks = recipe_file_identity._identity_chunks

    def sample(path, stat):
        if path == locked:
            raise PermissionError("busy")
        return chunks(path, stat)

    with monkeypatch.context() as patch:
        patch.setattr(recipe_file_identity, "_identity_chunks", sample)
        window._service._dispatch()
    assert window._count == 1 and [u.paths for u in updates] == [[str(good)]]
    assert window._retry.isVisible() and store.get_for_path(str(empty)) is None
    store.set_for_path(str(good), Recipe(exposure=.5))
    empty.write_bytes(b"finished")
    window._retry.click()
    assert window._count == 3 and not window._retry.isVisible()
    assert [u.paths for u in updates] == [[str(good)], [str(locked), str(empty)]]
    assert store.get_for_path(str(good)).exposure == .5


@pytest.mark.parametrize("denied", [False, True])
def test_repeated_retries_resolve_aliases_without_overwriting_manual_edits(
        dialog, monkeypatch, denied):
    from Imervue.image import recipe_file_identity

    window, incoming, store, updates = dialog
    window._toggle.click()
    first, copy, last, second, other = (incoming / f"{letter}.png" for letter in "abcde")
    for path in (first, copy, last):
        path.write_bytes(b"one")
    held = {copy, last, other}
    chunks = recipe_file_identity._identity_chunks

    def sample(path, stat):
        if path in held:
            raise PermissionError("busy")
        return chunks(path, stat)

    monkeypatch.setattr(recipe_file_identity, "_identity_chunks", sample)
    window._service.recheck()
    assert [u.paths for u in updates] == [[str(first)]]
    store.set_for_path(str(first), Recipe(exposure=.5))
    held.remove(copy)
    second.write_bytes(b"two")
    other.write_bytes(b"two")
    if denied:
        def refuse(_entries):
            raise PermissionError("cannot save")

        with monkeypatch.context() as patch:
            patch.setattr(store, "_write_entries_locked", refuse)
            window._retry.click()
        assert window._count == 1 and len(updates) == 1
    window._retry.click()
    assert store.get_for_path(str(first)) == Recipe(exposure=.5)
    assert store.get_for_path(str(second)) == Recipe(exposure=-1)
    assert [u.paths for u in updates] == [[str(first)], [str(second)]]
    assert updates[-1].identities == {store.identity_for(second)}
    assert window._retry.isVisible()
    store.set_for_path(str(second), Recipe(exposure=.3))
    before = store.path.read_bytes()
    writes = []
    monkeypatch.setattr(store, "_write_entries_locked", writes.append)
    held.clear()
    window._retry.click()
    assert not writes and store.path.read_bytes() == before
    assert window._count == 2 and len(updates) == 2
    assert not window._retry.isVisible() and window._preset_combo.isEnabled()


def test_retry_an_empty_queue_unlocks_the_preset_without_saving(dialog):
    window, incoming, store, updates = dialog
    window._toggle.click()
    path = incoming / "empty.png"
    path.touch()
    window._service._dispatch()
    assert window._retry.isVisible() and not window._writer_timer.isActive()
    assert "Cannot save" in window._status.text()
    path.rename(incoming / "gone.txt")
    window._retry.click()
    assert window._preset_combo.isEnabled() and not window._retry.isVisible()
    assert not updates and not store.path.exists() and window._count == 0


def test_reader_does_not_block_the_windows_writer_probe(tmp_path):
    from Imervue.system.watch_folder import has_active_writer

    photo = tmp_path / "照片.bmp"
    photo.write_bytes(b"ready")
    with photo.open("rb"):
        assert not has_active_writer(str(photo))
    with photo.open("ab"):
        assert has_active_writer(str(photo)) == (sys.platform == "win32")
    assert not has_active_writer(str(photo))
    photo.rename(tmp_path / "moved.bmp")
    if sys.platform == "win32":
        with pytest.raises(OSError):
            has_active_writer(str(photo))
    else:
        assert not has_active_writer(str(photo))


@pytest.mark.parametrize("initial_bytes", [0, 65536])
def test_active_writer_waits_without_rescanning_then_applies_the_original_preset(
        dialog, monkeypatch, pump_until, initial_bytes):
    window, incoming, store, updates = dialog
    window._toggle.click()
    ready, copying = incoming / "ready.jpg", incoming / "copy.bmp"
    ready.write_bytes(b"ready")
    scans, ticks = [], []
    snapshot = window._service._snapshot

    def observe(root):
        scans.append(root)
        return snapshot(root)

    with copying.open("wb") as output:
        if initial_bytes:
            output.write(b"a" * initial_bytes)
            output.flush()
        assert copying.stat().st_size == initial_bytes
        if sys.platform != "win32":
            monkeypatch.setattr(watch, "has_active_writer",
                                lambda path: path == str(copying) and not output.closed)
        with ready.open("rb"):
            window._service.recheck()
        assert [update.paths for update in updates] == [[str(ready)]]
        assert window._count == len(store) == 1
        assert "Waiting 1" in window._status.text() and "Cannot save" not in window._status.text()
        assert window._writer_timer.isActive() and not window._retry.isVisible()
        assert not window._preset_combo.isEnabled()
        window._preset_store.save("Night", Recipe(exposure=.25))
        monkeypatch.setattr(window._service, "_snapshot", observe)
        window._writer_timer.timeout.connect(lambda: ticks.append(True))
        window._writer_timer.setInterval(5)
        assert pump_until(lambda: len(ticks) >= 2)
        assert not scans and len(updates) == 1
        output.write(b"finished")
    assert pump_until(lambda: window._count == 2)
    assert scans == [str(incoming)]
    assert not window._writer_timer.isActive() and window._preset_combo.isEnabled()
    assert [update.paths for update in updates] == [[str(ready)], [str(copying)]]
    assert RecipeStore(store.path).get_for_path(str(copying)) == Recipe(exposure=-1)


@pytest.mark.parametrize("event", ["scan", "save", "read", "empty", "stop", "close"])
def test_active_writer_stops_polling_on_failure_or_exit(dialog, monkeypatch, event):
    window, incoming, store, updates = dialog
    window._toggle.click()
    photo = incoming / "photo.bmp"
    photo.write_bytes(b"partial")
    writing = True
    monkeypatch.setattr(watch, "has_active_writer", lambda _path: writing)
    window._service.recheck()
    assert not updates and window._writer_timer.isActive()
    writing = False
    photo.write_bytes(b"" if event == "empty" else b"complete")

    def blocked(*_args):
        raise PermissionError("denied")

    if event == "stop":
        window._toggle.click()
    elif event == "close":
        window.reject()
    else:
        with monkeypatch.context() as patch:
            if event == "save":
                patch.setattr(store, "_write_entries_locked", blocked)
            if event == "read":
                patch.setattr(watch, "has_active_writer", blocked)
            if event == "scan":
                patch.setattr(os, "scandir", blocked)
            window._writer_timer.timeout.emit()
        assert window._retry.isVisible()
        photo.write_bytes(b"complete")
        window._service.recheck()
    assert not window._writer_timer.isActive() and not updates and not store.path.exists()
    if event not in ("stop", "close"):
        window._retry.click()
        assert window._count == len(updates) == 1 and not window._retry.isVisible()


@pytest.mark.parametrize("error", ["empty", "read", "save"])
def test_writer_never_retries_a_failed_sibling_automatically(dialog, monkeypatch, error):
    window, incoming, store, updates = dialog
    window._toggle.click()
    writer, sibling = incoming / "copying.bmp", incoming / "sibling.bmp"
    writer.write_bytes(b"copy")
    sibling.write_bytes(b"" if error == "empty" else b"data")

    def check(path):
        if path == str(writer):
            return True
        if error == "read":
            raise PermissionError("cannot open")
        return False

    def refuse(_entries):
        raise PermissionError("cannot publish")

    with monkeypatch.context() as patch:
        patch.setattr(watch, "has_active_writer", check)
        if error == "save":
            patch.setattr(store, "_write_entries_locked", refuse)
        window._service.recheck()
    assert "Cannot save" in window._status.text() and "Waiting 2" in window._status.text()
    assert not window._writer_timer.isActive() and window._retry.isVisible()
    sibling.write_bytes(b"complete")
    window._service.recheck()
    assert not updates and not store.path.exists()
    window._retry.click()
    assert [update.paths for update in updates] == [[str(writer), str(sibling)]]


def test_retry_requires_a_complete_scan_and_includes_unreported_arrivals(dialog, monkeypatch):
    window, incoming, store, updates = dialog
    window._toggle.click()
    first, latest = incoming / "a.png", incoming / "b.png"
    first.touch()
    window._service._dispatch()
    first.write_bytes(b"first")
    latest.write_bytes(b"latest")

    def interrupted(_folder):
        raise PermissionError("unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", interrupted)
        window._retry.click()
    assert not updates and window._retry.isVisible() and not store.path.exists()
    assert "Could not watch this folder." in window._status.text()
    window._retry.click()
    assert [u.paths for u in updates] == [[str(first), str(latest)]]
    assert window._count == 2 and not window._retry.isVisible()


@pytest.mark.parametrize("recovery", ["retry", "automatic", "refused"])
def test_failed_live_scan_can_recover_without_another_arrival(dialog, monkeypatch, recovery):
    window, incoming, store, updates = dialog
    old = incoming / "existing.png"
    old.write_bytes(b"existing")
    window._toggle.click()
    fresh = incoming / "lost.png"
    if recovery != "automatic":
        fresh.write_bytes(b"fresh")
    offline = incoming.rename(incoming.with_name("offline"))
    window._service._dispatch()
    assert window._retry.isVisible() and "Could not watch this folder." in window._status.text()
    offline.rename(incoming)
    attempts = []

    def refuse(entries):
        attempts.append(len(entries))
        raise PermissionError("refused")

    if recovery == "automatic":
        window._service._dispatch()
        assert not updates and not store.path.exists()
    else:
        if recovery == "refused":
            monkeypatch.setattr(store, "_write_entries_locked", refuse)
        window._retry.click()
        if recovery == "refused":
            assert attempts == [1] and not updates and "Cannot save" in window._status.text()
        else:
            assert [update.paths for update in updates] == [[str(fresh)]]
            assert window._count == 1
    assert "Could not watch this folder." not in window._status.text()
    assert window._retry.isVisible() == (recovery == "refused")


@pytest.mark.parametrize("exit_by", ["stop", "esc", "reject", "done", "close"])
def test_exit_stops_the_observer_timer_and_pending_batch(dialog, observers, exit_by):
    window, incoming, store, updates = dialog
    window._toggle.click()
    observer = observers[-1]
    (incoming / "copy.png").touch()
    window._service._dispatch()
    observer.handler.on_any_event(None)
    assert window._service._debounce.isActive()
    if exit_by == "stop":
        window._toggle.click()
    elif exit_by == "esc":
        QTest.keyClick(window, Qt.Key.Key_Escape)
    elif exit_by == "done":
        window.done(0)
    else:
        getattr(window, exit_by)()
    assert observer.stopped and observer.joined
    assert not window._service.root and not window._service._debounce.isActive()
    assert window._folder_edit.isEnabled() and window._recursive.isEnabled()
    assert window._preset_combo.isEnabled() and not window._status.text()
    assert not window._retry.isVisible() and not updates and not store.path.exists()
