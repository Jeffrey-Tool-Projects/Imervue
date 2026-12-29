"""Missing counts belong to the whole folder, independent of the current matches."""
import os
from datetime import date, datetime
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool
from shiboken6 import isValid

from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gui import image_filter_presence
from Imervue.gui.image_filter_bar import MISSING_CHECK_LIMIT, missing_count
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.image.browser_state import ImageFilterSpec, detect_renamed_paths, filter_paths
from Imervue.image.browser_state_index import ImageMeta, ImageMetadataIndex


class _Files:
    """Record reads, optionally holding the first background stat across a view change."""

    def __init__(self, root, monkeypatch):
        self.here, self.gone, self.denied, self.busy, self.invalid = (
            str(root / f"{name}.jpg") for name in ("Here", "gone", "locked", "busy", "invalid")
        )
        self.stat = root.stat()
        self.answers = {
            self.here: self.stat, self.gone: FileNotFoundError(),
            self.denied: PermissionError(), self.busy: OSError(), self.invalid: ValueError(),
        }
        self.reads = []
        self.gui = get_ident()
        self.started = Event()
        self.release = Event()
        original = os.stat
        original_exists = os.path.exists

        def read(path, *args, **kwargs):
            name = str(path)
            if name not in self.answers:
                return original(path, *args, **kwargs)
            answer = self.answers[name]
            self.reads.append((name, get_ident() == self.gui))
            if get_ident() != self.gui and not self.started.is_set():
                self.started.set()
                self.release.wait(5)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def exists(path):
            # On Windows os.path.exists can bypass os.stat entirely.
            if str(path) not in self.answers:
                return original_exists(path)
            try:
                read(path)
            except (OSError, ValueError):
                return False
            return True

        monkeypatch.setattr(os, "stat", read)
        monkeypatch.setattr(os.path, "exists", exists)

    def wait_for_worker(self, pump_until):
        assert not self.reads
        assert pump_until(self.started.is_set)


@pytest.fixture
def files(tmp_path, monkeypatch):
    return _Files(tmp_path, monkeypatch)


class _Host(MainWindowFilterMixin, MainWindowMissingMixin, MainWindowFoldersMixin):
    def __init__(self):
        self.tree = SimpleNamespace(_tree_state=SimpleNamespace(root=""))
        self.viewer = SimpleNamespace(model=ImageModel(), current_index=0, tile_grid_mode=False)
        self._image_metadata_index = ImageMetadataIndex()
        self.bar = self._build_filter_row()
        self.toasts = []

    def refresh_list_view(self):
        pass

    def _toast_missing_result(self, key, count):
        self.toasts.append((key, count))

    def set_rows(self, rows):
        self.viewer._unfiltered_images = rows
        self.viewer.model.set_images(rows)
        self._update_filter_results(rows, rows)


@pytest.fixture
def host(qapp, files, monkeypatch):
    pool = QThreadPool()
    monkeypatch.setattr(image_filter_presence, "QThreadPool", SimpleNamespace(globalInstance=lambda: pool))
    window = _Host()
    window.pool = pool
    try:
        yield window
    finally:
        if isValid(window.bar):
            window.bar.deleteLater()
            QCoreApplication.sendPostedEvents(window.bar, QEvent.Type.DeferredDelete)
        files.release.set()
        assert pool.waitForDone(5000)
        pool.deleteLater()


def test_only_confirmed_absences_count_once_per_row_at_the_limit(files):
    rows = [files.gone] * (MISSING_CHECK_LIMIT - 4) + [
        files.here, files.denied, files.busy, files.invalid,
    ]
    assert missing_count([]) == 0
    assert missing_count(["", files.invalid + "\x00"]) == 0
    assert missing_count(rows + [files.gone]) is None
    assert not files.reads
    assert missing_count(rows) == MISSING_CHECK_LIMIT - 4
    assert files.reads == [(path, True) for path in dict.fromkeys(rows)]


