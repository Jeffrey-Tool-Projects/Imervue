"""Tests for the Culling dialog's reject-delete flow.

Deleting rejects is real disk I/O plus one library-index write per file, so
it runs on a :class:`FilePurgeWorker`. Disk tests run the worker inline on
temporary files. Close and retirement tests use real threads with a simulated
purge. Every test uses a temporary index.
"""
from __future__ import annotations

from contextlib import nullcontext
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QThread, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMessageBox, QWidget
from shiboken6 import isValid

from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.view_resources import ViewResourcesMixin
from Imervue.gui.culling_dialog import CullingDialog
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.library import image_index
from Imervue.multi_language.language_wrapper import language_wrapper


@pytest.fixture(autouse=True)
def _inline_worker_only(monkeypatch, request):
    """Keep ``FilePurgeWorker.start`` from spawning its thread.

    ``_drain`` runs the worker body inline; if the dialog's ``start()`` also
    launched the real thread, both would delete the same files and whichever
    lost the race logged ``Batch delete failed`` and reported the path as
    failed — the flake these tests used to show about one run in three.
    """
    if "threaded_purge" in request.fixturenames:
        return
    from Imervue.system import trash_ops
    monkeypatch.setattr(trash_ops.FilePurgeWorker, "start", lambda self, *_a: None)


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path):
    image_index.set_db_path(tmp_path / "library.db")
    try:
        yield
    finally:
        image_index.close()


class _ToastSpy:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def success(self, msg):
        self.calls.append(("success", msg))

    def info(self, msg):
        self.calls.append(("info", msg))

    def warning(self, msg):
        self.calls.append(("warning", msg))


class _FakeViewer(ViewResourcesMixin):
    def __init__(self, images):
        self.model = ImageModel()
        self.model.set_images(images)
        self.tile_grid_mode = True
        self.current_index = 0
        self.deep_zoom = self._deep_zoom_loading = self._deep_zoom_path = None
        self.tile_manager = self._animation = None
        self.undo_stack = []
        self.opened = []
        self._unfiltered_images = None
        self.cleared = False
        self.loaded: list[str] | None = None

    def clear_tile_grid(self):
        self.cleared = True

    def load_tile_grid_async(self, paths):
        self.loaded = list(paths)

    def update(self):
        """The wall repaints after an auto-cull flags photos."""

    def _current_path(self):
        images = self.model.images
        return images[self.current_index] if 0 <= self.current_index < len(images) else None

    def _current_gl_context(self):
        return nullcontext()

    def _schedule_settle_refit(self):
        """The surviving image is kept at its current fit."""

    def load_deep_zoom_image(self, path):
        self.opened.append(path)
        self.deep_zoom = self._deep_zoom_path = path


@pytest.fixture(autouse=True)
def _incremental_sync(monkeypatch):
    from Imervue.gpu_image_view import tile_loader
    monkeypatch.setattr(tile_loader, "sync_tile_grid_incremental",
                        lambda viewer, paths: setattr(viewer, "loaded", list(paths)))


@pytest.fixture
def fake_ui(qapp):
    """A real QWidget that quacks like the main window for the dialog parent."""

    class _FakeUI(QWidget, MainWindowFoldersMixin):
        def refresh_list_view(self):
            """No separate list table is attached."""

    ui = _FakeUI()
    ui.viewer = _FakeViewer([])
    ui.viewer.main_window = ui
    ui.toast = _ToastSpy()
    ui.progress: list[tuple[int, int]] = []
    ui.show_progress = lambda done, total: ui.progress.append((done, total))
    return ui


def _make_images(tmp_path, count):
    paths = []
    for i in range(count):
        path = tmp_path / f"shot_{i}.png"
        path.write_bytes(b"x")
        paths.append(str(path))
    return paths


def _answer_list(monkeypatch, accepted: bool, shown: list | None = None):
    """Answer the file-list confirmation; record the files it listed."""
    from Imervue.gui import dialog_rows

    def fake_exec(dialog):
        if shown is not None:
            shown.extend(dialog.file_list.item(i).toolTip()
                         for i in range(dialog.file_list.count()))
        return QDialog.DialogCode.Accepted if accepted else QDialog.DialogCode.Rejected

    monkeypatch.setattr(dialog_rows.PathListConfirmation, "exec", fake_exec)


