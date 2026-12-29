"""Check the identity of marked files through the menu, final close and Recycle Bin."""
from __future__ import annotations

import gc
import os
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock
from weakref import ref

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QWidget

from Imervue import Imervue_main_window as main
from Imervue.gpu_image_view.actions import delete
from Imervue.gpu_image_view.actions.delete_observation import guard_for
from Imervue.gui import dialog_rows
from Imervue.gui import trash_failure_notice as notice
from Imervue.gui.dialog_rows import PathListConfirmation
from Imervue.gui.recycle_bin_dialog import RecycleBinDialog
from Imervue.menu.file_menu import confirm_commit_pending
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system import trash_ops


def _swap(path):
    entry = Path(path)
    before = entry.stat()
    other = entry.with_suffix(".new")
    other.write_bytes(b"other")
    os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
    os.replace(other, entry)
    assert entry.stat().st_ino != before.st_ino


def _mark(run, names):
    paths = [run.paths[name] for name in names]
    action = {"mode": "delete", "deleted_paths": paths, "restored": False,
              "indices": [run.viewer.model.images.index(p) for p in paths]}
    delete.record_delete_undo(run.viewer, action)
    run.window._apply_image_filter()
    return action


def _select(dialog, *paths):
    for i in range(dialog._tree.topLevelItemCount()):
        item = dialog._tree.topLevelItem(i)
        item.setSelected(item.text(1) in paths)


@pytest.fixture
def run(tmp_path, qapp, monkeypatch, pump_until):
    paths = {name: str(tmp_path / f"{name}.jpg") for name in "abcdefg"}
    for p in paths.values():
        Path(p).write_bytes(b"photo")
    window = QWidget()
    viewer = window.viewer = SimpleNamespace(
        main_window=window, undo_stack=[], model=SimpleNamespace(images=list(paths.values())),
        _unfiltered_images=list(paths.values()), current_index=1, focused_tile_index=2,
        tile_grid_mode=True, selected_tiles={paths["c"]}, update=Mock())
    state = SimpleNamespace(
        paths=paths, window=window, viewer=viewer, sent=[], removed=[], offered=[],
        warnings=[], lists=[], threads=[], accepted=True, during=None, can_trash=False,
        excluded=set(), dialog=None)
    window._save_window_geometry = window._save_dock_layouts = Mock()
    window._current_view_folder = lambda: str(tmp_path)
    window.tree = SimpleNamespace(refresh_pending_hidden=Mock())

    def apply_filter():
        hidden = delete.pending_deleted_paths(viewer.undo_stack) | state.excluded
        viewer.model.images = [p for p in viewer._unfiltered_images if p not in hidden]

    def ask(_parent, paths):
        state.threads.append(get_ident())
        state.offered.append(list(paths))
        if state.during:
            state.during()
        return state.accepted

    def warn(text, **kwargs):
        state.threads.append(get_ident())
        state.warnings.append((text, kwargs.get("action")))

    def inspect(dialog):
        state.threads.append(get_ident())
        items = dialog.file_list
        state.lists.append([items.item(i).toolTip() for i in range(items.count())])
        assert dialog.confirm_button is None
        buttons = dialog.buttons.buttons()
        assert len(buttons) == 1 and buttons[0].isDefault()
        assert dialog.buttons.standardButton(buttons[0]) == QDialogButtonBox.StandardButton.Close
        assert buttons[0].text() == language_wrapper.language_word_dict.get("close", "Close")
        return QDialog.DialogCode.Rejected

    window.toast = SimpleNamespace(warning=warn)
    window._apply_image_filter = apply_filter
    monkeypatch.setattr(main, "cancel_pending_save", Mock())
    monkeypatch.setattr(main, "write_user_setting", Mock())
    monkeypatch.setattr(notice, "_ask_to_delete_permanently", ask)
    monkeypatch.setattr(PathListConfirmation, "exec", inspect)
    monkeypatch.setattr(trash_ops, "recycle_bin_holds", lambda _: state.can_trash)
    monkeypatch.setattr(trash_ops, "_trash_many", state.sent.extend)
    monkeypatch.setattr(trash_ops, "_remove_outright", state.removed.append)
    monkeypatch.setattr(trash_ops, "_unlink_chunk", lambda group, *, guard=None:
                        trash_ops._each(group, state.removed.append, guard))
    try:
        yield state
    finally:
        notice.finish_pending_commit(window)
        if state.dialog is not None:
            for worker in state.dialog.findChildren(QThread):
                assert worker.wait(5000)
            assert pump_until(lambda: not state.dialog._busy())
            state.dialog.deleteLater()
        for worker in window.findChildren(QThread):
            assert worker.wait(5000)
        window.deleteLater()


