"""Ask what to do with deleted files the Recycle Bin could not take.

A file on a drive without a Recycle Bin (a memory card, USB stick or network
share), or one another program holds, stays where it is when Imervue commits
its deletions (``trash_ops.recycle_bin_holds``). Saying nothing made the
delete look lost; deleting it for good unasked is what the Recycle Bin is
there to prevent. So the user sees the files and decides.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from Imervue.gui.dialog_rows import confirm_paths
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.trash_ops import delete_outright

logger = logging.getLogger("Imervue.trash_failure_notice")


def _ask_to_delete_permanently(parent: QWidget | None, paths: list[str]) -> bool:
    """Whether the user chose to delete *paths* for good; keeping them is the default."""
    lang = language_wrapper.language_word_dict
    text = lang.get(
        "trash_left_in_place",
        "{count} deleted file(s) could not go to the Recycle Bin and are still on disk: "
        "their drive has none (a memory card, USB stick or network share), or another "
        "program is using them.\n\n{paths}\n\nDelete them permanently? This cannot be undone.",
    ).format(count=len(paths), paths="")
    # Translations reserve a paragraph for {paths}. The list now shows every path.
    warning = "\n".join(line for line in text.splitlines() if line.strip())
    return confirm_paths(
        parent, lang.get("trash_left_in_place_title", "Not moved to the Recycle Bin"),
        warning, paths, lang.get("recycle_bin_purge", "Delete Forever"),
        cancel_label=lang.get("trash_keep_files", "Keep Them"))


def _confirmed_paths(parent: QWidget | None, paths: Sequence[str]) -> list[str]:
    """Take one ordered snapshot for the question and the subsequent deletion."""
    if not paths or isinstance(paths, str):
        return []
    # Path("") and Path("folder/.") silently resolve to directories. Check the
    # final component before normalization, preserving the exact original spelling.
    separators = os.sep + (os.altsep or "")
    candidates = list(dict.fromkeys(
        path for path in paths
        if isinstance(path, str) and "\0" not in path
        and os.path.basename(path.rstrip(separators)).strip() not in ("", ".", "..")
    ))
    return candidates if candidates and _ask_to_delete_permanently(parent, candidates) else []


def offer_permanent_delete(parent: QWidget | None, paths: Sequence[str]) -> list[str]:
    """List the files left in place and delete them for good if the user says so.

    Returns the paths removed (a folder with its contents, a file with its
    sidecars); nothing is asked when *paths* is empty.
    """
    paths = _confirmed_paths(parent, paths)
    if not paths:
        return []
    removed, failed = delete_outright(paths)
    _log_left_on_disk(failed)
    return removed


def _log_left_on_disk(failed: Sequence[str]) -> None:
    for path in failed:
        logger.warning("Couldn't delete %s permanently either; it is still on disk", path)


def offer_permanent_delete_async(parent: QWidget | None, paths: Sequence[str],
                                 on_done: Callable[[list[str]], None]):
    """Like :func:`offer_permanent_delete`, but the deleting runs on a worker thread.

    *on_done* gets the removed paths on the GUI thread: at once (``[]``) when
    there is nothing to ask about or the user keeps the files, otherwise when
    the worker finishes. Returns the worker, or ``None`` when none was needed.
    Only window shutdown keeps the blocking form, as no event loop is left.
    """
    paths = _confirmed_paths(parent, paths)
    if not paths:
        on_done([])
        return None
    from Imervue.system.trash_ops import PermanentDeleteWorker
    worker = PermanentDeleteWorker(paths, parent)

    def finished(removed: list[str], failed: list[str]) -> None:
        _log_left_on_disk(failed)
        on_done(list(removed))

    worker.finished_with.connect(finished)
    # QThread.finished fires after run() has returned: deleting from the
    # result slot could destroy a thread that is still unwinding.
    worker.finished.connect(worker.deleteLater)
    worker.start()
    return worker


def commit_pending_in_background(window) -> object | None:
    """Send the viewer's pending deletions to the Recycle Bin without blocking the window.

    The File menu's commit used to run ``trash_batch`` in the menu slot: about
    0.27 s per shell call plus a stat per file, so a large pending set froze
    the window for seconds. The pending actions stay on the undo stack, marked
    ``committing`` so Undo leaves them alone, until the worker reports; then
    only those actions are dropped. Returns the worker, or ``None`` when
    nothing was pending or a commit is already running.
    """
    from Imervue.gpu_image_view.actions.delete import pending_delete_actions
    from Imervue.system.trash_ops import FileDeleteWorker

    viewer = window.viewer
    if getattr(window, "_pending_commit_worker", None) is not None:
        return None
    actions = pending_delete_actions(viewer.undo_stack)
    paths = list(dict.fromkeys(path for action in actions for path in action["deleted_paths"]))
    if not paths:
        return None
    for action in actions:
        action["committing"] = True
    worker = FileDeleteWorker(paths, parent=window)
    worker.commit_actions = actions
    worker.commit_result = ([], list(paths))
    # Recorded on the worker thread too, so a window closing mid-commit can
    # read the result after wait(): no event loop is left to run the slot.
    worker.finished_with.connect(
        lambda done, failed: setattr(worker, "commit_result", (done, failed)),
        Qt.ConnectionType.DirectConnection)
    worker.finished_with.connect(
        lambda done, failed: _commit_finished(window, worker, done, failed))
    window._pending_commit_worker = worker
    worker.finished.connect(worker.deleteLater)   # after run() returns, not from a slot
    worker.start()
    return worker


def finish_pending_commit(window) -> None:
    """Wait for a running menu commit and settle it; the window is closing."""
    worker = getattr(window, "_pending_commit_worker", None)
    if worker is None:
        return
    worker.wait()
    _commit_finished(window, worker, *worker.commit_result)


def _commit_finished(window, worker, done: list[str], failed: list[str]) -> None:
    if getattr(window, "_pending_commit_worker", None) is not worker:
        return
    actions = worker.commit_actions
    window._pending_commit_worker = None
    committed = {id(action) for action in actions}
    stack = window.viewer.undo_stack
    stack[:] = [action for action in stack if id(action) not in committed]
    logger.info("Sent %d pending deletion(s) to the Recycle Bin", len(done))
    offer_permanent_delete_async(window, failed, lambda _removed: None)
