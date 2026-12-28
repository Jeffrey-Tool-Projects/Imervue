from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

# Heavy imports (OpenGL, rawpy via LoadThumbnailWorker) are deferred so this
# module is importable in environments that ship neither — including the
# unit tests for ``commit_pending_deletions``, which only touches the undo
# stack and the batch-delete helpers.

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView
    from Imervue.system.deletion_guard import DeletionGuard

logger = logging.getLogger("Imervue.delete")

# Undo-stack modes that represent a still-pending soft deletion (the file is
# hidden from the list but kept on disk until restore or the shutdown commit).
_PENDING_DELETE_MODES = ("delete", "delete_external")


def pending_deleted_paths(undo_stack: list[dict]) -> set[str]:
    """Paths soft-deleted but not yet restored (nor committed to disk).

    A soft delete only pops the path from ``model.images``; the file stays on
    disk and in ``_unfiltered_images``. Rebuilding the visible list from either
    (a filter change or a folder rescan) would otherwise resurrect it, undoing
    the delete. Excluding this set at those rebuild points keeps it gone —
    ``undo_delete`` pops the action, so the path leaves the set and reappears.
    """
    pending = set()
    for action in undo_stack:
        if action.get("mode") in _PENDING_DELETE_MODES:
            if not action.get("restored"):
                pending.update(action.get("deleted_paths", ()))
            # Confirmed rows leave the undo list before the disk operation finishes.
            pending.update(action.get("purging_paths", ()))
    return pending


class _UndoStackOwner(Protocol):
    """Minimal duck-typed surface that ``commit_pending_deletions`` requires.

    The real caller is ``GPUImageView`` but the function only reads / clears
    the undo stack, so any object exposing that attribute satisfies it.
    Declared as a ``Protocol`` so unit tests can hand in a lightweight stub
    without a full OpenGL / rawpy import chain.
    """

    undo_stack: list[dict]


def record_delete_undo(view, action: dict) -> None:
    """Append a soft-delete *action* to *view*'s delete undo list, stamped with its place in time.

    Deletes and recipe edits (rotate, develop) sit on two stacks. The stamp is
    how many recipe commands were done when the delete happened, so Ctrl+Z
    can take back whichever came last (:func:`delete_is_latest`).
    """
    from Imervue.gpu_image_view.actions.delete_observation import observe_delete
    from Imervue.gpu_image_view.actions.restore import remember_positions
    observe_delete(view, action)
    remember_positions(view, action)
    manager = getattr(view, "undo_manager", None)
    action["undo_index"] = manager.index() if manager is not None else 0
    view.undo_stack.append(action)


def _latest_delete_index(view) -> int | None:
    stack = getattr(view, "undo_stack", None) or ()
    for index in range(len(stack) - 1, -1, -1):
        action = stack[index]
        if (action.get("mode") in _PENDING_DELETE_MODES
                and action.get("deleted_paths")
                and not action.get("restored")
                and not action.get("committing")
                and not action.get("purging_paths")):
            return index
    return None


def announce_delete(view, action: dict) -> None:
    """Offer Undo while this action is the newest deletion still eligible for restore."""
    toast = getattr(getattr(view, "main_window", None), "toast", None)
    if toast is None:
        return
    from Imervue.multi_language.language_wrapper import language_wrapper
    lang = language_wrapper.language_word_dict
    count = len(action.get("deleted_paths", ()))

    def undo_this() -> None:
        index = _latest_delete_index(view)
        if index is not None and view.undo_stack[index] is action:
            undo_delete(view)

    toast.success(lang.get("delete_toast_deleted", "Deleted {count} image(s)").format(count=count),
                  action=(lang.get("toast_undo", "Undo"), undo_this))


def delete_is_latest(view) -> bool:
    """Whether Ctrl+Z should restore the newest eligible delete before a recipe command.

    An entry recorded without a stamp counts as older than every command.
    """
    index = _latest_delete_index(view)
    if index is None:
        return False
    manager = getattr(view, "undo_manager", None)
    if manager is None or not manager.canUndo():
        return True
    return view.undo_stack[index].get("undo_index", -1) >= manager.index()


def delete_image_rows(view: GPUImageView, indices: list[int], release_textures: Callable,
                      *, from_tiles: bool = False) -> dict:
    """Record and apply one batch of visible rows in ascending index order."""
    from Imervue.gpu_image_view.actions.delete_view import apply_image_removal

    paths = [view.model.images[index] for index in indices]
    action = {"mode": "delete", "deleted_paths": paths, "indices": indices, "restored": False}
    record_delete_undo(view, action)
    apply_image_removal(view, indices, paths, release_textures, from_tiles=from_tiles)
    return action