def test_summary_is_immediate_and_a_burst_scans_one_folder_snapshot(host, files, pump_until, monkeypatch):
    rows = [files.here, files.gone, files.denied, files.gone, files.invalid]
    index = host._image_metadata_index
    absorbed = []
    absorb = index.observe_presence

    def record(stats, **kwargs):
        absorbed.append(get_ident())
        absorb(stats, **kwargs)

    monkeypatch.setattr(index, "observe_presence", record)
    for _ in range(4):
        host._update_filter_results(rows, [files.gone], current=files.here)
    rows.clear()
    assert "1 / 5" in host.bar.summary.text()
    assert not host.bar.retained.isHidden()
    files.wait_for_worker(pump_until)
    assert host.bar.missing.isHidden()
    files.release.set()
    assert pump_until(lambda: not host.bar.missing.isHidden())
    assert host.bar.missing.text().endswith("(2)")
    assert files.reads == [(p, False) for p in (files.here, files.gone, files.denied, files.invalid)]
    assert absorbed == [files.gui]
    assert index.peek(files.here) is None
    assert index.previous_stat(files.here).mtime_ns == files.stat.st_mtime_ns
    assert index.previous_stat(files.gone) is index.previous_stat(files.denied) is None


def test_same_rows_refresh_after_each_completed_scan_without_overwriting_new_metadata(
        host, files, pump_until):
    rows = [files.here, files.gone]
    host._update_filter_results(rows, rows)
    files.wait_for_worker(pump_until)
    previous = host._image_metadata_index
    host._image_metadata_index = ImageMetadataIndex()
    host._update_filter_results(rows, [])
    newer = ImageMeta(files.here, "here.jpg", ".jpg", 12, 123, None)
    host._image_metadata_index.absorb_stats([newer])
    files.release.set()
    assert pump_until(lambda: not host.bar.missing.isHidden())
    assert host._image_metadata_index.peek(files.here) is newer
    files.answers[files.gone] = files.stat
    host._update_filter_results(rows, rows)
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host.bar.missing.isHidden()
    assert previous.previous_stat(files.here) is None
    assert host._image_metadata_index.peek(files.here).mtime_ns == files.stat.st_mtime_ns
    assert files.reads == [(p, False) for p in rows] * 2


@pytest.mark.parametrize("replace", [False, True])
def test_cache_changes_during_a_check_take_precedence(host, files, pump_until, replace):
    index = host._image_metadata_index
    older = ImageMeta(files.here, "here.jpg", ".jpg", 10, 123, None)
    index.absorb_stats([older])
    host.set_rows([files.here])
    files.wait_for_worker(pump_until)
    index.discard(files.here)
    current = None
    if replace:
        current = ImageMeta(files.here, "here.jpg", ".jpg", 10, 123, None)
        index.absorb_stats([current])
    files.release.set()
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert index.peek(files.here) is current
    assert index.previous_stat(files.here) is current


def _write_photo(photo, year, size):
    Image.new("RGB", size).save(photo)
    stamp = datetime(year, 3, 10, 12).timestamp()
    os.utime(photo, (stamp, stamp))


def test_first_date_filter_after_rewrite_reads_beyond_the_primed_rows(host, tmp_path, pump_until):
    first, one, two = (tmp_path / name for name in ("first.png", "one.png", "two.png"))
    for photo in (first, one, two):
        _write_photo(photo, 2025, (3, 4))
    changed = [str(one), str(two)]
    rows = [str(first)] * 512 + changed
    host._image_metadata_index.prime(rows, limit=512)
    host.viewer._current_path = lambda: rows[0]
    host.viewer.deep_zoom = None
    host.viewer.update = Mock()
    host._save_current_folder_session = Mock()
    host.set_rows(rows)
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    for photo in (one, two):
        _write_photo(photo, 2026, (20, 12))
    host.date_from_filter.setText("2026-01-01")
    assert host.viewer.model.images == changed
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host.viewer.model.images == changed


def test_external_rewrite_refreshes_cached_date_dimensions_and_hash(host, tmp_path, pump_until):
    photo = tmp_path / "external.png"
    path = str(photo)
    index = host._image_metadata_index
    recent = ImageFilterSpec(date_from=date(2026, 1, 1))
    _write_photo(photo, 2025, (3, 4))
    assert filter_paths([path], recent, index) == []
    previous = index.get(path)
    digest = index.sample_hash(path)
    host.set_rows([path])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert index.peek(path) is previous

    _write_photo(photo, 2026, (20, 12))
    host.set_rows([path])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert filter_paths([path], recent, index) == [path]
    assert index.peek(path).width is None
    assert index.sample_hash(path) != digest
    assert index.get(path).width == 20


