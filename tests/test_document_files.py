"""Native save/close flow with real Qt tabs and real document bundles, without GL."""
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox, QTabWidget, QWidget

from Imervue.paint import document_io
from Imervue.paint.document import PaintDocument
from Imervue.paint.document_files import native_path
from Imervue.paint.document_status import document_status
from Imervue.paint.file_menu import _FileMenuBridge
from Imervue.paint.workspace_tabs import TabManagerMixin


class Canvas(QWidget):
    def __init__(self):
        super().__init__()
        self._doc = PaintDocument()
        self._doc.load_image(np.full((3, 4, 4), 31, dtype=np.uint8))

    def document(self):
        return self._doc

    def set_document(self, doc):
        self._doc = doc

    def reset_view(self):
        self.fitted_shape = self._doc.shape


class Host(QWidget, TabManagerMixin):
    def __init__(self):
        QWidget.__init__(self)
        self._tabs = QTabWidget(self)
        self._tab_dirty = {}
        self.toasts = []
        self.toast = SimpleNamespace(success=self.toasts.append, error=self.toasts.append)
        self.new_tab()
        self._file_menu_bridge = _FileMenuBridge(self)
        self._file_menu_bridge.refresh_recent_menu = lambda: None

    def new_tab(self, **_kwargs):
        self._canvas = Canvas()
        self._tabs.addTab(self._canvas, f"Untitled-{self._tabs.count() + 1}")
        self._tabs.setCurrentWidget(self._canvas)
        self._tab_dirty[self._canvas] = True
        return self._canvas

    def canvas(self):
        return self._canvas

    def _refresh_status_line(self):
        pass

    def _ensure_undo_stack(self):
        pass


@pytest.fixture
def host(qapp):
    workspace = Host()
    yield workspace
    workspace.deleteLater()


@pytest.mark.parametrize(("path", "expected"), [
    ("paint", "paint.imervue"), ("paint.jpg", "paint.jpg.imervue"),
    ("paint.IMERVUE", "paint.IMERVUE"),
])
def test_native_suffix_does_not_destroy_raster_source(path, expected):
    assert native_path(path) == expected


def test_save_all_preserves_layers_masks_selection_and_active_tab(host, tmp_path, monkeypatch):
    first = host.canvas()
    first.document().add_layer(name="Overlay")
    first.document().add_layer_mask(0, fill=71)
    first.document().set_selection(np.ones((3, 4), dtype=bool))
    second = host.new_tab()
    paths = iter([str(tmp_path / "first"), str(tmp_path / "second.imervue")])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (next(paths), ""))
    assert host._file_menu_bridge.save_all_documents()
    assert host.canvas() is second and host._tabs.currentWidget() is second
    assert not host._has_unsaved_tabs()
    saved = document_io.load_document(tmp_path / "first.imervue")
    assert saved.layer_count == 2 and np.all(saved.layer_at(0).mask == 71)
    assert saved.selection() is not None
    assert document_status(first).saved_format == "imervue"
    assert "first.imervue" in host._tabs.tabToolTip(0)
    # Resaving to the known native destination never prompts again.
    host._set_tab_dirty(first, True)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: pytest.fail("unexpected picker"))
    assert host._file_menu_bridge.save_document(first)


@pytest.mark.parametrize("failure", ["cancel", "disk", "permission", "invalid", "memory"])
def test_save_all_stops_after_partial_success_without_closing_remaining_tabs(
        host, tmp_path, monkeypatch, failure):
    first, second = host.canvas(), host.new_tab()
    paths = iter([str(tmp_path / "first.imervue"),
                  "" if failure == "cancel" else str(tmp_path / "second.imervue")])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (next(paths), ""))
    write = document_io.save_document

    def save(doc, path):
        if doc is second.document():
            errors = {"disk": OSError("disk full"), "permission": PermissionError("read only"),
                      "invalid": ValueError("invalid document"), "memory": MemoryError("memory")}
            raise errors[failure]
        write(doc, path)

    monkeypatch.setattr(document_io, "save_document", save)
    assert not host._file_menu_bridge.save_all_documents()
    assert not host._tab_dirty[first] and host._tab_dirty[second]
    assert host._tabs.count() == 2 and host.canvas() is second
    assert (tmp_path / "first.imervue").exists()
    assert not document_status(second).saved_path