def _confirm_yes(monkeypatch):
    _answer_list(monkeypatch, True)


def _drain(dlg):
    """Run the pending worker's body inline, then let its slot fire."""
    worker = dlg._worker
    assert worker is not None, "no delete worker was started"
    worker.run()


def _cleanup_thread(dialog, worker, pump_until):
    if isValid(worker):
        assert worker.wait(10000)
    assert pump_until(lambda: not getattr(dialog, "_worker_retiring", False))
    dialog.deleteLater()


@pytest.fixture
def threaded_purge(fake_ui, monkeypatch, qapp, pump_until):
    """Block only the simulated disk step. Release and join every thread even on failure."""
    from Imervue.system import trash_ops

    entered, release, exit_allowed = Event(), Event(), Event()
    calls, ended = [], []

    def purge(paths, trash, report):
        calls.append((list(paths), list(trash), QThread.currentThread() is qapp.thread()))
        report(0, len(paths))
        entered.set()
        if not release.wait(10):
            raise TimeoutError("purge was never released")
        report(len(paths), len(paths))
        return ["gone"], ["locked"]

    monkeypatch.setattr(trash_ops, "purge_batch", purge)
    fake_ui.viewer.model.set_images(["gone", "kept", "locked"])
    for path in ("gone", "locked"):
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    dlg = CullingDialog(fake_ui)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dlg.finished.connect(lambda code: ended.append((code, fake_ui.viewer.loaded)))
    dlg.show()
    dlg._start_reject_delete(["gone", "locked"])
    worker = dlg._worker
    try:
        assert pump_until(entered.is_set)
        assert calls == [(["gone", "locked"], [], False)]
        yield SimpleNamespace(dialog=dlg, worker=worker, release=release, ended=ended,
                              exit_allowed=exit_allowed)
    finally:
        release.set()
        exit_allowed.set()
        _cleanup_thread(dlg, worker, pump_until)


@pytest.mark.parametrize(("request_close", "expected"), [
    ("close", 0), ("reject", 0), ("escape", 0), ("accept", 1), ("done", 7),
])
def test_close_during_permanent_delete_preserves_the_result_and_first_close_code(
        threaded_purge, fake_ui, pump_until, request_close, expected):
    run = threaded_purge
    dlg = run.dialog
    if request_close == "escape":
        QTest.keyClick(dlg, Qt.Key.Key_Escape)
    elif request_close == "done":
        dlg.done(expected)
    else:
        getattr(dlg, request_close)()
    assert not run.ended and dlg.isVisible() and run.worker.isRunning()
    dlg.done(8)
    fake_ui.viewer.model.set_images(["locked", "new", "gone"])
    run.release.set()
    assert pump_until(lambda: bool(run.ended))
    assert run.ended == [(expected, ["locked", "new"])]
    assert image_index.cull_states() == {"locked": "reject"}
    assert [kind for kind, _ in fake_ui.toast.calls] == ["success", "warning"]
    assert dlg._worker is None and not dlg.isVisible()


def test_close_after_native_exit_still_delivers_the_already_queued_purge_result(
        threaded_purge, pump_until):
    run = threaded_purge
    run.release.set()
    # Finish the native thread without processing a single GUI event.
    assert run.worker.wait(10000)
    run.dialog.reject()
    assert not run.ended
    assert pump_until(lambda: bool(run.ended))
    assert run.ended == [(0, ["kept", "locked"])]


def test_nested_events_during_purge_completion_cannot_close_before_the_view_updates(
        threaded_purge, fake_ui, qapp, pump_until):
    from Imervue.plugin.worker_retirement import drain_retiring_workers

    run = threaded_purge
    fake_ui.toast.success = lambda _message: qapp.processEvents()
    run.dialog.reject()
    run.release.set()
    # Queue both the disk result and the join before delivering the first event.
    assert run.worker.wait(10000)
    drain_retiring_workers()
    assert pump_until(lambda: bool(run.ended))
    assert run.ended == [(0, ["kept", "locked"])]