def _complete(run, route, pump_until):
    if route == "shutdown":
        main.ImervueMainWindow._persist_for_close(run.window)
    elif route == "purge":
        dialog = run.dialog = RecycleBinDialog(run.viewer)
        dialog._confirm_purge = lambda _: True
        dialog._tree.selectAll()
        dialog._purge_selected()
        assert pump_until(lambda: not dialog._busy())
    else:
        assert notice.commit_pending_in_background(run.window) is not None
        if route == "closing":
            notice.finish_pending_commit(run.window)
        assert pump_until(lambda: run.window._pending_commit_worker is None)


def _check_review(run, route, paths):
    if route in ("menu", "purge"):
        assert not run.lists and len(run.warnings) == 1
        text, (label, review) = run.warnings[0]
        assert str(len(paths)) in text
        assert label == language_wrapper.language_word_dict.get("recycle_bin_review", "Review")
        review()
    else:
        assert not run.warnings
    assert run.lists == [sorted(paths)]
    assert set(run.threads) == {get_ident()}


def test_direct_commit_leaves_protected_paths_out_of_failed_files(run):
    _mark(run, "bd")
    _swap(run.paths["b"])
    assert delete.commit_pending_deletions(run.viewer) == [run.paths["d"]]
    assert not run.viewer.undo_stack and not run.sent


@pytest.mark.parametrize("route", ["menu", "closing", "shutdown"])
def test_replacement_before_and_during_confirmation_is_never_deleted(run, route, pump_until):
    action = _mark(run, "bd")
    b, d = run.paths["b"], run.paths["d"]
    _swap(b)
    run.during = lambda: _swap(d)
    _complete(run, route, pump_until)
    assert run.offered == [[d]]
    assert not run.sent and not run.removed
    assert not run.viewer.undo_stack and "committing" not in action
    if route == "menu":
        assert run.viewer.model.images == list(run.paths.values())
    _check_review(run, route, [b, d])


@pytest.mark.parametrize("route", ["menu", "shutdown", "purge"])
def test_companion_changes_warn_without_resurrecting_its_removed_photo(run, route, pump_until):
    side = Path(run.paths["b"] + ".xmp")
    side.write_bytes(b"original")
    _mark(run, "bd")
    side.write_bytes(b"edits after marking")
    _complete(run, route, pump_until)
    assert set(run.removed) == {run.paths["b"], run.paths["d"]}
    assert not delete.pending_deleted_paths(run.viewer.undo_stack)
    if route != "shutdown":
        assert run.viewer._unfiltered_images == [run.paths[n] for n in "acefg"]
    _check_review(run, route, [str(side)])


def test_guarded_menu_restores_changed_photo_after_rescan_and_preserves_new_action(run, pump_until):
    run.can_trash = True
    _mark(run, "bd")
    b, d = run.paths["b"], run.paths["d"]
    _swap(b)
    assert notice.commit_pending_in_background(run.window) is not None
    later = _mark(run, "f")
    run.viewer._unfiltered_images = list(run.viewer.model.images)
    run.excluded.add(run.paths["e"])
    assert pump_until(lambda: run.window._pending_commit_worker is None)
    assert run.sent == [d] and not run.offered
    assert run.viewer.undo_stack == [later]
    assert run.viewer._unfiltered_images == [run.paths[n] for n in "abceg"]
    assert run.viewer.model.images == [run.paths[n] for n in "abcg"]
    assert run.viewer.model.images[run.viewer.current_index] == run.paths["c"]
    delete.undo_delete(run.viewer)
    assert run.viewer._unfiltered_images == [run.paths[n] for n in "abcefg"]
    _check_review(run, "menu", [b])


