"""Tests for the Culling dialog's reject-delete flow.

Deleting rejects is real disk I/O plus one library-index write per file, so
it runs on a :class:`FilePurgeWorker`. These tests drive the worker body
synchronously (``worker.run()`` via ``_drain``) so the post-delete state can
be asserted without spinning an event loop, and they keep the index in a
temp DB.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget

from Imervue.gui.culling_dialog import CullingDialog
from Imervue.library import image_index


@pytest.fixture(autouse=True)
def _inline_worker_only(monkeypatch):
    """Keep ``FilePurgeWorker.start`` from spawning its thread.

    ``_drain`` runs the worker body inline; if the dialog's ``start()`` also
    launched the real thread, both would delete the same files and whichever
    lost the race logged ``Batch delete failed`` and reported the path as
    failed — the flake these tests used to show about one run in three.
    """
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


class _FakeViewer:
    def __init__(self, images):
        self.model = type("M", (), {"images": list(images)})()
        self._unfiltered_images = None
        self.cleared = False
        self.loaded: list[str] | None = None

    def clear_tile_grid(self):
        self.cleared = True

    def load_tile_grid_async(self, paths):
        self.loaded = list(paths)

    def update(self):
        """The wall repaints after an auto-cull flags photos."""


@pytest.fixture(autouse=True)
def _incremental_sync(monkeypatch):
    from Imervue.gpu_image_view import tile_loader
    monkeypatch.setattr(tile_loader, "sync_tile_grid_incremental",
                        lambda viewer, paths: setattr(viewer, "loaded", list(paths)))


@pytest.fixture
def fake_ui(qapp):
    """A real QWidget that quacks like the main window for the dialog parent."""

    class _FakeUI(QWidget):
        pass

    ui = _FakeUI()
    ui.viewer = _FakeViewer([])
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
    from PySide6.QtWidgets import QDialog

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