@pytest.mark.parametrize("close_early", [False, True])
def test_slow_exit_delivers_purge_once_and_retires_only_once(
        threaded_purge, fake_ui, qapp, pump_until, close_early):
    from Imervue.plugin import worker_retirement

    run = threaded_purge
    dlg = run.dialog
    posted = Event()

    def hold_exit(*_):
        if QThread.currentThread() is not qapp.thread():
            posted.set()
            run.exit_allowed.wait(10)

    run.worker.finished_with.connect(hold_exit, Qt.ConnectionType.DirectConnection)
    if close_early:
        dlg.reject()
    run.release.set()
    assert pump_until(lambda: posted.is_set() and fake_ui.viewer.loaded is not None)
    assert run.worker.isRunning() and not run.ended
    assert not dlg.isEnabled() and language_wrapper.language_word_dict["worker_finishing"] in dlg.windowTitle()
    assert sum(run.worker in job._workers for job in worker_retirement._RETIRING) == 1
    run.worker.finished_with.emit(["gone"], ["locked"])
    assert [kind for kind, _ in fake_ui.toast.calls] == ["success", "warning"]
    dlg.done(9)
    run.exit_allowed.set()
    assert pump_until(lambda: bool(run.ended))
    assert run.ended == [(0 if close_early else 1, ["kept", "locked"])]


def test_filter_and_rapid_submissions_do_not_abandon_a_purge(threaded_purge, fake_ui, pump_until):
    run = threaded_purge
    dlg = run.dialog
    assert not any(button.isEnabled() for button in (dlg._apply_btn, dlg._delete_btn, dlg._auto_btn))
    dlg._apply_filter()
    assert not fake_ui.viewer.cleared and dlg._worker is run.worker
    dlg._auto_cull()
    dlg._delete_rejects()
    dlg._start_reject_delete(["other"])
    assert dlg._worker is run.worker
    run.release.set()
    assert pump_until(lambda: bool(run.ended))
    assert run.ended == [(1, ["kept", "locked"])]


def test_reject_still_cancels_an_auto_cull_without_applying_its_result(fake_ui, pump_until):
    from Imervue.gui.culling_dialog import _AutoCullWorker

    entered, release = Event(), Event()

    def hold_start():
        entered.set()
        release.wait(10)

    dlg = CullingDialog(fake_ui)
    worker = dlg._worker = _AutoCullWorker([])
    worker.started.connect(hold_start, Qt.ConnectionType.DirectConnection)
    worker.done.connect(dlg._auto_cull_finished)
    ended = []
    dlg.finished.connect(ended.append)
    worker.start()
    try:
        assert pump_until(entered.is_set)
        dlg.reject()
        assert worker.isInterruptionRequested() and dlg._worker is None
        assert language_wrapper.language_word_dict["worker_cancelling"] in dlg.windowTitle()
        release.set()
        assert pump_until(lambda: ended == [0])
        assert not fake_ui.toast.calls
    finally:
        release.set()
        _cleanup_thread(dlg, worker, pump_until)


@pytest.mark.parametrize("cancel", [True, False])
def test_queued_auto_cull_result_applies_once_only_while_current(
        fake_ui, monkeypatch, qapp, pump_until, cancel):
    from Imervue.gui import culling_dialog

    monkeypatch.setattr(culling_dialog, "plan_auto_cull", lambda method, paths: (paths[:1], paths[1:]))
    repaints, processed = [], Event()
    fake_ui.viewer.update = lambda: repaints.append(QThread.currentThread())
    dlg = CullingDialog(fake_ui, paths=["best", "soft"])
    dlg._auto_cull()
    worker = dlg._worker
    try:
        # Let the worker emit and exit, keeping its signal queued until after Reject.
        assert worker.wait(10000)
        assert not repaints and not fake_ui.toast.calls
        if cancel:
            dlg.reject()
        QTimer.singleShot(0, dlg, processed.set)
        assert pump_until(processed.is_set)
        assert dlg._worker is None
        if cancel:
            assert image_index.cull_states() == {}
            assert not repaints and not fake_ui.toast.calls
        else:
            assert image_index.cull_states() == {"best": "pick", "soft": "reject"}
            assert dlg._auto_btn.isEnabled() and dlg._method.isEnabled()
            worker.done.emit(["best"], ["soft"])
            assert repaints == [qapp.thread()] and len(fake_ui.toast.calls) == 1
    finally:
        _cleanup_thread(dlg, worker, pump_until)