def test_purge_keeps_only_affected_marks_through_retry_and_restore(run, pump_until):
    action = _mark(run, "bdf")
    original = action["observations"].copy()
    b, d, f = (run.paths[n] for n in "bdf")
    dialog = run.dialog = RecycleBinDialog(run.viewer)
    dialog._confirm_purge = lambda _: _swap(b) or True
    _select(dialog, b, d)
    dialog._purge_selected()
    assert action["observations"] == {f: original[f]}
    assert pump_until(lambda: not dialog._busy())
    assert run.removed == [d]
    assert action["deleted_paths"] == [b, f]
    assert action["folder_positions"] == {b: 1, f: 4}
    assert action["observations"] == {b: original[b], f: original[f]}
    _check_review(run, "purge", [b])
    _select(dialog, b)
    dialog._confirm_purge = lambda _: True
    dialog._purge_selected()
    assert pump_until(lambda: not dialog._busy())
    assert run.removed == [d] and len(run.warnings) == 2
    _select(dialog, b)
    dialog._restore_selected()
    assert action["observations"] == {f: original[f]}
    _select(dialog, f)
    dialog._restore_selected()
    assert not action.get("observations")
    assert run.viewer.model.images == [run.paths[n] for n in "abcefg"]


@pytest.mark.parametrize("close_at", ["never", "pending", "review", "window"])
def test_visible_bin_reviews_retained_names_before_releasing_the_worker(
        run, monkeypatch, pump_until, close_at):
    b, d, f = (run.paths[n] for n in "bdf")
    side = Path(d + ".xmp")
    side.write_bytes(b"original")
    _mark(run, "bdf")
    _swap(b)
    side.write_bytes(b"new edits")

    def remove(path):
        if path == f:
            raise PermissionError
        run.removed.append(path)

    monkeypatch.setattr(trash_ops, "_unlink_chunk", lambda paths, *, guard:
                        trash_ops._each(paths, remove, guard))
    dialog = run.dialog = RecycleBinDialog(run.viewer, run.window)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog._confirm_purge = Mock(return_value=True)
    results, reviews = [], []
    dialog.finished.connect(results.append)
    inspect = PathListConfirmation.exec

    def review(child):
        child.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        child.show()
        inspect(child)
        if close_at == "review":
            dialog.reject()
            dialog.accept()
        elif close_at == "window":
            dialog.close()
        _select(dialog, b, f)
        dialog._restore_selected()
        dialog._purge_selected()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.MetaCall)
        close = child.buttons.button(QDialogButtonBox.StandardButton.Close)
        reviews.append((child.parent() is dialog, dialog.isVisible(), dialog._busy(),
                        close.isEnabled(), list(results)))
        close.click()
        return child.result()

    monkeypatch.setattr(PathListConfirmation, "exec", review)
    dialog.show()
    dialog._tree.selectAll()
    dialog._purge_selected()
    if close_at == "pending":
        dialog.reject()
    assert pump_until(lambda: not dialog._busy())
    assert reviews == [(True, True, True, True, [])]
    assert run.lists == [[b, str(side)]]
    assert len(run.warnings) == 1 and run.warnings[0][1] is None
    assert results == ([] if close_at == "never" else [QDialog.DialogCode.Rejected])
    assert dialog.isVisible() == (close_at == "never")
    assert run.removed == [d] and not run.sent
    assert delete.pending_deleted_paths(run.viewer.undo_stack) == {b, f}
    dialog._confirm_purge.assert_called_once_with([f, d, b])
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not dialog.findChildren(PathListConfirmation)


@pytest.mark.parametrize("background", [True, False])
def test_already_protected_paths_never_reach_a_direct_retry_prompt(run, pump_until, background):
    action = _mark(run, "bd")
    b, d = run.paths["b"], run.paths["d"]
    guard = guard_for([action])
    guard.prepare([b, d])
    _swap(b)
    assert not guard.allows(b)
    if background:
        results = []
        notice.offer_permanent_delete_async(run.window, [b, d], results.append, guard=guard)
        assert pump_until(lambda: bool(results))
        assert results == [[d]]
    else:
        assert notice.offer_permanent_delete(run.window, [b, d], guard=guard) == [d]
    assert run.offered == [[d]] and run.removed == [d]