def test_duplicate_destination_cannot_replace_another_open_document(host, tmp_path, monkeypatch):
    first = host.canvas()
    host.new_tab()
    target = str(tmp_path / "one.imervue")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (target, ""))
    assert not host._file_menu_bridge.save_all_documents()
    assert not host._tab_dirty[first] and host._tab_dirty[host.canvas()]
    assert host.toasts


@pytest.mark.parametrize("all_tabs", [False, True])
def test_close_save_targets_non_active_tab_or_all_dirty_documents(host, tmp_path, monkeypatch, all_tabs):
    first, second = host.canvas(), host.new_tab()
    picked = iter([str(tmp_path / "first.imervue"), str(tmp_path / "second.imervue")])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (next(picked), ""))
    monkeypatch.setattr(QMessageBox, "exec", lambda _: 0)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: box.buttons()[0])
    if all_tabs:
        assert host._confirm_discard_all_unsaved()
        assert not host._has_unsaved_tabs()
    else:
        assert host._confirm_discard_unsaved(first)
        assert not host._tab_dirty[first] and host._tab_dirty[second]
    assert host.canvas() is second and host._tabs.count() == 2


def test_open_native_preserves_existing_edits_and_failed_open_creates_no_tab(host, tmp_path):
    first = host.canvas()
    target = tmp_path / "original.imervue"
    document_io.save_document(first.document(), target)
    assert host._file_menu_bridge.open_document_at(str(target))
    second = host.canvas()
    assert second is not first and host._tab_dirty[first] and not host._tab_dirty[second]
    assert document_status(second).source == str(target)
    assert second.fitted_shape == (3, 4)
    assert not host._file_menu_bridge.open_document_at(str(tmp_path / "missing.imervue"))
    assert host._tabs.count() == 2 and host.canvas() is second


def test_empty_document_and_picker_cancel_do_not_claim_saved(host, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: ("", ""))
    assert not host._file_menu_bridge.open_document()
    host.canvas().set_document(PaintDocument())
    assert not host._file_menu_bridge.save_document()
    assert host._tab_dirty[host.canvas()] and not document_status(host.canvas()).saved_path


@pytest.mark.parametrize("error", [OSError("read error"), ValueError("damaged"), MemoryError("memory")])
def test_open_failure_never_changes_existing_document(host, monkeypatch, error):
    canvas = host.canvas()

    def fail(_path):
        raise error

    monkeypatch.setattr(document_io, "load_document", fail)
    assert not host._file_menu_bridge.open_document_at("damaged.imervue")
    assert host.canvas() is canvas and host._tabs.count() == 1 and host._tab_dirty[canvas]
    assert str(error) in host.toasts[-1]


def test_save_as_selects_new_destination_and_never_changes_source(host, tmp_path, monkeypatch):
    state = document_status(host.canvas())
    state.source = "camera.jpg"
    state.saved_path, state.saved_format = str(tmp_path / "previous.imervue"), "imervue"
    target = str(tmp_path / "new.imervue")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (target, ""))
    assert host._file_menu_bridge.save_document_as()
    assert state.saved_path == target and state.source == "camera.jpg"
    assert not (tmp_path / "previous.imervue").exists()


def test_open_same_file_focuses_existing_dirty_tab(host, tmp_path):
    path = tmp_path / "work.imervue"
    document_io.save_document(host.canvas().document(), path)
    bridge = host._file_menu_bridge
    assert bridge.open_document_at(str(path))
    original = host.canvas()
    original.document().add_layer(name="Unsaved")
    host._set_tab_dirty(original, True)
    host.new_tab()
    assert bridge.open_document_at(str(tmp_path / "unused" / ".." / path.name))
    assert host._tabs.count() == 3
    assert host._tabs.currentWidget() is original
    assert original.document().layer_count == 2 and host._tab_dirty[original]


@pytest.mark.parametrize("all_tabs", [False, True])
def test_save_cannot_overwrite_later_dirty_tab(host, tmp_path, monkeypatch, all_tabs):
    path = tmp_path / "work.imervue"
    path.write_bytes(b"existing")
    first, second = host.canvas(), host.new_tab()
    state = document_status(second)
    state.saved_path, state.saved_format = str(path), "imervue"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(path), ""))
    bridge = host._file_menu_bridge
    assert not (bridge.save_all_documents() if all_tabs else bridge.save_document(first))
    assert path.read_bytes() == b"existing"
    assert host._tab_dirty[first] and host._tab_dirty[second] and host.toasts


