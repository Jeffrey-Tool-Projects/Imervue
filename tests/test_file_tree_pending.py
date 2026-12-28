"""Tree delete must respect the viewer's retained photos and folders."""
from __future__ import annotations

import os
import posixpath
import stat
import unicodedata
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from _instant_worker import DeferredDeleteWorker, FailingDeleteWorker, InstantDeleteWorker
from Imervue.gpu_image_view.actions.delete import pending_deleted_paths, undo_delete
from Imervue.gui import file_tree_delete, file_tree_paths
from tests.test_file_tree_multiselect import _big_batch_tree


def _alias(path: str) -> str:
    return os.path.join(os.path.dirname(path), ".", os.path.basename(path))


@pytest.fixture
def album(qapp, tmp_path, monkeypatch):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 7, listed=6)
    monkeypatch.setattr(tree, "refresh_pending_hidden", Mock())
    viewer = main.viewer
    viewer._unfiltered_images = paths[:6]
    viewer.model.images = [paths[i] for i in (0, 2, 3, 4)]
    viewer.current_index = 2
    viewer.focused_tile_index = 3
    viewer.main_window = main
    main.plugin_manager = Mock()
    try:
        yield tree, main, paths
    finally:
        tree.deleteLater()


@pytest.mark.parametrize("stage", ["marked", "committing", "purging"])
def test_pending_image_cannot_be_trashed_by_another_tree_command(album, stage):
    tree, main, paths = album
    viewer = main.viewer
    path = paths[0]
    tree._delete_path(path)
    action, = viewer.undo_stack
    if stage == "committing":
        action["committing"] = True
    if stage == "purging":
        action.update(deleted_paths=[], purging_paths=[path], restored=True)
    # Even a scan that has forgotten the pending photo must not make it loose.
    viewer._unfiltered_images.remove(path)
    tree._delete_path(_alias(path))
    tree._delete_paths([path])
    tree._delete_paths([_alias(path), path])
    tree._delete_batch_async([path, _alias(path)])
    assert InstantDeleteWorker.created == []
    assert viewer.undo_stack == [action]
    assert len(main.toast.calls) == 1
    main.plugin_manager.dispatch_image_deleted.assert_called_once_with([path], viewer)


def test_folder_covers_selected_and_later_children_but_not_a_similar_name(album, tmp_path):
    tree, main, _ = album
    folder = tmp_path / "roll"
    child = folder / "part"
    child.mkdir(parents=True)
    inside = child / "a.txt"
    inside.touch()
    sibling = tmp_path / "roll2"
    sibling.mkdir()
    outside = sibling / "a.txt"
    outside.touch()
    tree._delete_paths([str(inside), str(child), str(folder), _alias(str(folder)), str(outside)])
    tree._delete_path(_alias(str(inside)))
    tree._delete_paths([str(child), str(folder)])
    assert [w.paths for w in InstantDeleteWorker.created] == [[str(outside)]]
    action, = main.viewer.undo_stack
    assert action["mode"] == "delete_external"
    assert action["deleted_paths"] == [str(folder)]
    tree.refresh_pending_hidden.assert_called_once()
    assert main.toast.calls == [("info", "Moved 2 items to trash")]


@pytest.mark.parametrize("direct", [True, False])
def test_filtered_photo_alone_is_undoable_without_touching_visible_rows(album, direct):
    tree, main, paths = album
    viewer = main.viewer
    viewer.update = Mock()
    original = viewer.model.images.copy()
    if direct:
        tree._delete_path(_alias(paths[1]))
    else:
        tree._delete_paths([paths[1]])
    assert InstantDeleteWorker.created == []
    action, = viewer.undo_stack
    assert action["deleted_paths"] == [paths[1]]
    assert action["folder_positions"] == {paths[1]: 1}
    assert action["indices"] == [1]
    assert viewer.model.images == original
    assert (viewer.current_index, viewer.focused_tile_index) == (2, 3)
    viewer.update.assert_not_called()
    main.plugin_manager.dispatch_image_deleted.assert_called_once_with([paths[1]], viewer)
    assert len(main.toast.calls) == 1 and Path(paths[1]).name in main.toast.calls[0][1]


