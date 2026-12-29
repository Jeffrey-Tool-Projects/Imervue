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

from PySide6.QtWidgets import QWidget

from Imervue.gui.dialog_rows import confirm_paths
from Imervue.gui.pending_commit import PendingCommit, commit_busy, start_delete_worker
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.deletion_guard import DeletionGuard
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


def _confirmed_paths(parent: QWidget | None, paths: Sequence[str],
                     guard: DeletionGuard | None) -> list[str]:
    """Take one ordered snapshot for the question and the subsequent deletion."""
    if not paths or isinstance(paths, str):
        return []
    # Path("") and Path("folder/.") silently resolve to directories. Check the
    # final component before normalization, preserving the exact original spelling.
    separators = os.sep + (os.altsep or "")
    candidates = list(dict.fromkeys(
        path for path in paths
        if isinstance(path, str) and "\0" not in path
        and (guard is None or path not in guard.protected)
        and os.path.basename(path.rstrip(separators)).strip() not in ("", ".", "..")
    ))
    return candidates if candidates and _ask_to_delete_permanently(parent, candidates) else []


def offer_permanent_delete(parent: QWidget | None, paths: Sequence[str], *,
                           guard: DeletionGuard | None = None) -> list[str]:
    """List the files left in place and delete them for good if the user says so.

    Returns the paths removed (a folder with its contents, a file with its
    sidecars); nothing is asked when *paths* is empty.
    """
    paths = _confirmed_paths(parent, paths, guard)
    if not paths:
        return []
    if guard is None:
        removed, failed = delete_outright(paths)
    else:
        removed, failed = delete_outright(paths, guard=guard)
    _log_left_on_disk(failed)
    return removed


def _log_left_on_disk(failed: Sequence[str]) -> None:
    for path in failed:
        logger.warning("Couldn't delete %s permanently either; it is still on disk", path)


def offer_permanent_delete_async(parent: QWidget | None, paths: Sequence[str],
                                 on_done: Callable[[list[str]], None], *,
                                 guard: DeletionGuard | None = None):
    """Like :func:`offer_permanent_delete`, but the deleting runs on a worker thread.

    *on_done* gets the removed paths on the GUI thread: at once (``[]``) when
    there is nothing to ask about or the user keeps the files, otherwise when
    the worker finishes. Returns the worker, or ``None`` when none was needed.
    Only window shutdown keeps the blocking form, as no event loop is left.
    """
    if getattr(parent, "_trash_closing", False):
        return None
    owner = getattr(parent, "_pending_commit_worker", None)
    paths = _confirmed_paths(parent, paths, guard)
    # A nested shutdown may have settled this question while it was open.
    if getattr(parent, "_trash_closing", False):
        return None
    if not paths or owner is not getattr(parent, "_pending_commit_worker", None):
        on_done([])
        return None
    from Imervue.system.trash_ops import PermanentDeleteWorker

    def finished(removed: list[str], failed: list[str]) -> None:
        _log_left_on_disk(failed)
        on_done(list(removed))

    try:
        if guard is None:
            worker = PermanentDeleteWorker(paths, parent)
        else:
            worker = PermanentDeleteWorker(paths, parent, guard=guard)
        start_delete_worker(worker, paths, finished)
    except (OSError, RuntimeError):
        logger.exception("Cannot start the permanent delete")
        on_done([])
        return None
    return worker


def commit_pending_in_background(window) -> object | None:
    """Send pending deletions to the bin and keep them hidden until the final decision."""
    if commit_busy(window):
        return None
    return PendingCommit(window, offer_permanent_delete_async).start()


def finish_pending_commit(window) -> None:
    """Finish a running File menu commit before shutting the window down."""
    worker = getattr(window, "_pending_commit_worker", None)
    if worker is not None:
        worker.pending_commit.finish()