@pytest.mark.parametrize("choice", ["cancel", "copy", "native"])
def test_masked_psd_save_offers_lossless_document(host, tmp_path, monkeypatch, choice):
    from Imervue.multi_language.language_wrapper import language_wrapper
    from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict as lang

    monkeypatch.setattr(language_wrapper, "language_word_dict", lang)
    canvas = host.canvas()
    canvas.document().add_layer_mask(0, fill=0)
    state = document_status(canvas)
    original = str(tmp_path / "original.imervue")
    state.saved_path, state.saved_format = original, "imervue"
    psd, native = tmp_path / "work.psd", tmp_path / "work.imervue"
    prompts = []
    roles = {"cancel": QMessageBox.ButtonRole.RejectRole, "copy": QMessageBox.ButtonRole.ActionRole,
             "native": QMessageBox.ButtonRole.AcceptRole}

    def choose(box):
        prompts.append(box.text())
        buttons = {box.buttonRole(b): b for b in box.buttons()}
        assert buttons[roles["copy"]].text() == lang["paint_psd_export_copy"]
        assert box.defaultButton() is buttons[roles["native"]]
        assert box.defaultButton().text() == lang["paint_file_save_document_as"]
        buttons[roles[choice]].click()
        return box.result()

    monkeypatch.setattr(QMessageBox, "exec", choose)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (
        str(psd if "*.psd" in args[-1] else native), ""))
    host._file_menu_bridge.save_psd()
    assert prompts == [lang["paint_psd_loss_warning"]] and ".imervue" in prompts[0]
    assert host._tab_dirty[canvas] == (choice != "native")
    assert state.saved_path == (str(native) if choice == "native" else original)
    assert psd.exists() == (choice == "copy")
    assert native.exists() == (choice == "native")
    if choice == "native":
        assert np.all(document_io.load_document(native).layer_at(0).mask == 0)


def test_welcome_open_shows_images_and_documents_by_default(host, monkeypatch):
    from Imervue.paint.workspace_shortcuts import ShortcutMixin

    picked = []

    def pick(_parent, _title, _directory, filters, selected):
        picked.append(selected)
        patterns = filters.split(";;")[0]
        assert selected == patterns
        assert "(*.png *.jpg *.jpeg " in selected
        for suffix in ("png", "jpg", "jpeg", "webp", "bmp", "tiff", "psd", "imervue"):
            assert f"*.{suffix}" in patterns
        return "", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", pick)
    host._dismiss_welcome_hint = lambda: pytest.fail("Cancel should leave the welcome panel open")
    ShortcutMixin._welcome_open_file(host)
    assert len(picked) == 1
    assert host._tabs.count() == 1


@pytest.mark.parametrize("suffix", ["png", "JPG", "jpeg", "webp", "bmp", "tiff"])
def test_open_raster_preserves_edits_and_source(host, monkeypatch, tmp_path, suffix):
    from PIL import Image
    from Imervue.paint import recent_files

    path = tmp_path / f"photo.{suffix}"
    Image.new("RGBA" if suffix == "png" else "RGB", (7, 5), (20, 40, 60, 80)).save(path)
    previous = host.canvas()
    opened = []
    monkeypatch.setattr(recent_files, "add", opened.append)
    assert host._file_menu_bridge.open_document_at(str(path))
    canvas = host.canvas()
    assert canvas is not previous and host._tabs.count() == 2
    assert host._tab_dirty[previous] and not host._tab_dirty[canvas]
    state = document_status(canvas)
    assert state.source == str(path) and not state.saved_path
    assert opened == [str(path)]
    pixels = canvas.document().layer_at(0).image
    assert pixels.shape == (5, 7, 4)
    assert canvas.fitted_shape == (5, 7)
    if suffix == "png":
        assert tuple(pixels[0, 0]) == (20, 40, 60, 80)
    canvas.document().add_layer(name="Overlay")
    assert canvas.document().layer_count == 2


def test_bad_raster_warns_without_replacing_document(host, tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"broken")
    previous = host.canvas()
    assert not host._file_menu_bridge.open_document_at(str(path))
    assert host.canvas() is previous and host._tabs.count() == 1
    assert host._tab_dirty[previous] and host.toasts


@pytest.mark.parametrize("success", [True, False])
def test_open_document_uses_layered_psd_reader(host, monkeypatch, success):
    bridge = host._file_menu_bridge
    monkeypatch.setattr(bridge, "open_psd_at", lambda path: success and path == "layers.PSD")
    assert bridge.open_document_at("layers.PSD") is success