def _delete_in_viewer(view, indices: list[int], *, from_tiles: bool) -> None:
    from Imervue.gpu_image_view.tile_textures import free_tile_textures

    action = delete_image_rows(view, indices, free_tile_textures, from_tiles=from_tiles)
    announce_delete(view, action)
    manager = getattr(view.main_window, "plugin_manager", None)
    if manager is not None:
        manager.dispatch_image_deleted(action["deleted_paths"].copy(), view)


def delete_current_image(main_gui: GPUImageView) -> None:
    """Soft-delete the current image when the viewer has a valid index."""
    from Imervue.gpu_image_view.actions.delete_view import current_image_row

    index = current_image_row(main_gui)
    if index is not None:
        _delete_in_viewer(main_gui, [index], from_tiles=False)


def delete_image_path(main_gui: GPUImageView, path: str) -> None:
    """Soft-delete one captured path if it still has a row in this view."""
    from Imervue.gpu_image_view.view_state import resolve_loaded_index

    index = resolve_loaded_index(main_gui.model.images, main_gui.current_index, path)
    if index is not None:
        _delete_in_viewer(main_gui, [index], from_tiles=main_gui.tile_grid_mode)


def delete_selected_tiles(main_gui: GPUImageView) -> None:
    """Soft-delete selected paths that are still in the current view."""
    if not main_gui.selected_tiles:
        return
    selected = set(main_gui.selected_tiles)
    indices = [i for i, path in enumerate(main_gui.model.images) if path in selected]
    if indices:
        _delete_in_viewer(main_gui, indices, from_tiles=True)


def _refresh_tree_pending(main_gui) -> None:
    """Re-sync the file tree's hidden rows to the current pending set."""
    tree = getattr(getattr(main_gui, "main_window", None), "tree", None)
    refresh = getattr(tree, "refresh_pending_hidden", None)
    if callable(refresh):
        refresh()


def undo_delete(main_gui: GPUImageView) -> None:
    """Cancel the newest pending deletion and restore its visible photos together."""
    index = _latest_delete_index(main_gui)
    if index is None:
        return

    from Imervue.gpu_image_view.actions.delete_observation import cancel_observations
    action = main_gui.undo_stack.pop(index)
    cancel_observations(action, main_gui.undo_stack)
    if action["mode"] == "delete_external":
        _refresh_tree_pending(main_gui)
        main_gui.update()
        return

    from Imervue.gpu_image_view.actions.restore import restore_images, take_photos
    action["restored"] = True
    rows = take_photos(action, range(len(action["deleted_paths"])))
    restore_images(main_gui, rows)


def pending_delete_actions(undo_stack: list[dict]) -> list[dict]:
    """The undo actions whose files are soft-deleted and still on disk, oldest first."""
    return [action for action in undo_stack
            if action.get("mode") in _PENDING_DELETE_MODES and not action.get("restored")]


def pending_deletion_list(undo_stack: list[dict]) -> list[str]:
    """Still-pending deletions in the order they were made, each path once.

    Viewer images and folder / file-tree entries alike: until the shutdown
    commit none of them has left its place on disk.
    """
    return list(dict.fromkeys(
        path
        for action in undo_stack
        if action.get("mode") in _PENDING_DELETE_MODES and not action.get("restored")
        for path in action.get("deleted_paths", [])
    ))


def commit_pending_deletions(main_gui: _UndoStackOwner, *,
                             guard: DeletionGuard | None = None) -> list[str]:
    """Send every still-pending soft deletion to the system Recycle Bin, then clear the undo stack.

    Return only ordinary failures eligible for a permanent-delete offer.
    Pass the same guard to that offer so a replacement cannot inherit consent.

    Viewer images went the same way as file-tree entries: recoverable from
    the OS bin, as the manual promises. They used to be unlinked, so a photo
    deleted with the Delete key was gone for good once Imervue closed. Only
    the Recycle Bin dialog's Delete Forever removes a file outright.

    Runs from ``closeEvent`` on the GUI thread, so the disk work is handed to
    ``trash_batch`` in groups rather than looped per path: one ``send2trash``
    call costs ~0.27 s on Windows however few files it carries.
    """
    from Imervue.gpu_image_view.actions.delete_observation import guard_for
    from Imervue.system.trash_ops import trash_batch
    paths = pending_deletion_list(main_gui.undo_stack)
    failed: list[str] = []
    if paths:
        if guard is None:
            guard = guard_for(pending_delete_actions(main_gui.undo_stack))
        if guard is None:
            trashed, failed = trash_batch(paths)
        else:
            trashed, failed = trash_batch(paths, guard=guard)
        logger.info("Sent %d pending deletion(s) to the Recycle Bin", len(trashed))
        for path in failed:
            logger.warning("Couldn't send to the Recycle Bin, left in place: %s", path)

    # 程式即將關閉，清除所有 undo 記錄
    main_gui.undo_stack.clear()
    return failed