def test_filtered_and_visible_rows_share_undo_in_folder_order(album):
    tree, main, paths = album
    viewer = main.viewer
    a, b, c, d, e, f, loose = paths
    viewer.tile_grid_mode = False
    viewer._deep_zoom_loading = d
    viewer.current_index = 0  # the in-flight zoom takes priority over a stale row
    viewer.load_deep_zoom_image = Mock()
    viewer.selected_tiles = {a, c}
    viewer.tile_cache = dict.fromkeys(viewer.model.images, 1)
    tree._delete_paths([f, _alias(a), b, loose, a, _alias(loose), b])
    assert [w.paths for w in InstantDeleteWorker.created] == [[loose]]
    action, = viewer.undo_stack
    assert action["deleted_paths"] == [a, b, f]
    assert action["folder_positions"] == {a: 0, b: 1, f: 5}
    assert action["indices"] == [0, 1, 5]
    assert viewer.model.images == [c, d, e]
    assert viewer._unfiltered_images == paths[:6]
    assert viewer.selected_tiles == {c}
    assert (viewer.current_index, viewer.focused_tile_index) == (1, 2)
    viewer.load_deep_zoom_image.assert_not_called()
    main.plugin_manager.dispatch_image_deleted.assert_called_once_with([a, b, f], viewer)
    assert main.toast.calls == [("info", "Moved 4 items to trash")]

    # A rescan dropped every pending photo. Undo still has to restore folder
    # order and respect the active filter without replacing the zoom target.
    viewer._unfiltered_images = [c, d, e]

    def apply_filter():
        viewer.model.images = [p for p in viewer._unfiltered_images if p not in (b, f)]

    main._apply_image_filter = apply_filter
    undo_delete(viewer)
    assert viewer._unfiltered_images == paths[:6]
    assert viewer.model.images == [a, c, d, e]
    assert (viewer.current_index, viewer.focused_tile_index) == (2, 3)
    assert not pending_deleted_paths(viewer.undo_stack)


@pytest.mark.parametrize("variant", ["dot", "slashes", "case"])
def test_tree_spelling_is_matched_to_the_original_viewer_name(album, variant):
    tree, main, paths = album
    path = paths[0]
    selected = {"dot": _alias(path), "slashes": Path(path).as_posix(), "case": path.upper()}[variant]
    if not Path(selected).exists():
        pytest.skip("The filesystem treats this spelling as a different path")
    tree._delete_path(selected)
    assert InstantDeleteWorker.created == []
    assert main.viewer.undo_stack[0]["deleted_paths"] == [path]
    assert path not in main.viewer.model.images
    main.plugin_manager.dispatch_image_deleted.assert_called_once_with([path], main.viewer)


def test_exact_filtered_hit_does_not_normalize_the_whole_viewer(album, monkeypatch):
    tree, main, paths = album
    lookup = Mock(wraps=file_tree_paths._delete_key)
    monkeypatch.setattr(file_tree_paths, "_delete_key", lookup)
    tree._delete_paths([paths[1]])
    assert main.viewer.undo_stack[0]["deleted_paths"] == [paths[1]]
    assert all(call.args[0] == paths[1] for call in lookup.call_args_list)


def test_loose_miss_does_not_check_the_same_viewer_twice(album, monkeypatch):
    tree, main, paths = album
    main.viewer._unfiltered_images = main.viewer.model.images
    lookup = Mock(wraps=file_tree_paths._delete_key)
    monkeypatch.setattr(file_tree_paths, "_delete_key", lookup)
    tree._delete_paths([paths[-1]])
    assert InstantDeleteWorker.created[0].paths == [paths[-1]]
    assert sum(call.args[0] == paths[0] for call in lookup.call_args_list) <= 1