@pytest.fixture
def delayed_delete(fake_ui, monkeypatch):
    """Use the actual wall sync and deep-zoom reconciliation, with no GPU, files or threads."""
    from Imervue.gpu_image_view import tile_loader, tile_loader_sync

    monkeypatch.setattr(tile_loader, "sync_tile_grid_incremental",
                        tile_loader_sync.sync_tile_grid_incremental)
    monkeypatch.setattr(tile_loader_sync, "_drop_tile_path", lambda *_: None)
    monkeypatch.setattr(tile_loader, "_spawn_thumbnail_workers", lambda *_: None)
    monkeypatch.setattr(tile_loader, "start_offline_sweep", lambda *_: None)
    viewer = fake_ui.viewer
    viewer._cancel_tile_workers = lambda: None
    viewer._load_generation = 0
    viewer.tile_cache = {}
    viewer.focused_tile_index = 0
    viewer.selected_tiles = set()
    viewer.model.set_images(["a", "b", "c", "d"])
    image_index.set_cull_state("b", image_index.CULL_REJECT)
    image_index.set_cull_state("c", image_index.CULL_REJECT)
    _confirm_yes(monkeypatch)
    dlg = CullingDialog(fake_ui)
    try:
        dlg._delete_rejects()
        assert dlg._worker is not None
        yield dlg
        assert dlg.result() == QDialog.DialogCode.Accepted
    finally:
        dlg.deleteLater()


def test_completion_prunes_the_live_wall_and_full_folder_independently(delayed_delete, fake_ui):
    viewer = fake_ui.viewer
    viewer.model.set_images(["e", "b", "d", "c"])
    viewer._unfiltered_images = ["a", "d", "e", "c", "b"]
    viewer.current_index = viewer.focused_tile_index = 2
    viewer.selected_tiles = {"b", "c", "e"}
    delayed_delete._worker.finished_with.emit(["b"], ["c"])
    assert viewer.model.images == ["e", "d", "c"]
    assert viewer._unfiltered_images == ["a", "d", "e", "c"]
    assert viewer.current_index == viewer.focused_tile_index == 1
    assert viewer.selected_tiles == {"c", "e"}
    assert image_index.filter_by_cull(["b", "c"], "reject") == ["c"]


@pytest.mark.parametrize(("visible", "full", "failed", "expected_full"), [
    (["new"], ["new", "other"], [], ["new", "other"]),
    (["d"], ["d", "b", "a"], [], ["d", "a"]),
    (["d", "b"], ["a", "d", "b"], ["b", "c"], ["a", "d", "b"]),
    ([], [], [], []),
])
def test_no_visible_removals_leave_the_current_view_alone(
        delayed_delete, fake_ui, visible, full, failed, expected_full):
    viewer = fake_ui.viewer
    viewer.model.set_images(visible)
    viewer._unfiltered_images = full
    viewer.tile_grid_mode = False
    viewer.deep_zoom = visible[0] if visible else None
    original = viewer.model.images
    delayed_delete._worker.finished_with.emit([] if failed else ["b", "c"], failed)
    assert viewer.model.images is original
    assert viewer._unfiltered_images == expected_full
    assert viewer._load_generation == 0 and not viewer.tile_grid_mode
    assert viewer.deep_zoom == (visible[0] if visible else None)
    assert image_index.filter_by_cull(["b", "c"], "reject") == failed