def test_uncached_observation_identifies_only_the_old_side_of_a_rename(host, tmp_path, pump_until):
    photo, candidate = tmp_path / "old.png", tmp_path / "candidate.png"
    path = str(photo)
    for item in (photo, candidate):
        _write_photo(item, 2025, (3, 4))
    index = host._image_metadata_index
    host.set_rows([path, str(candidate)])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    moved = str(photo.rename(tmp_path / "moved.png"))
    _write_photo(candidate, 2026, (20, 12))
    assert detect_renamed_paths([path], [str(candidate)], index) == {}
    # The old file can be seen as missing before the folder watcher reports its rename.
    host.set_rows([path])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert detect_renamed_paths([path], [moved], index) == {path: moved}
    assert index.peek(path) is None


@pytest.mark.parametrize("change", ["size", "time", "both", "missing", "rename", "fresh_match"])
def test_rename_to_a_returning_path_checks_the_file_now_on_disk(
        host, tmp_path, pump_until, change):
    old, target, other = (tmp_path / name for name in ("z.png", "a.png", "middle.png"))
    _write_photo(old, 2025, (15, 13))
    _write_photo(other, 2025, (23, 17))
    _write_photo(target, 2025, (22 if change == "fresh_match" else 15, 13))
    source, destination = str(old), str(target)
    middle = [str(other)] * 512
    before = [destination, *middle, source]
    surviving = before[1:]
    index = host._image_metadata_index
    index.prime(before, limit=512)
    if change in ("both", "rename", "fresh_match"):
        previous = index.get(destination)
        stale = index.sample_hash(destination)
    host.set_rows(before)
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    if change == "rename":
        original = os.stat(destination)
        assert index.get(destination) is previous

    target.unlink()
    assert detect_renamed_paths(before, surviving, index) == {}
    index.prime(surviving, limit=512)
    host.set_rows(surviving)
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert index.peek(source) is None and index.previous_stat(source) is not None

    moved = change in ("rename", "fresh_match")
    if moved:
        old.rename(target)
    else:
        old.unlink()
        if change != "missing":
            year = 2026 if change in ("time", "both") else 2025
            width = 175 if change in ("size", "both") else 15
            _write_photo(target, year, (width, 13))
    mapping = detect_renamed_paths(surviving, [destination, *middle], index)
    assert mapping == ({source: destination} if moved else {})
    if change == "rename":
        # Equal size and time, but the source replaced the original destination.
        refreshed = index.peek(destination)
        if os.path.samestat(original, os.stat(destination)):
            assert refreshed is previous  # No observable change on this filesystem.
        else:
            assert refreshed is not None and refreshed is not previous
            assert refreshed.file_id == index.previous_stat(source).file_id
            assert refreshed.width is None
    if change != "missing":
        stat, meta = target.stat(), index.get_stat(destination)
        assert (meta.size, meta.mtime_ns) == (stat.st_size, stat.st_mtime_ns)
    if change in ("both", "fresh_match"):
        assert index.get(destination).width == (15 if moved else 175)
        assert index.sample_hash(destination) != stale


def test_reused_destination_forgets_a_hash_even_without_cached_metadata(tmp_path):
    old, target = tmp_path / "source.png", tmp_path / "returning.png"
    _write_photo(old, 2025, (15, 13))
    _write_photo(target, 2025, (22, 13))
    source, destination = str(old), str(target)
    index = ImageMetadataIndex()
    index.prime([source])
    stale = index.sample_hash(destination)
    old.replace(target)
    assert detect_renamed_paths([source], [destination], index) == {source: destination}
    assert index.peek(destination) is None
    assert index.sample_hash(destination) != stale


@pytest.mark.parametrize("error", [PermissionError(), OSError(), ValueError()])
def test_unreadable_destination_cannot_match_its_cached_version(files, error):
    index = ImageMetadataIndex()
    files.answers[files.denied] = files.stat
    index.prime([files.here, files.denied])
    files.answers[files.denied] = error
    files.reads.clear()
    assert detect_renamed_paths([files.here], [files.denied] * 2, index) == {}
    assert files.reads == [(files.denied, True)]
    assert index.peek(files.denied) is None