def test_alias_fallback_checks_only_same_named_photos_once(tmp_path, monkeypatch):
    folder = tmp_path / "畫廊" / "東"
    names = [str(folder / f"景色_{i:04}.JPG") for i in range(1024)]
    target = names[-1]
    same_name = str(tmp_path / "elsewhere" / Path(target).name)
    spelling = _alias(target)
    if os.name == "nt":
        spelling = spelling.replace("\\畫廊\\", "/畫廊/").replace(".JPG", ".jpg")
    visible = [same_name, *names[:500]]
    full = [same_name, *names]
    unknown = str(folder / "notes.txt")
    lookup = Mock(wraps=file_tree_paths._delete_key)
    monkeypatch.setattr(file_tree_paths, "_delete_key", lookup)
    result = file_tree_paths._viewer_names([spelling, unknown], visible, full)
    assert result == {spelling: target}
    assert len(lookup.call_args_list) <= 4  # both requests and both basename matches


def test_common_separator_and_dot_aliases_skip_the_filename_scan(tmp_path, monkeypatch):
    names = [str(tmp_path / f"{i}.jpg") for i in range(200)]
    lookup = Mock(wraps=file_tree_paths._leaf_name)
    monkeypatch.setattr(file_tree_paths, "_leaf_name", lookup)
    for selected in (_alias(names[-1]), Path(names[-1]).as_posix()):
        assert file_tree_paths._viewer_names([selected], names, ()) == {selected: names[-1]}
    lookup.assert_not_called()


def test_alias_fallback_keeps_platform_case_and_separator_rules(tmp_path):
    image = str(tmp_path / "ΣΣ.ΣΣ")
    shadow = str(tmp_path / "σσ.σσ")
    if os.name == "nt":
        # Python lower() and Windows normcase() differ on the final sigma.
        assert file_tree_paths._viewer_names([shadow], [image], []) == {shadow: image}
    else:
        assert file_tree_paths._viewer_names([shadow], [image], []) == {}
        backslash = str(tmp_path / "fold\\photo.jpg")
        separate = str(tmp_path / "fold" / "photo.jpg")
        assert file_tree_paths._viewer_names([backslash], [separate], []) == {}


def test_loose_file_can_only_be_requested_again_after_its_worker_finishes(
    qapp, tmp_path, monkeypatch
):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 2, worker_cls=DeferredDeleteWorker)
    a, b = paths
    try:
        tree._delete_path(a)
        tree._delete_paths([a, _alias(a), b, b])
        tree._delete_path(_alias(b))
        workers = InstantDeleteWorker.created
        workers[0].finish()
        assert [w.paths for w in workers] == [[a], [b]]
        workers[1].finish()
        assert len(main.toast.calls) == 2
        tree._delete_paths([a])
        assert workers[2].paths == [a]
        workers[2].finish()
    finally:
        tree.deleteLater()


def test_refused_loose_deletion_can_be_retried(qapp, tmp_path, monkeypatch):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 1, worker_cls=FailingDeleteWorker)
    try:
        tree._delete_paths(paths)
        tree._delete_path(paths[0])
        assert [w.paths for w in InstantDeleteWorker.created] == [paths, paths]
        assert [kind for kind, _ in main.toast.calls] == ["warning", "warning"]
    finally:
        tree.deleteLater()


def test_name_stays_reserved_through_the_permanent_delete_offer(qapp, tmp_path, monkeypatch):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 1, worker_cls=FailingDeleteWorker)
    callbacks = []

    def offer(parent, failed, on_done, *, guard):
        assert parent is tree and failed == paths
        callbacks.append(on_done)
        if len(callbacks) == 1:
            parent._delete_path(_alias(paths[0]))  # a nested event before the offer returns
        return object()

    try:
        with monkeypatch.context() as patch:
            patch.setattr("Imervue.gui.file_tree_trash.offer_permanent_delete_async", offer)
            tree._delete_path(paths[0])
            tree._delete_paths(paths)
            assert len(InstantDeleteWorker.created) == len(callbacks) == 1
            assert not tree._pending_trash and not main.toast.calls
            callbacks[0]([])
        assert not tree._trash_workers
        tree._delete_path(paths[0])
        assert len(InstantDeleteWorker.created) == 2
    finally:
        tree.deleteLater()