def test_open_edit_export_and_drop_keep_original_and_each_tab(host, tmp_path, monkeypatch):
    from PIL import Image
    from Imervue.paint.workspace_drop import FileDropMixin

    source = tmp_path / "source.jpg"
    output = tmp_path / "result.png"
    Image.new("RGB", (4, 3), "white").save(source)
    original = source.read_bytes()
    bridge = host._file_menu_bridge
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(source), ""))
    monkeypatch.setattr(bridge, "_pick_save_file", lambda **_: str(output))
    assert bridge.open_document()
    first = host.canvas()
    first.document().layer_at(0).image[0, 0] = (12, 34, 56, 255)
    bridge.export_active_image()
    assert source.read_bytes() == original
    FileDropMixin._open_dropped_path(host, str(output))
    assert host._tabs.count() == 3 and host.canvas() is not first
    assert tuple(host.canvas().document().layer_at(0).image[0, 0]) == (12, 34, 56, 255)


@pytest.mark.parametrize(("selected", "suffix", "fmt"), [
    ("PNG (*.png)", ".png", "PNG"),
    ("JPEG (*.jpg *.jpeg)", ".jpg", "JPEG"),
    ("WebP (*.webp)", ".webp", "WEBP"),
    ("TIFF (*.tif *.tiff)", ".tif", "TIFF"),
    ("BMP (*.bmp)", ".bmp", "BMP"),
    ("Photoshop (*.psd)", ".psd", "PSD"),
])
def test_save_as_respects_selected_format_and_reuses_target(host, tmp_path, monkeypatch,
                                                           selected, suffix, fmt):
    from PIL import Image

    def pick(_parent, _title, name, filters):
        assert selected in filters.split(";;")
        assert "*.imervue" in filters and "*.jpg" in filters and "*.png" in filters
        assert not name.endswith(".imervue")
        return str(tmp_path / "art"), selected

    bridge = host._file_menu_bridge
    monkeypatch.setattr(QFileDialog, "getSaveFileName", pick)
    assert bridge.save_document_as()
    target = tmp_path / ("art" + suffix)
    with Image.open(target) as image:
        assert image.format == fmt and image.size == (4, 3)
        if fmt in ("PNG", "TIFF", "WEBP"):
            assert image.convert("RGBA").getpixel((0, 0))[3] == 31
    assert document_status(host.canvas()).saved_path == str(target)
    assert not host._tab_dirty[host.canvas()]
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: pytest.fail("picked twice"))
    host.canvas().document().load_image(np.full((4, 6, 4), 255, dtype=np.uint8))
    assert bridge.save_document()
    with Image.open(target) as image:
        assert image.size == (6, 4)


def test_flat_copy_preserves_layered_edits_and_native_target(host, tmp_path, monkeypatch):
    from PIL import Image

    canvas = host.canvas()
    doc = canvas.document()
    doc.add_layer(name="Overlay")
    doc.layer_at(1).image[0, 0] = (60, 70, 80, 255)
    state = document_status(canvas)
    state.saved_path, state.saved_format = str(tmp_path / "layers.imervue"), "imervue"
    target = tmp_path / "preview.PNG"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(target), ""))
    assert host._file_menu_bridge.save_document_as()
    assert state.exported_path == str(target)
    assert state.saved_path == str(tmp_path / "layers.imervue")
    assert host._tab_dirty[canvas] and doc.layer_count == 2
    with Image.open(target) as image:
        assert image.getpixel((0, 0)) == (60, 70, 80, 255)


def test_new_layer_does_not_automatically_overwrite_flat_file(host, tmp_path, monkeypatch):
    target = tmp_path / "art.jpeg"
    bridge = host._file_menu_bridge
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(target), ""))
    assert bridge.save_document()
    original = target.read_bytes()
    canvas = host.canvas()
    canvas.document().add_layer(name="New")
    host._set_tab_dirty(canvas, True)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: ("", ""))
    assert not bridge.save_document()
    assert host._tab_dirty[canvas] and target.read_bytes() == original