@pytest.mark.parametrize("loading", [False, True])
@pytest.mark.parametrize(("current", "expected", "opened"), [
    ("d", "d", []), ("b", "d", ["d"]),
])
def test_completion_reconciles_displayed_or_loading_photo(
        delayed_delete, fake_ui, loading, current, expected, opened):
    viewer = fake_ui.viewer
    viewer.tile_grid_mode = False
    viewer.current_index = viewer.model.images.index(current)
    viewer._deep_zoom_path = current
    if loading:
        viewer._deep_zoom_loading = current
    else:
        viewer.deep_zoom = current
    delayed_delete._worker.finished_with.emit(["b", "c"], [])
    assert viewer.model.images == ["a", "d"] and viewer._unfiltered_images is None
    assert not viewer.tile_grid_mode and viewer.current_index == 1
    assert (viewer._deep_zoom_loading or viewer.deep_zoom) == expected
    assert viewer.opened == opened


@pytest.mark.parametrize("loading", [False, True])
def test_removing_the_last_photo_ignores_queued_preview_and_full_load(delayed_delete, fake_ui, loading):
    from Imervue.gpu_image_view.deep_zoom_loading import DeepZoomLoadingMixin

    viewer = fake_ui.viewer
    viewer.model.set_images(["b"])
    viewer.tile_grid_mode = False
    viewer._deep_zoom_path = "b"
    viewer._deep_zoom_loading = "b" if loading else None
    viewer.deep_zoom = None if loading else "b"
    delayed_delete._worker.finished_with.emit(["b", "c"], [])
    assert viewer.tile_grid_mode and viewer.model.images == [] and viewer.current_index == 0
    assert viewer._deep_zoom_loading is None and viewer.deep_zoom is None
    DeepZoomLoadingMixin._on_deep_zoom_preview_loaded(viewer, object(), "b")
    DeepZoomLoadingMixin._on_deep_zoom_loaded(viewer, object(), "b")
    assert viewer.deep_zoom is None and not viewer.opened


@pytest.fixture
def pending_ui(fake_ui):
    viewer = fake_ui.viewer
    viewer._unfiltered_images = ["pending", "visible", "external", "restored"]
    viewer.model.set_images(["visible", "restored"])
    viewer.undo_stack = [
        {"mode": "delete", "deleted_paths": ["pending"]},
        {"mode": "delete_external", "deleted_paths": ["external"]},
        {"mode": "delete", "deleted_paths": ["restored"], "restored": True},
    ]
    return fake_ui


@pytest.mark.parametrize("state", ["all", "reject"])
def test_filter_omits_pending_deletes_but_keeps_them_available_for_undo(pending_ui, state):
    viewer = pending_ui.viewer
    original = viewer._unfiltered_images.copy()
    for path in original:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    dlg = CullingDialog(pending_ui)
    try:
        dlg._radios[state].setChecked(True)
        dlg._apply_filter()
        assert viewer.loaded == ["visible", "restored"]
        assert viewer._unfiltered_images == original
    finally:
        dlg.deleteLater()


@pytest.mark.parametrize(("scope", "eligible"), [
    (None, ["visible", "restored"]), (["external", "restored"], ["restored"]), (["pending"], []),
])
def test_auto_cull_never_falls_back_to_the_folder_for_a_pending_selection(
        pending_ui, monkeypatch, scope, eligible):
    from Imervue.gui.culling_dialog import _AutoCullWorker
    monkeypatch.setattr(_AutoCullWorker, "start", lambda self: None)
    dlg = CullingDialog(pending_ui, paths=scope)
    try:
        dlg._auto_cull()
        assert (dlg._worker._paths if dlg._worker else []) == eligible
    finally:
        dlg.deleteLater()


def test_auto_cull_ignores_soft_deletes_that_happened_while_it_ran(pending_ui):
    dlg = CullingDialog(pending_ui)
    try:
        dlg._on_auto_cull_done(["visible", "pending"], ["external", "restored"])
        assert image_index.cull_states() == {"visible": "pick", "restored": "reject"}
    finally:
        dlg.deleteLater()


def test_confirmation_and_worker_exclude_pending_paths_even_if_newly_hidden(pending_ui, monkeypatch):
    from Imervue.gui import culling_dialog

    viewer = pending_ui.viewer
    for path in viewer._unfiltered_images:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    shown = []

    def confirm(dialog, title, prompt, paths, button):
        shown.extend(paths)
        viewer.undo_stack.append({"mode": "delete", "deleted_paths": ["restored"]})
        return True

    monkeypatch.setattr(culling_dialog, "confirm_paths", confirm)
    dlg = CullingDialog(pending_ui)
    try:
        dlg._delete_rejects()
        assert shown == ["visible", "restored"]
        assert dlg._worker._paths == ["visible"]
        dlg._worker.finished_with.emit(["visible"], [])
        assert viewer._unfiltered_images == ["pending", "external", "restored"]
        assert image_index.filter_by_cull(viewer._unfiltered_images, "reject") == viewer._unfiltered_images
    finally:
        dlg.deleteLater()


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


