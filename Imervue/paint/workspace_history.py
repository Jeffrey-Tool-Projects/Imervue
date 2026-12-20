"""One completed document edit shared by Paint's explicit editing commands."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Imervue.paint.paint_workspace import PaintWorkspace


def commit_document_edit(workspace: PaintWorkspace, label: str = "") -> None:
    """Refresh the document; commit one undo step (*label* in History) and the modified marker."""
    canvas = workspace.canvas()
    canvas.document().invalidate_composite()
    # Shared gesture boundary of the workspace.
    workspace._on_dispatcher_commit(label=label or _edit_label())  # noqa: SLF001
    canvas.update()


def _edit_label() -> str:
    from Imervue.multi_language.language_wrapper import language_wrapper
    return language_wrapper.language_word_dict.get("paint_history_edit", "Edit")
