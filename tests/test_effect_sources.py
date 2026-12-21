"""Tests for applying an effect to this photo or to every selected one."""
from __future__ import annotations

from types import SimpleNamespace

from PIL import Image

from Imervue.gui.effect_sources import (
    EffectBatchWorker,
    SourceChoice,
    batch_summary,
    finish_batch,
    selected_photos,
)


def _photos(tmp_path, names=("b.png", "a.png")):
    paths = []
    for name in names:
        path = tmp_path / name
        Image.new("RGB", (6, 4), (10, 20, 30)).save(path)
        paths.append(str(path))
    return paths


def test_selected_photos_needs_two_or_more():
    assert selected_photos(SimpleNamespace(selected_tiles={"b", "a"})) == ["a", "b"]
    assert selected_photos(SimpleNamespace(selected_tiles={"a"})) == []
    assert selected_photos(SimpleNamespace()) == []
    assert selected_photos(None) == []


def test_batch_summary_counts_saved_and_failed():
    assert batch_summary(3, 0) == "Saved 3 copies"
    assert batch_summary(2, 1) == "Saved 2 copies · 1 failed"


def test_without_a_selection_there_is_no_choice(qapp):
    choice = SourceChoice(SimpleNamespace(selected_tiles=set()), "one.png")
    assert choice.row is None and choice.combo is None
    assert choice.paths() == ["one.png"] and not choice.is_batch()


def test_with_a_selection_the_choice_offers_both(qapp):
    viewer = SimpleNamespace(selected_tiles={"x.png", "y.png", "z.png"})
    choice = SourceChoice(viewer, "x.png")
    assert choice.combo.count() == 2
    assert choice.combo.itemText(1) == "The 3 selected photos"
    assert choice.paths() == ["x.png"]
    choice.combo.setCurrentIndex(1)
    assert choice.paths() == ["x.png", "y.png", "z.png"] and choice.is_batch()


def test_the_batch_saves_a_copy_beside_each_photo(qapp, tmp_path):
    paths = _photos(tmp_path)
    worker = EffectBatchWorker(paths, lambda arr: 255 - arr, "velvia")
    results = []
    worker.done.connect(lambda ok, text: results.append((ok, text)))
    worker.run()
    assert results == [(True, "Saved 2 copies")]
    assert sorted(p.name for p in tmp_path.glob("*_velvia.png")) == ["a_velvia.png",
                                                                       "b_velvia.png"]
    assert worker.job_state.cancelled is False


def test_a_failing_photo_is_reported_and_the_rest_go_on(qapp, tmp_path, caplog):
    paths = _photos(tmp_path)
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"nope")
    worker = EffectBatchWorker([str(broken), *paths], lambda arr: arr, "fx")
    results = []
    worker.done.connect(lambda ok, text: results.append((ok, text)))
    with caplog.at_level("ERROR", logger="Imervue.effect_sources"):
        worker.run()
    assert results == [(False, "Saved 2 copies · 1 failed")]
    assert worker.failed == [str(broken)] and len(worker.saved) == 2


def test_a_cancelled_batch_stops(qapp, tmp_path):
    paths = _photos(tmp_path)
    worker = EffectBatchWorker(paths, lambda arr: arr, "fx")
    worker.job_state.request_cancel()
    worker.run()
    assert worker.saved == []


def test_finish_batch_toasts_and_closes_on_success(monkeypatch):
    from Imervue.gui import _apply_save
    toasts, closed = [], []
    monkeypatch.setattr(_apply_save, "finalize_worker", lambda dialog: None)
    monkeypatch.setattr(_apply_save, "show_toast",
                        lambda viewer, text, error=False: toasts.append((text, error)))
    dialog = SimpleNamespace(_viewer=None, accept=lambda: closed.append(True))
    finish_batch(dialog, True, "Saved 2 copies")
    finish_batch(dialog, False, "Saved 1 copies · 1 failed")
    assert toasts == [("Saved 2 copies", False), ("Saved 1 copies · 1 failed", True)]
    assert closed == [True]


def test_an_effect_dialog_runs_the_batch_for_the_selection(qapp, tmp_path, monkeypatch):
    from Imervue.gui import velvia_dialog
    paths = _photos(tmp_path)
    started = []
    monkeypatch.setattr(velvia_dialog.EffectBatchWorker, "start",
                        lambda self: started.append(list(self._paths)))
    viewer = SimpleNamespace(selected_tiles=set(paths))
    dialog = velvia_dialog.VelviaDialog(viewer, paths[0], None)
    try:
        dialog._sources.combo.setCurrentIndex(1)
        dialog._commit()
        assert started == [sorted(paths)]
    finally:
        dialog._worker = None
        dialog.deleteLater()


def test_the_transform_gets_each_photo_at_full_size(qapp, tmp_path):
    paths = _photos(tmp_path, ("one.png",))
    seen = []
    worker = EffectBatchWorker(paths, lambda arr: (seen.append(arr.shape), arr)[1], "fx")
    worker.run()
    assert seen == [(4, 6, 4)]