@pytest.mark.parametrize("stage", ["construct", "start"])
def test_cannot_start_worker_leaves_every_target_available_for_retry(
    qapp, tmp_path, monkeypatch, stage
):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 2)
    from Imervue.system import trash_ops

    class BrokenWorker(InstantDeleteWorker):
        def __init__(self, paths, parent, *, guard):
            if stage == "construct":
                raise OSError("no worker")
            super().__init__(paths, parent, guard=guard)
            self.deleteLater = Mock()

        def start(self):
            raise RuntimeError("cannot start")

    try:
        offer = Mock()
        with monkeypatch.context() as patch:
            patch.setattr("Imervue.gui.file_tree_trash.offer_permanent_delete_async", offer)
            patch.setattr(trash_ops, "FileDeleteWorker", BrokenWorker)
            tree._delete_paths(paths)
        offer.assert_not_called()
        assert main.toast.calls == [("warning", "Couldn't delete 2 item(s)")]
        assert not tree._trash_workers and not tree._pending_trash
        if stage == "start":
            InstantDeleteWorker.created[0].deleteLater.assert_called_once()
        tree._delete_paths(paths)
        assert InstantDeleteWorker.created[-1].paths == paths
        assert main.toast.calls[-1] == ("info", "Moved 2 items to trash")
    finally:
        tree.deleteLater()


def test_inline_permanent_completion_does_not_block_the_next_request(qapp, tmp_path, monkeypatch):
    tree, main, paths = _big_batch_tree(tmp_path, monkeypatch, 2, worker_cls=FailingDeleteWorker)

    def offer(parent, failed, on_done, *, guard):
        on_done(failed)
        return object()

    try:
        monkeypatch.setattr("Imervue.gui.file_tree_trash.offer_permanent_delete_async", offer)
        tree._delete_path(paths[0])
        tree._delete_path(paths[1])
        assert not tree._trash_workers and not tree._pending_trash
        assert [w.paths for w in InstantDeleteWorker.created] == [[p] for p in paths]
        assert len(main.toast.calls) == 2
    finally:
        tree.deleteLater()


class _PosixEntries:
    """In-memory directory entries with optional case-insensitive lookup."""

    def __init__(self, *, sensitive=False):
        self.sensitive = sensitive
        self.entries = {}
        self.probes = []
        self.listings = []

    def _key(self, path):
        return path if self.sensitive else unicodedata.normalize("NFD", path).casefold()

    def add(self, path, inode, *, mode=stat.S_IFREG, links=1):
        entry = SimpleNamespace(st_ino=inode, st_dev=1, st_mode=mode, st_nlink=links)
        self.entries[self._key(path)] = (path, entry)

    def lstat(self, path):
        self.probes.append(path)
        item = self.entries.get(self._key(path))
        if item is None:
            raise FileNotFoundError(path)
        return item[1]

    def listdir(self, folder):
        self.listings.append(folder)
        return [posixpath.basename(path) for path, _ in self.entries.values()
                if self._key(posixpath.dirname(path)) == self._key(folder)]

    def path(self, path):
        item = self.entries.get(self._key(path))
        return SimpleNamespace(exists=lambda: item is not None,
                               is_dir=lambda: item is not None and stat.S_ISDIR(item[1].st_mode))


@pytest.fixture
def posix_entries(monkeypatch):
    def install(*, sensitive=False):
        volume = _PosixEntries(sensitive=sensitive)
        system = SimpleNamespace(name="posix", path=posixpath, sep="/", altsep=None,
                                 lstat=volume.lstat, listdir=volume.listdir)
        monkeypatch.setattr(file_tree_paths, "os", system)
        monkeypatch.setattr(file_tree_paths, "Path", volume.path)
        monkeypatch.setattr(file_tree_delete, "Path", volume.path)
        volume.add("/Photos", 1, mode=stat.S_IFDIR)
        return volume

    return install