def test_rename_checks_only_possible_destinations_once_without_priming_them(files):
    index = ImageMetadataIndex()
    assert detect_renamed_paths([files.gone], [files.here], index) == {}
    assert files.reads == [(files.gone, True)]
    index.prime([files.here])
    files.answers[files.gone] = files.stat
    files.reads.clear()
    assert detect_renamed_paths([files.here], [files.gone] * 2, index) == {files.here: files.gone}
    assert files.reads == [(files.gone, True)]
    assert index.peek(files.gone) is None


@pytest.mark.parametrize("action", ["discard", "move", "replace", "empty", "oversized"])
def test_old_rename_evidence_does_not_survive_invalidation(host, tmp_path, pump_until, action):
    photo = tmp_path / "old.png"
    path = str(photo)
    _write_photo(photo, 2025, (3, 4))
    index = host._image_metadata_index
    host.set_rows([path])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    moved = str(photo.rename(tmp_path / "moved.png"))
    if action == "discard":
        index.discard(path)
    elif action == "move":
        index.move(path, moved)
    else:
        length = {"replace": 1, "empty": 0, "oversized": MISSING_CHECK_LIMIT + 1}[action]
        host.set_rows([moved] * length)
        assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert detect_renamed_paths([path], [moved], index) == {}


def test_returning_to_same_folder_discards_its_old_inflight_result(host, files, pump_until, monkeypatch):
    shown = []
    original = host.bar.missing.setVisible

    def record(visible):
        if visible:
            shown.append((host.bar.missing.text(), get_ident()))
        original(visible)

    monkeypatch.setattr(host.bar.missing, "setVisible", record)
    first = [files.gone, files.gone, files.here]
    host._update_filter_results(first, [])
    files.wait_for_worker(pump_until)
    host._update_filter_results([files.busy], [])
    files.answers.update({files.gone: files.stat, files.here: FileNotFoundError()})
    host._update_filter_results(first, [])
    # Even when the debounce expires before the old read returns, only one job runs.
    assert pump_until(lambda: not host.bar.missing_scan._timer.isActive())
    assert files.reads == [(files.gone, False)]
    files.release.set()
    assert pump_until(lambda: host.bar.missing.text().endswith("(1)"))
    assert shown == [(host.bar.missing.text(), files.gui)]
    assert files.reads == [(p, False) for p in (files.gone, files.gone, files.here)]


def test_result_already_in_event_queue_cannot_seed_another_folder(host, files, pump_until):
    host._update_filter_results([files.here, files.gone], [])
    files.wait_for_worker(pump_until)
    files.release.set()
    # Finish the worker but keep its result queued until after changing the list.
    assert host.pool.waitForDone(5000)
    host._update_filter_results([files.busy], [])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host._image_metadata_index.previous_stat(files.here) is None
    assert host.bar.missing.isHidden()
    assert files.reads == [(p, False) for p in (files.here, files.gone, files.busy)]


def test_same_rows_after_worker_completion_supersede_a_queued_count(host, files, pump_until):
    host.set_rows([files.gone])
    files.wait_for_worker(pump_until)
    files.release.set()
    assert host.pool.waitForDone(5000)
    files.answers[files.gone] = files.stat
    counts = []
    host.bar.missing_scan.count_ready.connect(counts.append)
    host.set_rows([files.gone])
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert counts == [0]
    assert files.reads == [(files.gone, False)] * 2
    assert host.bar.missing.isHidden()


def test_missing_active_folder_clears_summary_and_abandons_its_count(
        host, files, tmp_path, pump_until):
    host._browse_mode = "grid"
    host.viewer.load_tile_grid_async = host.viewer.model.set_images
    host._view_stack = Mock()
    host.tree.set_root_path = Mock()
    host.breadcrumb = Mock()
    host.filename_label = Mock()
    rows = [files.gone, files.here]
    host.set_rows(rows)
    host._update_filter_results(rows, [], current=files.here)
    files.wait_for_worker(pump_until)
    host._handle_active_folder_missing(str(tmp_path / "removed"))
    assert not host.bar.summary.text() and host.bar.retained.isHidden()
    files.release.set()
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host.bar.missing.isHidden()
    assert files.reads == [(files.gone, False)]


