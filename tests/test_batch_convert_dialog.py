"""Qt smoke tests for ``BatchConvertDialog``'s layout and control wiring.

Pins every top-level item in order, the source row and Browse rescan, the
format combo, the quality label + slider (text tracking, format-driven
visibility), the option boxes, the same-folder toggle hiding the output row,
and the button row, so restructuring ``_build_ui`` cannot drop, reorder or
rewire a control.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PIL import Image
from PySide6.QtWidgets import QCheckBox, QLabel, QMessageBox, QPushButton

from Imervue.gui import batch_convert_dialog as mod
from Imervue.gui.batch_convert_dialog import BatchConvertDialog


@pytest.fixture(autouse=True)
def _english(monkeypatch):
    monkeypatch.setattr(mod.language_wrapper, "language_word_dict", {})


def _make(paths=None):
    return BatchConvertDialog(SimpleNamespace(main_window=None), paths=paths)


@pytest.fixture
def dialog(qapp):
    dlg = _make()
    yield dlg
    dlg.deleteLater()


def _items(dlg):
    layout = dlg.layout()
    return [layout.itemAt(i).widget() or layout.itemAt(i).layout() for i in range(layout.count())]


def _row(layout):
    return [layout.itemAt(i).widget() for i in range(layout.count())]


def _describe(x):
    if isinstance(x, (QLabel, QCheckBox, QPushButton)):
        return (type(x).__name__, x.text())
    return type(x).__name__


def test_top_level_order(dialog):
    assert [_describe(x) for x in _items(dialog)] == [
        "QHBoxLayout", ("QLabel", "Source folder:"), "QHBoxLayout", ("QLabel", "0 image(s) found"),
        "QHBoxLayout", ("QLabel", "Quality: 85"), "QSlider",
        ("QCheckBox", "Skip images already in target format"),
        ("QCheckBox", "Delete original files after conversion"),
        ("QCheckBox", "Save to same folder as source"), ("QLabel", "Output folder:"),
        "QHBoxLayout", "QProgressBar", ("QLabel", ""), "BatchResultRow", "QHBoxLayout",
    ]


def test_source_row(dialog):
    row = _items(dialog)[2]
    edit, browse = _row(row)
    assert edit is dialog._src_edit  # noqa: SLF001
    assert edit.placeholderText() == "Choose a folder with images..."
    assert browse.text() == "Browse..."
    assert row.stretch(0) == 1


def test_source_browse_scans_and_fills_output(dialog, monkeypatch, tmp_path):
    for name in ("a.png", "b.jpg"):
        Image.new("RGB", (4, 4)).save(tmp_path / name)
    monkeypatch.setattr(mod.QFileDialog, "getExistingDirectory",
                        staticmethod(lambda *_a, **_k: str(tmp_path)))
    _row(_items(dialog)[2])[1].click()
    assert dialog._src_edit.text() == str(tmp_path)  # noqa: SLF001
    assert len(dialog._paths) == 2  # noqa: SLF001
    assert dialog._count_label.text() == "2 image(s) found"  # noqa: SLF001
    assert dialog._out_edit.text() == str(tmp_path)  # noqa: SLF001
    assert dialog._start_btn.isEnabled()  # noqa: SLF001


def test_format_row(dialog):
    label, combo = _row(_items(dialog)[4])
    assert label.text() == "Convert to:"
    assert combo is dialog._fmt_combo  # noqa: SLF001
    assert combo.currentText() == "WebP"
    assert [combo.itemText(i) for i in range(combo.count())] == list(mod.available_formats())
    assert combo.toolTip().startswith("Output container")


def test_quality_tracks_the_slider_and_the_format(dialog):
    label, slider = dialog._quality_label, dialog._quality_slider  # noqa: SLF001
    assert (slider.minimum(), slider.maximum(), slider.value()) == (0, 100, 85)
    assert slider.toolTip().startswith("Compression quality")
    slider.setValue(40)
    assert label.text() == "Quality: 40"
    assert not label.isHidden() and not slider.isHidden()
    dialog._fmt_combo.setCurrentText("PNG")  # noqa: SLF001
    assert label.isHidden() and slider.isHidden()
    dialog._fmt_combo.setCurrentText("JPEG")  # noqa: SLF001
    assert not label.isHidden() and not slider.isHidden()


def test_option_boxes(dialog):
    assert dialog._skip_same.isChecked()  # noqa: SLF001
    assert not dialog._delete_orig.isChecked()  # noqa: SLF001
    assert dialog._skip_same.toolTip().startswith("Don't re-encode")  # noqa: SLF001
    assert dialog._delete_orig.toolTip().startswith("Move originals to recycle bin")  # noqa: SLF001


def test_same_dir_toggle_shows_output_row(dialog, monkeypatch):
    check = dialog._same_dir_check  # noqa: SLF001
    edit, browse = _row(_items(dialog)[11])
    assert (edit, browse) == (dialog._out_edit, dialog._out_browse)  # noqa: SLF001
    widgets = (dialog._out_label, edit, browse)  # noqa: SLF001
    assert check.isChecked()
    assert all(w.isHidden() for w in widgets)
    check.setChecked(False)
    assert not any(w.isHidden() for w in widgets)
    monkeypatch.setattr(mod.QFileDialog, "getExistingDirectory",
                        staticmethod(lambda *_a, **_k: "/out"))
    browse.click()
    assert edit.text() == "/out"
    check.setChecked(True)
    assert all(w.isHidden() for w in widgets)


def test_progress_and_buttons(dialog):
    bar = _items(dialog)[12]
    assert bar is dialog._progress and bar.isHidden()  # noqa: SLF001
    assert bar.format() == "%v / %m  (%p%)"
    stretch, cancel, background, start = _row(_items(dialog)[15])
    assert stretch is None
    assert cancel.text() == "Cancel"
    assert start is dialog._start_btn and start.text() == "Convert"  # noqa: SLF001
    assert background.text() == "Run in Background" and not background.isEnabled()
    dialog.show()
    cancel.click()
    assert not dialog.isVisible()


def test_paths_prefill_both_folders(qapp, tmp_path):
    path = tmp_path / "x.png"
    Image.new("RGB", (4, 4)).save(path)
    dlg = _make(paths=[str(path)])
    try:
        assert dlg._src_edit.text() == str(tmp_path)  # noqa: SLF001
        assert dlg._out_edit.text() == str(tmp_path)  # noqa: SLF001
        assert dlg._count_label.text() == "1 image(s) found"  # noqa: SLF001
        assert dlg._start_btn.isEnabled()  # noqa: SLF001
    finally:
        dlg.deleteLater()


def test_edited_source_invalidates_selection_and_confirms_actual_inputs(qapp, tmp_path, monkeypatch):
    old = tmp_path / "old.png"
    folder = tmp_path / "new"
    folder.mkdir()
    new = folder / "new.png"
    for path in (old, new):
        Image.new("RGB", (4, 4)).save(path)
    dlg = _make([str(old)])
    prompts, started = [], []

    def answer(box):
        prompts.append((box.text(), box.detailedText(), box.standardButton(box.defaultButton())))
        return QMessageBox.StandardButton.No if len(prompts) == 1 else QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "exec", answer)
    monkeypatch.setattr(mod, "job_registry", lambda: SimpleNamespace(add=lambda *_args: None))
    monkeypatch.setattr(mod._ConvertWorker, "start", lambda worker: started.append(worker))
    try:
        dlg._delete_orig.setChecked(True)
        assert dlg._source.choose("folder")
        dlg._src_edit.setText(str(folder))
        assert not dlg._start_btn.isEnabled()
        dlg._do_convert()
        assert not started
        dlg._src_edit.editingFinished.emit()
        assert dlg._start_btn.isEnabled()
        dlg._start_btn.click()
        assert not started
        text, details, default = prompts[0]
        assert default == QMessageBox.StandardButton.No
        assert "1 image" in text and str(folder) in text
        assert details == str(new)
        dlg._start_btn.click()
        assert len(started) == 1
        assert started[0]._paths == [str(new)]
        assert started[0]._output_dir == str(folder)
        assert started[0]._delete_originals
        assert not dlg._src_edit.isEnabled() and not _row(_items(dlg)[2])[1].isEnabled()
        dlg._do_convert()
        assert len(started) == 1
        started[0].finished.emit()
        assert dlg._start_btn.isEnabled() and dlg._src_edit.isEnabled()
    finally:
        dlg.deleteLater()


def test_manual_empty_source_never_selects_working_directory(dialog, tmp_path, monkeypatch):
    Image.new("RGB", (4, 4)).save(tmp_path / "a.png")
    monkeypatch.chdir(tmp_path)
    dialog._src_edit.setText(str(tmp_path))
    dialog._src_edit.editingFinished.emit()
    assert dialog._start_btn.isEnabled()
    dialog._src_edit.clear()
    dialog._src_edit.editingFinished.emit()
    assert not dialog._start_btn.isEnabled()
    assert not dialog._paths