def test_menu_resolves_deferred_marks_once_on_worker_even_after_retry(
        run, pump_until, monkeypatch):
    action = _mark(run, "bd")
    b, d = run.paths["b"], run.paths["d"]
    original = action["observations"][b]
    entered, release = Event(), Event()
    readers = []

    def source():
        readers.append(get_ident())
        entered.set()
        if not release.wait(5):
            raise TimeoutError("read was never released")
        return original

    def accept(_parent, _title, _message, paths, _label):
        assert paths == [b, d]
        _swap(d)
        return True

    action["observations"][b] = source
    monkeypatch.setattr(dialog_rows, "confirm_paths", accept)
    try:
        assert confirm_commit_pending(run.window)
        assert pump_until(entered.is_set)
        assert not run.offered and not run.warnings
    finally:
        release.set()
    assert pump_until(lambda: run.window._pending_commit_worker is None)
    assert len(readers) == 1 and readers[0] != get_ident()
    assert run.offered == [[b]] and run.removed == [b]
    _check_review(run, "menu", [d])


def test_replaced_external_folder_survives_stack_rebuild_and_ordinary_failure(
        run, tmp_path, monkeypatch, pump_until):
    folder = tmp_path / "trip"
    folder.mkdir()
    target = str(folder)
    external = {"mode": "delete_external", "deleted_paths": [target]}
    delete.record_delete_undo(run.viewer, external)
    source = external["observations"][target]
    _mark(run, "b")
    folder.rename(tmp_path / "original")
    folder.mkdir()
    dialog = run.dialog = RecycleBinDialog(run.viewer)
    dialog._confirm_purge = lambda _: True
    dialog._tree.selectAll()
    monkeypatch.setattr(trash_ops, "_unlink_chunk", lambda paths, *, guard: ([], list(paths)))
    dialog._purge_selected()
    run.viewer.undo_stack = [action.copy() for action in run.viewer.undo_stack]
    assert pump_until(lambda: not dialog._busy())
    assert not run.removed and not run.sent
    assert len(run.warnings) == 2
    assert len([notice for notice in run.warnings if notice[1] is None]) == 1
    [review] = [action[1] for _, action in run.warnings if action]
    review()
    assert run.lists == [[target]]
    [recovered] = [a for a in run.viewer.undo_stack if target in a["deleted_paths"]]
    assert recovered["observations"][target] is source
    assert all("purging_paths" not in a for a in run.viewer.undo_stack)
    _select(dialog, target)
    dialog._restore_selected()
    assert not recovered.get("observations")
    assert delete.pending_deleted_paths(run.viewer.undo_stack) == {run.paths["b"]}
    assert run.window.tree.refresh_pending_hidden.call_count == 2


def test_review_survives_worker_release_without_holding_the_commit_or_guard(run, pump_until):
    _mark(run, "bd")
    b = run.paths["b"]
    _swap(b)
    worker = notice.commit_pending_in_background(run.window)
    commit, guard = ref(worker.pending_commit), ref(worker.guard)
    del worker
    assert pump_until(lambda: run.window._pending_commit_worker is None)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not run.window.findChildren(QThread)
    gc.collect()
    assert commit() is None and guard() is None
    _check_review(run, "menu", [b])


def test_review_cannot_reopen_or_hold_a_closed_window(qapp, monkeypatch):
    from Imervue.gui import deletion_notice

    window = QWidget()
    owner = ref(window)
    toast = window.toast = SimpleNamespace(warning=Mock())
    show = Mock()
    monkeypatch.setattr(deletion_notice, "confirm_paths", show)
    deletion_notice.notify_protected(window, {"one.jpg"})
    review = toast.warning.call_args.kwargs["action"][1]
    window.deleteLater()
    QCoreApplication.sendPostedEvents(window, QEvent.Type.DeferredDelete)
    del window
    gc.collect()
    assert owner() is None
    review()
    show.assert_not_called()