@pytest.mark.parametrize("length", [0, MISSING_CHECK_LIMIT + 1])
def test_empty_or_oversized_folder_stops_an_inflight_count(host, files, pump_until, length):
    rows = [files.gone] * (MISSING_CHECK_LIMIT - 1) + [files.here]
    host._update_filter_results(rows, [])
    files.wait_for_worker(pump_until)
    host._update_filter_results([files.busy] * length, [])
    assert host.bar.missing.isHidden() == (length == 0)
    files.release.set()
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host.bar.missing.isHidden() == (length == 0)
    if length:
        assert "(" not in host.bar.missing.text()
    assert files.reads == [(files.gone, False)]


def test_destroying_bar_stops_after_the_blocked_file(host, files, pump_until):
    host._update_filter_results([files.here, files.gone], [])
    files.wait_for_worker(pump_until)
    host.bar.deleteLater()
    QCoreApplication.sendPostedEvents(host.bar, QEvent.Type.DeferredDelete)
    assert not isValid(host.bar)
    files.release.set()
    assert pump_until(lambda: host.pool.activeThreadCount() == 0)
    assert files.reads == [(files.here, False)]
    assert host._image_metadata_index.previous_stat(files.here) is None


@pytest.mark.parametrize("failure", ["start", "read"])
def test_failed_check_leaves_menu_available_and_retries_on_next_request(
        host, files, pump_until, monkeypatch, failure):
    def fail():
        raise RuntimeError("pool shutting down")

    files.release.set()
    with monkeypatch.context() as patch:
        if failure == "start":
            patch.setattr(image_filter_presence, "QThreadPool", SimpleNamespace(globalInstance=fail))
        else:
            patch.setitem(files.answers, files.gone, RuntimeError("worker failure"))
        host._update_filter_results([files.gone], [])
        assert pump_until(lambda: host.bar.missing_scan.is_idle)
        assert not host.bar.missing.isHidden() and "(" not in host.bar.missing.text()

    host._update_filter_results([files.gone], [])
    assert pump_until(lambda: host.bar.missing.text().endswith("(1)"))


@pytest.mark.parametrize("remaining", [2, MISSING_CHECK_LIMIT + 1])
def test_batch_remove_rechecks_once_then_skips_the_badge_rescan(host, files, remaining):
    kept = [files.here] * (remaining - 1) + [files.denied]
    host.set_rows([files.gone, *kept, files.gone])
    host._batch_remove_missing()
    assert host.viewer.model.images == kept
    assert host.toasts == [("missing_batch_removed_done", 2)]
    assert files.reads == [(p, True) for p in (files.gone, files.here, files.denied)]
    assert host.bar.missing.isHidden() == (remaining <= MISSING_CHECK_LIMIT)
    assert host.bar.missing_scan.is_idle
    if remaining > MISSING_CHECK_LIMIT:
        assert "(" not in host.bar.missing.text()


def test_restored_file_survives_batch_during_an_old_count(host, files, pump_until):
    rows = [files.gone, files.here]
    host.set_rows(rows)
    files.wait_for_worker(pump_until)
    files.answers[files.gone] = files.stat
    host._batch_remove_missing()
    assert host.viewer.model.images == rows
    assert host.toasts == [("missing_batch_removed_done", 0)]
    files.release.set()
    assert pump_until(lambda: host.bar.missing_scan.is_idle)
    assert host.bar.missing.isHidden()
    assert files.reads == [(files.gone, False), (files.gone, True), (files.here, True)]


def test_soft_deleted_rows_do_not_push_the_remaining_badge_above_the_limit(host, files):
    host.viewer.undo_stack = [{"mode": "delete", "deleted_paths": [files.denied]}]
    host.set_rows([files.gone, files.denied] + [files.here] * MISSING_CHECK_LIMIT)
    host._batch_remove_missing()
    assert host.viewer.model.images == [files.here] * MISSING_CHECK_LIMIT
    assert host.bar.missing.isHidden() and host.bar.missing_scan.is_idle