def test_delete_rejects_removes_files_and_reloads_the_grid(
        qapp, fake_ui, tmp_path, monkeypatch):
    from pathlib import Path

    paths = _make_images(tmp_path, 4)
    for path in paths[:2]:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    assert not Path(paths[0]).exists()
    assert not Path(paths[1]).exists()
    assert all(Path(p).exists() for p in paths[2:])
    # The deleted tiles leave the wall; the survivors keep theirs.
    assert fake_ui.viewer.loaded == paths[2:]
    assert fake_ui.viewer.cleared is False
    assert fake_ui.viewer._unfiltered_images is None
    assert [kind for kind, _msg in fake_ui.toast.calls] == ["success"]
    dlg.deleteLater()


def test_delete_rejects_clears_the_index_rows(qapp, fake_ui, tmp_path, monkeypatch):
    paths = _make_images(tmp_path, 2)
    for path in paths:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    # Every deleted path is unflagged again, in one transaction.
    assert image_index.filter_by_cull(paths, "reject") == []
    dlg.deleteLater()


def test_delete_rejects_reports_progress(qapp, fake_ui, tmp_path, monkeypatch):
    paths = _make_images(tmp_path, 3)
    for path in paths:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    assert fake_ui.progress[-1] == (3, 3)
    dlg.deleteLater()


# ---------------------------------------------------------------------------
# Guards and edge cases
# ---------------------------------------------------------------------------


def test_no_rejects_starts_no_worker(qapp, fake_ui, tmp_path, monkeypatch):
    fake_ui.viewer.model.images = _make_images(tmp_path, 2)
    seen: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda *a, **kw: seen.append("info"))

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()

    assert dlg._worker is None
    assert seen == ["info"]
    dlg.deleteLater()


def test_declining_the_confirmation_deletes_nothing(
        qapp, fake_ui, tmp_path, monkeypatch):
    from pathlib import Path

    paths = _make_images(tmp_path, 2)
    for path in paths:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    _answer_list(monkeypatch, False)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()

    assert dlg._worker is None
    assert all(Path(p).exists() for p in paths)
    dlg.deleteLater()


def test_second_delete_is_ignored_while_one_is_running(
        qapp, fake_ui, tmp_path, monkeypatch):
    paths = _make_images(tmp_path, 2)
    for path in paths:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    first = dlg._worker
    dlg._delete_rejects()

    assert dlg._worker is first
    _drain(dlg)
    dlg.deleteLater()


def test_missing_reject_file_does_not_fail_the_batch(
        qapp, fake_ui, tmp_path, monkeypatch):
    from pathlib import Path

    paths = _make_images(tmp_path, 2)
    gone = str(tmp_path / "already_gone.png")
    for path in [*paths, gone]:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = [*paths, gone]
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    assert all(not Path(p).exists() for p in paths)
    # The vanished path counts as gone too — it must not survive in the grid.
    assert fake_ui.viewer.loaded == []
    assert image_index.filter_by_cull([*paths, gone], "reject") == []
    dlg.deleteLater()


def test_undeletable_reject_keeps_its_tile_and_flag(
        qapp, fake_ui, tmp_path, monkeypatch):
    from pathlib import Path

    paths = _make_images(tmp_path, 1)
    stubborn = tmp_path / "locked_dir"   # a directory can't be unlinked
    stubborn.mkdir()
    rejects = [*paths, str(stubborn)]
    for path in rejects:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = rejects
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    assert not Path(paths[0]).exists()
    assert stubborn.exists()
    assert fake_ui.viewer.loaded == [str(stubborn)]
    assert image_index.filter_by_cull(rejects, "reject") == [str(stubborn)]
    dlg.deleteLater()


