"""Tests for Paint's Edit > Cut / Copy / Paste on the (in-process) clipboard."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage

from Imervue.paint import edit_clipboard
from Imervue.paint import tool_state as ts
from Imervue.paint.edit_menu import CLIPBOARD_ACTIONS
from Imervue.paint.paint_workspace import PaintWorkspace
from Imervue.user_settings.user_setting_dict import user_setting_dict

from _qt_skip import pytestmark  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _clean_state():
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()
    yield
    user_setting_dict.pop("paint_state", None)
    ts.reset_tool_state()


@pytest.fixture
def workspace(qapp, fake_clipboard):
    ws = PaintWorkspace()
    document = ws.canvas().document()
    image = np.zeros((20, 30, 4), dtype=np.uint8)
    image[2:6, 3:9] = (200, 10, 20, 255)
    document.load_image(image)
    yield ws
    ws.deleteLater()


def _select(ws, y0, y1, x0, x1):
    mask = np.zeros(ws.canvas().document().shape, dtype=bool)
    mask[y0:y1, x0:x1] = True
    ws.canvas().document().set_selection(mask)


def test_copy_puts_the_selected_pixels_on_the_clipboard(workspace, fake_clipboard):
    _select(workspace, 2, 6, 3, 9)
    assert edit_clipboard.copy_selection(workspace) is True
    image = fake_clipboard.image()
    assert (image.width(), image.height()) == (6, 4)
    assert edit_clipboard.clipboard_pixels()[0, 0].tolist() == [200, 10, 20, 255]


def test_cut_clears_the_pixels_as_one_undo_step(workspace):
    _select(workspace, 2, 6, 3, 9)
    depth = len(workspace._undo_stack._undo)  # noqa: SLF001
    assert edit_clipboard.cut_selection(workspace) is True
    layer = workspace.canvas().document().active_layer()
    assert not layer.image[2:6, 3:9, 3].any()
    assert len(workspace._undo_stack._undo) == depth + 1  # noqa: SLF001


def test_paste_adds_a_selected_layer_where_the_copy_came_from(workspace):
    _select(workspace, 2, 6, 3, 9)
    edit_clipboard.copy_selection(workspace)
    document = workspace.canvas().document()
    layers_before = len(document.layers())
    assert edit_clipboard.paste_as_layer(workspace) is True
    assert len(document.layers()) == layers_before + 1
    pasted = document.active_layer().image
    assert pasted[2, 3].tolist() == [200, 10, 20, 255] and pasted[0, 0, 3] == 0
    selection = document.selection()
    assert selection[2:6, 3:9].all() and not selection[0, 0]


def test_paste_of_an_outside_image_lands_in_the_middle(workspace, fake_clipboard):
    image = QImage(4, 2, QImage.Format.Format_RGBA8888)
    image.fill(0xFF00FF00)
    fake_clipboard.setImage(image)
    assert edit_clipboard.paste_as_layer(workspace) is True
    pasted = workspace.canvas().document().active_layer().image
    assert pasted[10, 15, 3] == 255 and pasted[0, 0, 3] == 0


def test_nothing_to_copy_or_paste_does_nothing(workspace, fake_clipboard):
    _select(workspace, 0, 0, 0, 0)                      # an empty selection
    assert edit_clipboard.copy_selection(workspace) is False
    assert edit_clipboard.cut_selection(workspace) is False
    fake_clipboard.clear()
    assert edit_clipboard.clipboard_pixels() is None
    assert edit_clipboard.paste_as_layer(workspace) is False


def test_select_all_and_deselect(workspace):
    edit_clipboard.select_all(workspace)
    assert workspace.canvas().document().selection().all()
    edit_clipboard.deselect(workspace)
    assert workspace.canvas().document().selection() is None


def test_the_edit_menu_carries_each_verb_on_its_key(workspace):
    from PySide6.QtGui import QAction
    by_id = {a.objectName(): a for a in workspace.findChildren(QAction)}
    keys = {action_id: by_id[action_id].shortcut().toString()
            for _text, _english, action_id, _func in CLIPBOARD_ACTIONS}
    assert keys == {"paint.edit.cut": "Ctrl+X", "paint.edit.copy": "Ctrl+C",
                    "paint.edit.paste": "Ctrl+V", "paint.edit.select_all": "Ctrl+A",
                    "paint.edit.deselect": "Ctrl+D"}
