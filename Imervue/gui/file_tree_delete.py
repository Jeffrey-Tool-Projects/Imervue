"""Route deletions among viewer images, retained folders, and OS trash."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from Imervue.gpu_image_view.actions.delete import pending_deleted_paths
from Imervue.gui.file_tree_feedback import toast
from Imervue.gui.file_tree_paths import _delete_candidates, _delete_key, _partition_delete_batch
from Imervue.gui.file_tree_trash import _TrashRequest, defer_trash_dispatch
from Imervue.multi_language.language_wrapper import language_wrapper


def _eligible_paths(self, paths: list[str], held: list[str]) -> list[str]:
    if getattr(self, "_trash_closing", False):
        return []
    viewer = self._main_window.viewer
    pending = pending_deleted_paths(getattr(viewer, "undo_stack", None) or [])
    blocked = {_delete_key(p) for p in pending}
    blocked.update(getattr(self, "_trash_keys", ()))
    return _delete_candidates(paths, blocked, held=held)


def _delete_paths(self, paths: list[str]) -> None:
    """Group every eligible target into one request with a single toast."""
    if len(paths) == 1:
        self._delete_path(paths[0])
    elif paths:
        self._delete_batch_async(paths)


def _delete_batch_async(self, paths: list[str]) -> None:
    """Batch delete: soft-delete in memory, trash on a worker."""
    held = []
    existing = _eligible_paths(self, paths, held)
    if len(existing) == 1:
        _delete_one(self, existing[0])
    elif existing:
        _delete_many(self, existing)
    if held and not getattr(self, "_trash_closing", False):
        toast(self, "warning", lambda: language_wrapper.language_word_dict.get(
            "tree_held_folders",
            "Kept {count} folder(s). Finish or undo deletions inside before deleting the folders.",
        ).format(count=len(held)))


def _delete_many(self, existing: list[str]) -> None:
    viewer = self._main_window.viewer
    in_list, folders, loose = _partition_delete_batch(
        existing, viewer.model.images, getattr(viewer, "_unfiltered_images", None) or (),
    )
    already_removed = len(existing) - len(loose)

    def completed(done: list[str]) -> None:
        if already_removed or done:
            self._notify_batch_result(already_removed, done)

    with defer_trash_dispatch(self):
        if loose:
            self._trash_in_background(_TrashRequest(tuple(loose), completed))
        if in_list:
            self._batch_delete_from_viewer_list(in_list, viewer)
        if getattr(self, "_trash_closing", False):
            return
        if folders:
            for folder in folders:
                self._soft_delete_folder(folder, notify=False, refresh=False)
            # One model re-sync for the entire batch avoids quadratic work.
            self.refresh_pending_hidden()
        if not loose and not getattr(self, "_trash_closing", False):
            self._notify_deleted_batch(len(existing))


def _delete_path(self, path: str) -> None:
    """The single-file context menu follows the same checks as Delete."""
    self._delete_batch_async([path])


def _delete_one(self, path: str) -> None:
    viewer = self._main_window.viewer
    images = viewer.model.images
    in_list, _, _ = _partition_delete_batch(
        [path], images, getattr(viewer, "_unfiltered_images", None) or (),
    )
    if in_list:
        self._delete_from_viewer_list(in_list[0], viewer, images)
    else:
        self._delete_external(path)


def _delete_external(self, path: str) -> None:
    # Folders go through the app Recycle Bin (kept on disk + hidden, sent to
    # the OS trash only at shutdown) so they are restorable in-app; loose
    # non-list files go straight to the OS trash — on the worker, because
    # even a one-file shell call blocks for ~0.27 s, which is a visible
    # hitch every time you press Delete.
    if Path(path).is_dir():
        self._soft_delete_folder(path)
        return
    self._trash_in_background(_TrashRequest((path,), partial(self._notify_single_result, path)))
