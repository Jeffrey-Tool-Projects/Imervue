"""Tell the user at start-up that Paint has unsaved work to recover.

Paint's workspace is built only when its tab is first opened, so the notice
of documents left by a crash appeared only then, as a status line that went
away after six seconds. The main window now looks for them once it is up and
shows a lasting notice with a **Restore** button that opens Paint and brings
every document back in a tab of its own.
"""
from __future__ import annotations

import logging

from Imervue.multi_language.language_wrapper import language_wrapper

logger = logging.getLogger("Imervue.paint_recovery")

NOTICE_DURATION_MS = 20000
PAINT_TAB_INDEX = 2


def pending_paint_documents() -> int:
    """How many Paint documents a crash left to recover (0 when the folder cannot be read)."""
    from Imervue.paint.auto_save import pending_recovery_snapshots
    try:
        return len(pending_recovery_snapshots(None))
    except (OSError, ValueError):
        logger.warning("Could not look for Paint autosaves", exc_info=True)
        return 0


def offer_paint_recovery(window) -> bool:
    """Show the recovery notice on *window* when there is work to restore; once per window."""
    toast = getattr(window, "toast", None)
    if toast is None or getattr(window, "_paint_recovery_offered", False):
        return False
    count = pending_paint_documents()
    if not count:
        return False
    window._paint_recovery_offered = True   # noqa: SLF001
    lang = language_wrapper.language_word_dict
    toast.warning(
        lang.get("paint_recovery_notice",
                 "Paint has {n} unsaved document(s) from a session that ended early.").format(
                     n=count),
        NOTICE_DURATION_MS,
        action=(lang.get("paint_recovery_restore", "Restore"),
                lambda: restore_paint_documents(window)))
    return True


def restore_paint_documents(window) -> int:
    """Open Paint and bring every recoverable document back in its own tab."""
    window._main_tabs.setCurrentIndex(PAINT_TAB_INDEX)
    restored = window.paint_workspace.restore_all_autosaves()
    toast = getattr(window, "toast", None)
    if toast is not None and restored:
        lang = language_wrapper.language_word_dict
        toast.success(lang.get("paint_recovery_done", "Restored {n} document(s) in Paint.")
                      .format(n=restored))
    return restored