@pytest.mark.parametrize(("command", "suffix"), [
    ("save_psd", ".psd"), ("export_active_image", ".png"),
])
def test_copy_commands_cannot_overwrite_another_tabs_file(host, tmp_path, monkeypatch,
                                                         command, suffix):
    path = tmp_path / ("other" + suffix)
    path.write_bytes(b"another tab owns this file")
    document_status(host.canvas()).saved_path = str(path)
    current = host.new_tab()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(path), ""))
    getattr(host._file_menu_bridge, command)()
    assert path.read_bytes() == b"another tab owns this file"
    assert host._tab_dirty[current] and host.toasts
    assert not document_status(current).saved_path
    assert not document_status(current).exported_path


@pytest.mark.parametrize(("command", "suffix", "selected"), [
    ("save_document_as", ".imervue", ""),
    ("save_document_as", ".jpg", "JPEG (*.jpg *.jpeg)"),
    ("save_psd", ".psd", "Photoshop (*.psd)"),
    ("export_active_image", ".webp", "WebP (*.webp)"),
])
def test_suffix_added_after_dialog_requires_replace_confirmation(
        host, tmp_path, monkeypatch, command, suffix, selected):
    picked = tmp_path / "existing"
    final = picked.with_suffix(suffix)
    final.write_bytes(b"previous")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(picked), selected))
    prompts = []

    def refuse(_parent, _title, message, *_):
        prompts.append(message)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", refuse)
    getattr(host._file_menu_bridge, command)()
    assert len(prompts) == 1 and final.name in prompts[0]
    assert final.read_bytes() == b"previous" and not picked.exists()
    assert host._tab_dirty[host.canvas()]


def test_another_tab_keeps_its_source_protected_after_saving_as(host, tmp_path):
    state = document_status(host.canvas())
    state.source = str(tmp_path / "photo.png")
    state.saved_path = str(tmp_path / "layers.imervue")
    other = host.new_tab()
    assert not host._file_menu_bridge._documents.can_write(other, state.source)
    assert not host._file_menu_bridge._documents.can_write(other, state.saved_path)


def test_psd_tabs_named_and_fitted_with_safe_suffix(host, tmp_path, monkeypatch):
    from Imervue.paint.psd_io import save_psd

    source = tmp_path / "initial.psd"
    save_psd(host.canvas().document(), source)
    host._layer_dock = SimpleNamespace(set_document=lambda _: None)
    bridge = host._file_menu_bridge
    assert bridge.open_psd_at(str(source))
    assert host._tabs.tabText(1) == source.name
    assert host.canvas().fitted_shape == (3, 4)
    assert not host._tab_dirty[host.canvas()]
    output = tmp_path / "new.jpg"
    output.write_bytes(b"original")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(output), ""))
    bridge.save_psd()
    assert output.read_bytes() == b"original"
    assert host._tabs.tabText(1) == "new.jpg.psd"
    assert (tmp_path / "new.jpg.psd").read_bytes().startswith(b"8BPS")
    edited = host.canvas()
    edited.document().add_layer(name="Unsaved")
    host._set_tab_dirty(edited, True)
    host.new_tab()
    assert bridge.open_psd_at(str(tmp_path / "new.jpg.psd"))
    assert host._tabs.count() == 3 and host._tabs.currentWidget() is edited
    assert host._tab_dirty[edited] and edited.document().layer_count == 2


# --- where Save As starts --------------------------------------------------------------

def test_save_as_starts_beside_the_source_photo(tmp_path):
    from types import SimpleNamespace

    from Imervue.paint.document_files import suggested_save_path
    photo = tmp_path / "trip" / "beach.jpg"
    photo.parent.mkdir()
    photo.write_bytes(b"x")
    state = SimpleNamespace(saved_path="", source=str(photo))
    assert suggested_save_path(state, "beach.jpg") == str(photo.parent / "beach_edit")


def test_save_as_returns_to_the_last_save(tmp_path):
    from types import SimpleNamespace

    from Imervue.paint.document_files import suggested_save_path
    state = SimpleNamespace(saved_path=str(tmp_path / "out" / "art.imervue"), source="ignored")
    assert suggested_save_path(state, "art") == str(tmp_path / "out" / "art")


def test_save_as_falls_back_to_the_tab_name(tmp_path):
    from types import SimpleNamespace

    from Imervue.paint.document_files import suggested_save_path
    gone = SimpleNamespace(saved_path="", source=str(tmp_path / "missing" / "a.png"))
    assert suggested_save_path(gone, "a.png") == "a"
    assert suggested_save_path(SimpleNamespace(saved_path="", source=""), "Untitled") == "Untitled"