def test_insensitive_posix_matches_original_photo_without_probing_every_row(posix_entries):
    volume = posix_entries()
    names = [f"/Photos/Frame_{i}.JPG" for i in range(2048)]
    for i, name in enumerate(names):
        volume.add(name, i + 10)
    aliases = [names[-1].lower(), "/PHOTOS/FRAME_11.JPG"]
    result = file_tree_paths._viewer_names(aliases, names[:30], names)
    assert result == {aliases[0]: names[-1], aliases[1]: names[11]}
    assert len(volume.probes) <= 8
    assert volume.listings == []


def test_posix_checks_one_retained_folder_once_for_the_whole_selection(posix_entries):
    volume = posix_entries()
    names = [f"/photos/frame_{i}.jpg" for i in range(256)]
    for i, name in enumerate(names):
        volume.add(name, i + 10)
    assert file_tree_paths._delete_candidates(names, {"/Photos"}) == []
    assert len(volume.probes) == 2
    assert volume.listings == []
    # A subsequent request must recheck the changed directory.
    volume.sensitive = True
    volume.add("/Photos", 2, mode=stat.S_IFDIR)
    assert file_tree_paths._delete_candidates(names, {"/Photos"}) == names


def test_insensitive_posix_deduplicates_names_and_retained_ancestors(posix_entries):
    volume = posix_entries()
    folder = "/Photos/Café"
    image = folder + "/IMG.JPG"
    alias = "/photos/cafe\u0301/img.jpg"
    volume.add(folder, 2, mode=stat.S_IFDIR)
    volume.add(image, 3)
    select = file_tree_paths._delete_candidates
    assert select([alias, image], set()) == [alias]
    assert select([alias, folder], set()) == [folder]
    assert select([alias], {folder}) == []
    assert select([image], {alias}) == []
    assert file_tree_paths._viewer_names([alias], [image], ()) == {alias: image}


@pytest.mark.parametrize("owner", ["pending", "queued"])
def test_tree_cannot_send_posix_alias_of_a_reserved_name(album, posix_entries, owner):
    tree, main, _ = album
    volume = posix_entries()
    original = "/Photos/Flowers.jpg"
    volume.add(original, 2)
    if owner == "pending":
        main.viewer.undo_stack.append({"mode": "delete", "deleted_paths": [original]})
    else:
        tree._trash_keys = {original}
    tree._delete_path("/photos/FLOWERS.JPG")
    assert InstantDeleteWorker.created == []
    assert main.toast.calls == []


@pytest.mark.parametrize("kind", ["distinct", "hardlinks", "symlinks", "linked-parent"])
def test_sensitive_posix_does_not_merge_different_entries(posix_entries, kind):
    volume = posix_entries(sensitive=True)
    original = "/Photos/Frame.jpg"
    other = "/Photos/FRAME.JPG"
    if kind == "linked-parent":
        volume.add("/photos", 2, mode=stat.S_IFLNK)
        other = "/photos/Frame.jpg"
    mode = stat.S_IFLNK if kind == "symlinks" else stat.S_IFREG
    links = 2 if kind == "hardlinks" else 1
    volume.add(original, 3, mode=mode, links=links)
    inode = 3 if kind in ("hardlinks", "linked-parent") else 4
    volume.add(other, inode, mode=mode, links=links)
    assert file_tree_paths._delete_candidates([other], {original}) == [other]
    assert file_tree_paths._delete_candidates([other, original], set()) == [other, original]
    assert file_tree_paths._viewer_names([other], [original], ()) == {}


def test_insensitive_posix_alias_of_a_multiply_linked_photo_stays_protected(posix_entries):
    volume = posix_entries()
    original = "/Photos/Frame.jpg"
    volume.add(original, 2, links=2)
    volume.add("/Photos/Second.jpg", 2, links=2)
    assert file_tree_paths._delete_candidates(["/Photos/frame.jpg"], {original}) == []


def test_posix_parent_cannot_bypass_a_held_child_by_changing_case(posix_entries):
    volume = posix_entries()
    volume.add("/Photos/Film", 2, mode=stat.S_IFDIR)
    assert file_tree_paths._delete_candidates(["/photos"], {"/Photos/Film/a.jpg"}) == []
    assert len(volume.probes) == 2