def test_the_confirmation_lists_every_reject(qapp, fake_ui, tmp_path, monkeypatch):
    """A count alone hid which files were about to be deleted for good."""
    paths = _make_images(tmp_path, 3)
    for path in paths[:2]:
        image_index.set_cull_state(path, image_index.CULL_REJECT)
    fake_ui.viewer.model.images = paths
    shown: list[str] = []
    _answer_list(monkeypatch, False, shown)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()

    assert shown == paths[:2]
    dlg.deleteLater()


def test_undeletable_rejects_are_named_in_a_warning(qapp, fake_ui, tmp_path, monkeypatch):
    stubborn = tmp_path / "locked_dir"
    stubborn.mkdir()
    image_index.set_cull_state(str(stubborn), image_index.CULL_REJECT)
    fake_ui.viewer.model.images = [str(stubborn)]
    _confirm_yes(monkeypatch)

    dlg = CullingDialog(fake_ui)
    dlg._delete_rejects()
    _drain(dlg)

    warnings = [msg for kind, msg in fake_ui.toast.calls if kind == "warning"]
    assert len(warnings) == 1
    assert "locked_dir" in warnings[0]
    dlg.deleteLater()


def test_auto_cull_leaves_hand_made_flags_alone(qapp, fake_ui, tmp_path):
    """The sharpest-per-group plan turned a hand-picked photo into a reject."""
    paths = _make_images(tmp_path, 3)
    image_index.set_cull_state(paths[0], image_index.CULL_PICK)
    image_index.set_cull_state(paths[1], image_index.CULL_REJECT)

    dlg = CullingDialog(fake_ui)
    dlg._on_auto_cull_done([paths[1]], [paths[0], paths[2]])

    assert image_index.get_cull_state(paths[0]) == image_index.CULL_PICK
    assert image_index.get_cull_state(paths[1]) == image_index.CULL_REJECT
    assert image_index.get_cull_state(paths[2]) == image_index.CULL_REJECT
    dlg.deleteLater()


def test_cull_states_follow_each_write_and_stay_cached_between():
    image_index.forget_cull_cache()
    assert image_index.cull_states() == {}
    image_index.set_cull_state("x.png", image_index.CULL_PICK)
    assert image_index.cull_states() == {"x.png": "pick"}
    cached = image_index.cull_states()
    assert image_index.cull_states() is cached          # no query until the next write
    image_index.set_cull_state("x.png", image_index.CULL_REJECT)
    assert image_index.cull_states() == {"x.png": "reject"}


def test_the_dialog_offers_three_methods_and_a_selection_scope(qapp, fake_ui):
    from Imervue.library.cull_plans import METHOD_BLURRY, METHODS
    dlg = CullingDialog(fake_ui, paths=["a.png", "b.png"])
    try:
        assert [dlg._method.itemData(i) for i in range(dlg._method.count())] == list(METHODS)
        dlg.select_method(METHOD_BLURRY)
        assert dlg._method.currentData() == METHOD_BLURRY
        from PySide6.QtWidgets import QLabel
        labels = [label.text() for label in dlg.findChildren(QLabel)]
        assert "On the 2 selected photo(s)" in labels
    finally:
        dlg.deleteLater()


def test_a_blurry_run_flags_only_unflagged_photos_and_says_so(qapp, fake_ui, tmp_path):
    from Imervue.library.cull_plans import METHOD_BLURRY
    paths = _make_images(tmp_path, 2)
    image_index.set_cull_state(paths[0], image_index.CULL_PICK)
    dlg = CullingDialog(fake_ui, paths=paths)
    toasts: list = []
    dlg._toast = lambda key, fallback, **fmt: toasts.append(fallback.format(**fmt))
    try:
        dlg.select_method(METHOD_BLURRY)
        dlg._on_auto_cull_done([], list(paths))
        assert image_index.get_cull_state(paths[0]) == image_index.CULL_PICK
        assert image_index.get_cull_state(paths[1]) == image_index.CULL_REJECT
        assert toasts == ["Flagged 1 blurry photo(s) as reject"]
    finally:
        dlg.deleteLater()
