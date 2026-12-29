"""Contracts of ``image_loader``: its import surface, worker signalling and open-path state order."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock

import numpy as np
import pytest

from Imervue.gpu_image_view import ram_budget
from Imervue.gpu_image_view.images import image_loader
from Imervue.user_settings.user_setting_dict import user_setting_dict

_PUBLIC_NAMES = (
    "open_path", "decode_image_file", "decode_image", "load_image_file", "_load_raw",
    "_load_raster", "_load_raster_thumbnail", "_load_svg", "_ensure_rgba", "decode_slot",
    "_scan_images", "_scan_images_for_user", "_sort_for_user", "_is_listed",
    "LoadDeepZoomWorker", "FolderScanWorker", "cancel_folder_scan", "_open_folder",
    "_open_file", "_on_folder_scan_batch", "_on_folder_scan_finished", "_maybe_hint_heif",
    "_maybe_collapse_stacks", "_apply_folder_scan_paths", "_locate_current_index",
)


@pytest.mark.parametrize("name", _PUBLIC_NAMES)
def test_every_name_callers_use_is_importable_from_the_loader(name):
    assert hasattr(image_loader, name)


# ---------------------------------------------------------------- LoadDeepZoomWorker

class _Budget:
    def __init__(self, *, grant=True):
        self.grant = grant
        self.reserved: list[int] = []
        self.released = 0

    def reserve(self, _owner, amount):
        self.reserved.append(amount)
        return self.grant

    def release(self, _owner):
        self.released += 1


def _record(worker):
    log = []
    worker.signals.finished.connect(lambda dzi, path: log.append(("finished", path)))
    worker.signals.error.connect(lambda path, msg: log.append(("error", path, msg)))
    worker.signals.completed.connect(
        lambda w, result, msg: log.append(("completed", result is not None, msg)))
    return log


@pytest.mark.parametrize("options", [{}, {"recipe": None}, {"recipe": "r"}])
def test_worker_decodes_through_the_patchable_loader_name(qapp, monkeypatch, tmp_path, options):
    from Imervue.gpu_image_view.tile_loader_offline import file_signature
    from Imervue.image.recipe_store import recipe_store

    source = tmp_path / "a.png"
    source.write_bytes(b"image")
    monkeypatch.setattr(recipe_store, "get_for_decode", lambda _p: pytest.fail("unexpected lookup"))
    calls = []

    def fake_load(path, thumbnail, recipe):
        calls.append((path, thumbnail, recipe))
        return np.zeros((4, 4, 4), dtype=np.uint8)

    monkeypatch.setattr(image_loader, "load_image_file", fake_load)
    worker = image_loader.LoadDeepZoomWorker(str(source), preview=True, **options)
    log = _record(worker)
    worker.run()
    assert calls == [(str(source), True, options.get("recipe"))]
    assert worker.source_signature == file_signature(str(source))
    assert log == [("finished", str(source)), ("completed", True, "")]
    assert worker.completed.is_set()


@pytest.mark.parametrize("outcome", [
    "changed", "appeared", "vanished", "size", "mtime", "unstable", "over_budget",
])
def test_changed_source_requires_fresh_recipe_and_admission(qapp, monkeypatch, outcome):
    from Imervue.gpu_image_view.images import image_loader_deep_zoom
    from Imervue.gpu_image_view.tile_loader_offline import file_signature
    from Imervue.image.recipe import Recipe
    from Imervue.image.recipe_store import recipe_store

    old = SimpleNamespace(st_size=5, st_mtime_ns=10, st_dev=0, st_ino=1)
    current = SimpleNamespace(st_size=5, st_mtime_ns=10, st_dev=0, st_ino=2)
    if outcome in ("size", "mtime"):
        old.st_ino = 0
        if outcome == "size":
            old.st_size = 6
        else:
            old.st_mtime_ns = 11
    edited = Recipe(exposure=0.5)
    observed = None if outcome == "appeared" else old
    lookup = Mock(side_effect=[(None, observed), (edited, old if outcome == "unstable" else current)])
    monkeypatch.setattr(recipe_store, "get_for_decode", lookup)
    stat = Mock(side_effect=[FileNotFoundError() if outcome == "vanished" else current, current])
    monkeypatch.setattr(image_loader_deep_zoom, "os", SimpleNamespace(stat=stat))
    estimate = Mock(side_effect=lambda _path, recipe: 10 if recipe is None else 60)
    monkeypatch.setattr(ram_budget, "decode_reservation", estimate)
    decode = Mock(return_value=np.zeros((2, 2, 4), dtype=np.uint8))
    monkeypatch.setattr(image_loader, "load_image_file", decode)
    budget = ram_budget.RamBudget(40 if outcome == "over_budget" else 100)
    worker = image_loader.LoadDeepZoomWorker("a.png", memory_budget=budget, load_stored_recipe=True)
    log = _record(worker)
    worker.run()
    assert lookup.call_count == 2
    assert [c.args[1] for c in estimate.call_args_list] == [None, edited]
    if outcome not in ("unstable", "over_budget"):
        decode.assert_called_once_with("a.png", thumbnail=False, recipe=edited)
        assert worker.source_signature == file_signature("a.png", current)
        assert log == [("completed", True, "")]
        budget.release(worker)
    else:
        assert not decode.called and log[-1][:2] == ("completed", False)
        assert bool(log[-1][2]) is (outcome == "unstable")
    assert budget.used_bytes == 0


@pytest.mark.parametrize("weak", ["lookup", "decode"])
def test_worker_keeps_the_stronger_source_on_an_agreeing_read(qapp, monkeypatch, weak):
    from Imervue.gpu_image_view.images import image_loader_deep_zoom
    from Imervue.image.recipe_store import recipe_store

    strong = SimpleNamespace(st_size=5, st_mtime_ns=10, st_dev=0, st_ino=1)
    unknown = SimpleNamespace(st_size=5, st_mtime_ns=10, st_dev=0, st_ino=0)
    lookup = Mock(return_value=(None, unknown if weak == "lookup" else strong))
    current = unknown if weak == "decode" else strong
    monkeypatch.setattr(recipe_store, "get_for_decode", lookup)
    monkeypatch.setattr(image_loader_deep_zoom, "os", SimpleNamespace(stat=lambda _p: current))
    monkeypatch.setattr(image_loader, "load_image_file",
                        lambda *_a, **_kw: np.zeros((2, 2, 4), dtype=np.uint8))
    worker = image_loader.LoadDeepZoomWorker("a.png", load_stored_recipe=True)
    delivered = []
    worker.signals.finished.connect(lambda result, _p: delivered.append(result.source_signature))
    worker.run()
    assert delivered == [(5, 10, ".png", (0, 1))]
    lookup.assert_called_once_with("a.png", on_identity=ANY)


def test_aborted_worker_never_decodes_and_completes_empty(qapp, monkeypatch):
    monkeypatch.setattr(image_loader, "load_image_file", lambda *a, **k: pytest.fail("decoded"))
    worker = image_loader.LoadDeepZoomWorker("a.png")
    log = _record(worker)
    worker.abort()
    worker.run()
    assert log == [("completed", False, "")]


def test_failed_decode_reports_the_error_then_completes(qapp, monkeypatch):
    def boom(*_a, **_k):
        raise OSError("broken file")

    monkeypatch.setattr(image_loader, "load_image_file", boom)
    worker = image_loader.LoadDeepZoomWorker("a.png")
    log = _record(worker)
    worker.run()
    assert log == [("error", "a.png", "broken file"), ("completed", False, "broken file")]


def test_budgeted_worker_hands_its_result_only_through_completed(qapp, monkeypatch):
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda path, recipe: 7)
    monkeypatch.setattr(image_loader, "load_image_file",
                        lambda *a, **k: np.zeros((4, 4, 4), dtype=np.uint8))
    budget = _Budget()
    worker = image_loader.LoadDeepZoomWorker("a.png", memory_budget=budget)
    log = _record(worker)
    worker.run()
    assert log == [("completed", True, "")]
    assert budget.reserved[0] == 7 and len(budget.reserved) == 2
    assert budget.released == 0


def test_budget_refusal_skips_the_decode_and_releases(qapp, monkeypatch):
    monkeypatch.setattr(ram_budget, "decode_reservation", lambda path, recipe: 7)
    monkeypatch.setattr(image_loader, "load_image_file", lambda *a, **k: pytest.fail("decoded"))
    budget = _Budget(grant=False)
    worker = image_loader.LoadDeepZoomWorker("a.png", memory_budget=budget)
    log = _record(worker)
    worker.run()
    assert log == [("completed", False, "")]
    assert budget.released == 1


# ---------------------------------------------------------------- FolderScanWorker

def test_folder_scan_batches_at_least_thirty_two_paths(qapp, tmp_path):
    for i in range(40):
        (tmp_path / f"{i}.png").write_bytes(b"x")
    (tmp_path / "notes.txt").write_bytes(b"x")
    worker = image_loader.FolderScanWorker(str(tmp_path), batch_size=1)
    assert worker.batch_size == 32
    batches, finished = [], []
    worker.signals.batch.connect(lambda _f, batch: batches.append(len(batch)))
    worker.signals.finished.connect(lambda _f, images: finished.append(images))
    worker.run()
    assert batches == [32, 8]
    assert len(finished) == 1 and len(finished[0]) == 40


def test_folder_scan_of_a_missing_folder_finishes_empty(qapp, tmp_path):
    worker = image_loader.FolderScanWorker(str(tmp_path / "gone"))
    finished = []
    worker.signals.finished.connect(lambda folder, images: finished.append((folder, images)))
    worker.run()
    assert finished == [(str(tmp_path / "gone"), [])]


def test_aborted_folder_scan_emits_nothing(qapp, tmp_path):
    (tmp_path / "a.png").write_bytes(b"x")
    worker = image_loader.FolderScanWorker(str(tmp_path))
    emitted = []
    worker.signals.batch.connect(lambda *a: emitted.append("batch"))
    worker.signals.finished.connect(lambda *a: emitted.append("finished"))
    worker.abort()
    worker.run()
    assert emitted == []


def test_folder_scan_publishes_a_small_first_batch(qapp, tmp_path):
    for i in range(300):
        (tmp_path / f"{i:03}.png").write_bytes(b"x")
    worker = image_loader.FolderScanWorker(str(tmp_path))
    batches = []
    worker.signals.batch.connect(lambda _f, batch: batches.append(len(batch)))
    worker.run()
    assert batches == [32, 256, 12]


def test_folder_scan_whose_sort_fails_still_finishes(qapp, tmp_path, monkeypatch):
    from Imervue.gpu_image_view.images import image_loader_scan
    for name in ("b.png", "a.png"):
        (tmp_path / name).write_bytes(b"x")

    def broken(_paths):
        raise RuntimeError("header read exploded")

    monkeypatch.setattr(image_loader_scan, "_sort_for_user", broken)
    finished = []
    worker = image_loader.FolderScanWorker(str(tmp_path))
    worker.signals.finished.connect(lambda _f, images: finished.append(images))
    worker.run()
    assert finished == [[str(tmp_path / "a.png"), str(tmp_path / "b.png")]]


def test_folder_scan_that_fails_mid_listing_still_finishes(qapp, tmp_path, monkeypatch):
    from Imervue.gpu_image_view.images import image_loader_scan
    (tmp_path / "a.png").write_bytes(b"x")

    def broken(_entry):
        raise RuntimeError("attribute read exploded")

    monkeypatch.setattr(image_loader_scan, "_is_listed", broken)
    finished = []
    worker = image_loader.FolderScanWorker(str(tmp_path))
    worker.signals.finished.connect(lambda _f, images: finished.append(images))
    worker.run()
    assert finished == [[]]


def test_header_sort_batches_come_in_name_order(qapp, tmp_path, monkeypatch):
    from Imervue.gpu_image_view.images import image_loader_scan
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    for name in ("b.png", "a.png"):
        (tmp_path / name).write_bytes(b"x")
    sorted_lists = []
    monkeypatch.setattr(image_loader_scan, "_sort_for_user",
                        lambda paths: sorted_lists.append(list(paths)) or list(paths))
    user_setting_dict["sort_by"] = "resolution"
    batches = []
    worker = image_loader.FolderScanWorker(str(tmp_path))
    worker.signals.batch.connect(lambda _f, batch: batches.append(batch))
    worker.run()
    assert batches == [[str(tmp_path / "a.png"), str(tmp_path / "b.png")]]
    assert len(sorted_lists) == 1     # only the final list opens the files


# ---------------------------------------------------------------- sorting helpers

def test_sort_for_user_follows_the_name_setting(monkeypatch):
    monkeypatch.setitem(user_setting_dict, "sort_by", "name")
    monkeypatch.setitem(user_setting_dict, "sort_ascending", False)
    paths = [os.path.join("d", n) for n in ("img2.png", "img10.png", "img1.png")]
    assert [os.path.basename(p) for p in image_loader._sort_for_user(paths)] == [
        "img10.png", "img2.png", "img1.png"]


def test_scan_sorted_by_size_orders_by_the_listing(tmp_path):
    (tmp_path / "big.png").write_bytes(b"x" * 50)
    (tmp_path / "small.png").write_bytes(b"x")
    result = image_loader._scan_images(str(tmp_path), sort_by="size", ascending=True)
    assert [os.path.basename(p) for p in result] == ["small.png", "big.png"]


def test_locate_current_index_matches_exact_then_normalised_paths():
    images = ["a/x.png", os.path.normpath("b/y.png")]
    assert image_loader._locate_current_index(images, "a/x.png") == 0
    assert image_loader._locate_current_index(images, "b/./y.png") == 1
    assert image_loader._locate_current_index(images, "c/z.png") == 0


# ---------------------------------------------------------------- open_path dispatch

def test_open_path_dispatches_folders_and_viewer_files(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(image_loader, "_open_folder", lambda gui, p: calls.append(("folder", p)))
    monkeypatch.setattr(image_loader, "_open_file", lambda gui, p: calls.append(("file", p)))
    (tmp_path / "a.PNG").write_bytes(b"x")
    (tmp_path / "notes.txt").write_bytes(b"x")
    image_loader.open_path(None, str(tmp_path))
    image_loader.open_path(None, str(tmp_path / "a.PNG"))
    image_loader.open_path(None, str(tmp_path / "notes.txt"))
    image_loader.open_path(None, str(tmp_path / "missing.png"))
    assert calls == [("folder", tmp_path), ("file", tmp_path / "a.PNG")]


class _RecordingModel:
    def __init__(self, log):
        self._log = log
        self.images = []

    def set_images(self, images):
        self._log.append(("set_images", [os.path.basename(p) for p in images]))
        self.images = list(images)


def test_open_file_sets_viewer_state_in_order(tmp_path):
    for name in ("a.png", "b.png"):
        (tmp_path / name).write_bytes(b"x")
    log = []

    class _Viewer:
        def __setattr__(self, key, value):
            if key in ("current_index", "tile_grid_mode", "_unfiltered_images"):
                log.append((key, value if key != "_unfiltered_images" else len(value)))
            object.__setattr__(self, key, value)

    viewer = _Viewer()
    viewer.model = _RecordingModel(log)
    viewer.load_deep_zoom_image = lambda path: log.append(("load", os.path.basename(path)))
    viewer.main_window = SimpleNamespace(
        _reapply_filter_preserving_current=lambda: log.append(("reapply",)))
    log.clear()
    image_loader._open_file(viewer, tmp_path / "b.png")
    assert log == [
        ("_unfiltered_images", 2), ("set_images", ["a.png", "b.png"]), ("current_index", 1),
        ("tile_grid_mode", False), ("load", "b.png"), ("reapply",),
    ]
    assert viewer._folder_scan_active is False
    assert user_setting_dict["user_last_folder"] == str(tmp_path)
    assert user_setting_dict["user_recent_images"][0] == str(tmp_path / "b.png")


def test_cancel_folder_scan_survives_a_failing_abort(qapp):
    class _Worker:
        def abort(self):
            raise RuntimeError("already gone")

    view = SimpleNamespace(_folder_scan_worker=_Worker())
    image_loader.cancel_folder_scan(view)
    assert view._folder_scan_generation == 1
    assert view._folder_scan_worker is None
    assert view._folder_scan_updates is None
    assert view._folder_scan_active is False


def test_open_folder_scans_progressively_to_the_plugins(qapp, tmp_path, pump_until):
    for name in ("b.png", "a.png"):
        (tmp_path / name).write_bytes(b"x")
    loaded, dispatched = [], []
    manager = SimpleNamespace(
        dispatch_folder_opened=lambda folder, images, gui: dispatched.append((folder, images)))
    view = SimpleNamespace(model=SimpleNamespace(images=[]), current_index=5,
                           main_window=SimpleNamespace(plugin_manager=manager))
    view.load_tile_grid_async = lambda paths: loaded.append((list(paths), view._folder_scan_active))
    image_loader._open_folder(view, Path(str(tmp_path)))
    assert loaded[0] == ([], True) and view.current_index == 0
    assert pump_until(lambda: dispatched)
    names = [os.path.basename(p) for p in dispatched[0][1]]
    assert dispatched[0][0] == str(tmp_path) and names == ["a.png", "b.png"]
    assert [os.path.basename(p) for p in loaded[-1][0]] == ["a.png", "b.png"]
    assert view._folder_scan_active is False and view._folder_scan_worker is None
    assert user_setting_dict["user_last_folder"] == str(tmp_path)


def test_folder_scan_paths_go_to_the_window_refresh_when_it_has_one(monkeypatch):
    monkeypatch.setitem(user_setting_dict, "stack_raw_jpeg_pairs", False)
    refreshed = []
    view = SimpleNamespace(
        main_window=SimpleNamespace(_apply_refreshed_image_list=refreshed.append),
        load_tile_grid_async=lambda _p: pytest.fail("grid loaded directly"))
    image_loader._apply_folder_scan_paths(view, ["a.png"])
    assert refreshed == [["a.png"]] and view._unfiltered_images == ["a.png"]
    assert view._stack_members == {}


def test_stale_scan_batches_are_ignored():
    view = SimpleNamespace(_folder_scan_generation=2,
                           _folder_scan_updates=SimpleNamespace(add=lambda b: pytest.fail("add")))
    image_loader._on_folder_scan_batch(view, "f", ["a.png"], 1)
    image_loader._on_folder_scan_finished(view, "f", ["a.png"], 1)
