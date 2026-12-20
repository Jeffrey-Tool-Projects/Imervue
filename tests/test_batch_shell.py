"""Tests for the shared parts of the batch dialogs."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QVBoxLayout

from Imervue.gui import batch_shell
from Imervue.gui.batch_shell import (
    FOLDER,
    SELECTION,
    VIEW,
    BatchResultRow,
    BatchSourceCombo,
    common_folder,
    open_folder,
    run_in_background_button,
    source_choices,
)


def _viewer(selected=(), images=()):
    return SimpleNamespace(main_window=None, selected_tiles=set(selected),
                           model=SimpleNamespace(images=list(images)))


# ---------------------------------------------------------------------------
# Which photos
# ---------------------------------------------------------------------------

def test_source_choices_offer_the_selection_then_the_view():
    choices = source_choices(_viewer({"b", "a"}, ["a", "b", "c"]))
    assert [(key, paths) for key, _label, paths in choices] == [
        (SELECTION, ["a", "b"]), (VIEW, ["a", "b", "c"])]
    assert choices[0][1] == "Selected photos (2)"
    assert choices[1][1] == "All photos in view (3)"


def test_source_choices_without_photos_are_empty():
    assert source_choices(_viewer()) == []
    assert source_choices(SimpleNamespace(main_window=None)) == []


def test_a_preset_list_takes_the_selections_place_in_its_order():
    choices = source_choices(_viewer({"x"}, ["x", "y"]), preset=["y", "x"])
    assert choices[0] == (SELECTION, "Selected photos (2)", ["y", "x"])


def test_common_folder(tmp_path):
    a, b = tmp_path / "one" / "a.png", tmp_path / "two" / "b.png"
    assert common_folder([str(a), str(b)]) == str(tmp_path)
    assert common_folder([str(a)]) == str(tmp_path / "one")
    assert common_folder([]) == ""


def test_common_folder_across_drives_is_empty(monkeypatch):
    monkeypatch.setattr(batch_shell.os.path, "commonpath",
                        lambda _paths: (_ for _ in ()).throw(ValueError("drives")))
    assert common_folder(["C:/a.png", "D:/b.png"]) == ""


def test_the_combo_defaults_to_the_selection_and_offers_a_folder(qapp):
    combo = BatchSourceCombo(_viewer({"a"}, ["a", "b"]))
    assert [combo.itemData(i) for i in range(combo.count())] == [SELECTION, VIEW, FOLDER]
    assert combo.key == SELECTION and combo.paths() == ["a"]
    seen = []
    combo.chosen.connect(lambda key, paths: seen.append((key, paths)))
    assert combo.choose(VIEW)
    assert seen[-1] == (VIEW, ["a", "b"])
    assert combo.choose(FOLDER) and combo.paths() == []
    assert not combo.choose("nothing")


def test_the_combo_without_a_folder_choice(qapp):
    combo = BatchSourceCombo(_viewer(images=["a"]), allow_folder=False)
    assert [combo.itemData(i) for i in range(combo.count())] == [VIEW]


def test_which_photos_is_not_remembered_for_the_next_run(qapp):
    from Imervue.gui.remembered_options import capture
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    layout.addWidget(BatchSourceCombo(_viewer({"a"}, ["a"])))
    layout.addWidget(QCheckBox())
    try:
        assert list(capture(dialog)) == ["check:0"]
    finally:
        dialog.deleteLater()


# ---------------------------------------------------------------------------
# After a run
# ---------------------------------------------------------------------------

def test_open_folder_refuses_a_missing_folder(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(batch_shell.QDesktopServices, "openUrl",
                        lambda url: opened.append(url.toLocalFile()) or True)
    assert not open_folder("")
    assert not open_folder(str(tmp_path / "missing"))
    assert open_folder(str(tmp_path))
    assert Path(opened[0]) == tmp_path


def test_the_result_row_shows_the_folder_and_the_failures(qapp, tmp_path, monkeypatch):
    shown, opened = [], []
    monkeypatch.setattr(batch_shell, "open_folder", lambda folder: opened.append(folder))
    row = BatchResultRow(lambda: shown.append(True))
    try:
        assert row.isHidden()
        row.show_result(str(tmp_path), 0)
        assert not row.isHidden() and row.failures_button.isHidden()
        row.open_button.click()
        assert opened == [str(tmp_path)]
        row.show_result(str(tmp_path), 2)
        assert row.failures_button.text() == "Show Failures (2)"
        assert not row.failures_button.isHidden()
        row.failures_button.click()
        assert shown == [True]
        row.show_result("", 0)
        assert row.isHidden()
    finally:
        row.deleteLater()


class _Worker(QObject):
    finished = Signal()


def test_run_in_background_hides_the_dialog_until_the_job_ends(qapp):
    dialog = QDialog()
    dialog._worker = None
    closed = []
    dialog.finished.connect(lambda *_: closed.append(True))
    button = run_in_background_button(dialog)
    try:
        assert button.text() == "Run in Background" and not button.isEnabled()
        dialog.show()
        button.setEnabled(True)
        button.click()                      # no job: nothing to hand over
        assert dialog.isVisible()
        worker = _Worker()
        dialog._worker = worker
        button.click()
        assert not dialog.isVisible() and not closed
        worker.finished.emit()
        assert closed == [True]
    finally:
        dialog.deleteLater()


def test_a_shown_dialog_is_not_closed_when_the_job_ends(qapp):
    dialog = QDialog()
    dialog.show()
    batch_shell._close_if_hidden(dialog)
    try:
        assert dialog.isVisible()
    finally:
        dialog.close()
        dialog.deleteLater()


def test_open_batch_dialog_is_modeless_and_reused(qapp):
    owner = QObject()
    built = []

    def factory():
        built.append(QDialog())
        return built[-1]

    viewer = SimpleNamespace(main_window=owner)
    first = batch_shell.open_batch_dialog(viewer, "batch_x", factory)
    try:
        assert not first.isModal() and first.isVisible()
        assert batch_shell.open_batch_dialog(viewer, "batch_x", factory) is first
        assert len(built) == 1
    finally:
        first.close()


def test_show_background_jobs_opens_the_jobs_window(monkeypatch):
    from Imervue.gui import background_jobs
    opened = []
    monkeypatch.setattr(background_jobs, "open_background_jobs", opened.append)
    window = object()
    batch_shell.show_background_jobs(SimpleNamespace(main_window=window))
    assert opened == [window]


# ---------------------------------------------------------------------------
# The two batch dialogs
# ---------------------------------------------------------------------------

def test_convert_saves_beside_each_selected_photo(qapp, tmp_path):
    from Imervue.gui.batch_convert_dialog import _ConvertWorker
    sources = []
    for folder in ("one", "two"):
        (tmp_path / folder).mkdir()
        path = tmp_path / folder / "photo.png"
        Image.new("RGB", (4, 4)).save(path)
        sources.append(str(path))
    worker = _ConvertWorker(sources, "", "JPEG", 85, False, True)
    worker.run()
    assert (tmp_path / "one" / "photo.jpg").is_file()
    assert (tmp_path / "two" / "photo.jpg").is_file()


def test_convert_on_a_selection_starts_beside_each_photo(qapp, tmp_path, monkeypatch):
    from Imervue.gui import batch_convert_dialog as mod
    started = []
    monkeypatch.setattr(mod, "job_registry", lambda: SimpleNamespace(add=lambda *_a: None))
    monkeypatch.setattr(mod._ConvertWorker, "start", lambda worker: started.append(worker))
    photo = tmp_path / "a.png"
    Image.new("RGB", (4, 4)).save(photo)
    dialog = mod.BatchConvertDialog(_viewer({str(photo)}, [str(photo)]))
    try:
        assert dialog._source.key == SELECTION and dialog._src_edit.isHidden()
        assert dialog._paths == [str(photo)]
        dialog._do_convert()
        assert started[0]._output_dir == "" and started[0]._paths == [str(photo)]
        assert dialog._background_btn.isEnabled() and not dialog._source.isEnabled()
        started[0].finished.emit()
        assert not dialog._background_btn.isEnabled() and dialog._source.isEnabled()
    finally:
        dialog.deleteLater()


def test_convert_finish_offers_the_folder_and_failures(qapp, tmp_path):
    from Imervue.gui import batch_convert_dialog as mod
    photo = tmp_path / "a.png"
    Image.new("RGB", (4, 4)).save(photo)
    dialog = mod.BatchConvertDialog(_viewer({str(photo)}, [str(photo)]))
    try:
        dialog._output_used = str(tmp_path)
        dialog._same_dir_check.setChecked(False)
        dialog._on_finished(0, 1, 0)
        assert dialog._result_row.failures_button.text() == "Show Failures (1)"
        assert not dialog._result_row.isHidden()
    finally:
        dialog.deleteLater()


def test_export_stays_open_when_some_photos_failed(qapp, tmp_path, monkeypatch):
    from Imervue.gui import batch_export_dialog as mod
    accepted = []
    dialog = mod.BatchExportDialog(_viewer(images=[str(tmp_path / "a.png")]))
    monkeypatch.setattr(mod, "call_later", lambda *_a: accepted.append(True))
    try:
        assert dialog._source.key == VIEW and dialog._paths == [str(tmp_path / "a.png")]
        assert dialog._dir_edit.text() == str(tmp_path)
        dialog._output_used = str(tmp_path)
        dialog._on_finished(0, 1)
        assert not accepted
        assert not dialog._result_row.failures_button.isHidden()
        dialog._on_finished(1, 0)
        assert accepted == [True]
    finally:
        dialog.deleteLater()


def test_export_opens_on_the_view_without_a_selection(qapp, tmp_path, monkeypatch):
    from Imervue.gui import batch_export_dialog as mod
    opened = []
    monkeypatch.setattr(mod, "open_batch_dialog",
                        lambda viewer, key, factory: opened.append(key) or key)
    assert mod.open_batch_export(_viewer()) is None
    assert mod.open_batch_export(_viewer(images=["a.png"])) == "batch_export"
    assert opened == ["batch_export"]


def test_convert_opens_modeless(qapp, monkeypatch):
    from Imervue.gui import batch_convert_dialog as mod
    opened = []
    monkeypatch.setattr(mod, "open_batch_dialog",
                        lambda viewer, key, factory: opened.append(key) or key)
    assert mod.open_batch_convert(_viewer()) == "batch_convert"
