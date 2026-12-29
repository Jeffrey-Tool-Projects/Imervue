"""Report files retained because the marked version could not be verified."""
from __future__ import annotations

import logging
from collections.abc import Collection
from weakref import ref

from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from Imervue.gui.dialog_rows import confirm_paths
from Imervue.multi_language.language_wrapper import language_wrapper

logger = logging.getLogger("Imervue.deletion_notice")


def notify_protected(window, protected: Collection[str], *, closing: bool = False,
                     modal_parent: QWidget | None = None) -> None:
    """Open the review directly while a modal dialog or shutdown prevents toast actions."""
    if not protected:
        return
    paths = tuple(sorted(protected))
    lang = language_wrapper.language_word_dict
    title = lang.get("recycle_bin_protected_title", "Items kept on disk")
    message = lang.get(
        "recycle_bin_protected",
        "Kept {count} item(s) because they changed or could not be verified. "
        "Review them before deleting again.",
    ).format(count=len(paths))
    logger.warning("Kept %d entries that changed or could not be verified", len(paths))
    target = modal_parent if modal_parent is not None else window
    owner = ref(target) if isinstance(target, QWidget) else None

    def review() -> None:
        parent = owner() if owner else None
        if owner is None or (parent is not None and isValid(parent)):
            confirm_paths(parent, title, message, list(paths), None)

    if closing or modal_parent is not None:
        review()
    elif (toast := getattr(window, "toast", None)) is not None:
        toast.warning(message, action=(lang.get("recycle_bin_review", "Review"), review))
