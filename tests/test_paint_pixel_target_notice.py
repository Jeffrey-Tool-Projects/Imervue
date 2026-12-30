"""Menu actions on a layer that keeps no pixels, and the messages about it."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from Imervue.paint import edit_clipboard, pixel_target_notice
from Imervue.paint.adjustments import Adjustment
from Imervue.paint.animation_timeline import AnimationTimeline
from Imervue.paint.bezier_path import BezierPath, PathNode
from Imervue.paint.document import PaintDocument
from Imervue.paint.edit_menu import commit_stroke_selection
from Imervue.paint.filter_menu import _run_filter
from Imervue.paint.layer_menu import _LayerMenuBridge
from Imervue.paint.pen_commit import commit_pen_path
from Imervue.paint.pixel_target_notice import layer_to_change, rasterise, tell_placed, tell_refused
from Imervue.paint.settings_menu import _SettingsMenuBridge
from Imervue.paint.text_layer import TextLayerData, add_text_layer
from Imervue.paint.text_render import TextRenderOptions
from Imervue.paint.vector_layer import VectorStroke
from Imervue.paint.workspace_content import ContentOpsMixin
from tests._toast_spy import ToastSpy

SIZE = 48
PIXELLESS = ("vector", "adjustment")


@pytest.fixture(autouse=True)
def _qt(qapp):
    """Qt has to be up to draw the letters of a text layer."""


class _Workspace(ContentOpsMixin):
    """The parts of the Paint workspace that the menu actions touch, without a window."""

    def __init__(self, kind: str):
        self.document = PaintDocument()
        self.document.load_image(np.full((SIZE, SIZE, 4), 255, dtype=np.uint8))
        if kind == "adjustment":
            self.document.add_adjustment_layer(
                Adjustment(kind="brightness_contrast", params={}))
        elif kind == "vector":
            self.document.add_vector_layer().vector_data.add(VectorStroke(
                points=((8.0, 8.0), (40.0, 8.0), (40.0, 40.0), (8.0, 40.0), (8.0, 8.0)),
                width=4.0))
        elif kind == "text":
            add_text_layer(self.document, TextLayerData(
                TextRenderOptions(text="Hi", size=24), x=8, y=8))
        self.document.composite()
        self.start = self.document.active_layer()
        self.toast = ToastSpy()
        self.commits: list[str] = []
        self._state = SimpleNamespace(
            foreground=(200, 20, 20), pen_smooth=False,
            brush=SimpleNamespace(size=6, opacity=1.0, density=1.0, hardness=1.0,
                                  blend_mode="normal", taper_start=0, taper_end=0))
        self._canvas = SimpleNamespace(document=lambda: self.document, update=lambda: None)
        self._animation_dock = SimpleNamespace(timeline=AnimationTimeline)

    def canvas(self):
        return self._canvas

    def state(self):
        return self._state

    def _on_dispatcher_commit(self, label: str = "") -> None:
        self.commits.append(label)

    def redraw(self) -> np.ndarray:
        self.document.invalidate_composite()
        return self.document.composite().copy()


def _select(workspace) -> None:
    mask = np.zeros((SIZE, SIZE), dtype=bool)
    mask[14:30, 14:30] = True
    workspace.document.set_selection(mask)


def _stroke_the_selection(workspace) -> None:
    _select(workspace)
    commit_stroke_selection(workspace, {"width": 3, "placement": "center"})


def _load_a_frame(workspace) -> None:
    frame = np.zeros((SIZE, SIZE, 4), dtype=np.uint8)
    frame[20:28, 20:28] = (10, 200, 10, 255)
    workspace.document.animation.add_frame(frame)
    workspace._animation_dock = SimpleNamespace(  # noqa: SLF001
        timeline=lambda: workspace.document.animation)
    workspace._on_animation_frame_selected(0)  # noqa: SLF001


def _fill_the_regions(workspace) -> None:
    line_art = workspace.document.layer_at(0)
    line_art.image[12:36, 12:36, :3] = 0
    line_art.image[16:32, 16:32, :3] = 255
    workspace.document.set_reference_layer_index(0)
    workspace._auto_fill_closed_regions()  # noqa: SLF001


def _pen(workspace) -> None:
    workspace._bezier_pen_path = BezierPath(  # noqa: SLF001
        nodes=[PathNode(anchor=(6.0, 24.0)), PathNode(anchor=(42.0, 24.0))])
    commit_pen_path(workspace)


DRAWING = {
    "stroke selection": _stroke_the_selection,
    "animation frame": _load_a_frame,
    "auto fill": _fill_the_regions,
    "pen": _pen,
}


@pytest.mark.parametrize(("action", "kind"), [
    (action, kind) for action in DRAWING for kind in PIXELLESS
    if (action, kind) != ("pen", "vector")])      # the Pen's own layer: see the next test
def test_a_menu_drawing_lands_on_a_new_layer(action, kind):
    workspace = _Workspace(kind)
    DRAWING[action](workspace)
    layer = workspace.document.active_layer()
    assert layer is not workspace.start
    assert layer.image.any()
    shown = workspace.redraw()
    layer.visible = False
    assert not np.array_equal(workspace.redraw(), shown)
    if kind == "adjustment":
        assert not workspace.start.image.any()
    assert [level for level, _ in workspace.toast.calls] == ["info"]
    assert layer.name in workspace.toast.calls[0][1]


def test_the_pen_still_draws_on_a_vector_layer():
    workspace = _Workspace("vector")
    before = workspace.redraw()
    _pen(workspace)
    assert workspace.document.active_layer() is workspace.start
    assert len(workspace.start.vector_data.strokes) == 2
    assert not np.array_equal(workspace.redraw(), before)
    assert workspace.toast.calls == []


@pytest.mark.parametrize("action", DRAWING)
def test_a_menu_drawing_on_a_text_layer_survives_editing_the_text(action):
    """Edit Text… draws the words again from scratch, so the layer stops offering it."""
    workspace = _Workspace("text")
    DRAWING[action](workspace)
    assert workspace.document.active_layer() is workspace.start
    assert workspace.start.text_data is None
    assert workspace.toast.calls == []


def _invert(workspace, monkeypatch) -> None:
    monkeypatch.setattr("Imervue.paint.filter_menu._ask_params", lambda *_args: {})
    spec = SimpleNamespace(key="invert", label_key="", label_fallback="Invert…",
                           apply_fn=lambda image, _params: _inverted(image))
    monkeypatch.setattr("Imervue.paint.filter_menu.apply_filter_to_layer",
                        lambda spec, params, image, _selection: spec.apply_fn(image, params))
    _run_filter(workspace, spec)


def _inverted(image: np.ndarray) -> np.ndarray:
    out = image.copy()
    out[..., :3] = 255 - out[..., :3]
    return out


def _cut(workspace, _monkeypatch) -> None:
    edit_clipboard.cut_selection(workspace)


def _liquify(workspace, monkeypatch) -> None:
    class _Dialog:
        def __init__(self, image, parent=None):
            self._image = _inverted(image)

        def exec(self):
            from PySide6.QtWidgets import QDialog
            return QDialog.DialogCode.Accepted

        def working_image(self):
            return self._image

    monkeypatch.setattr("Imervue.paint.liquify_dialog.LiquifyDialog", _Dialog)
    _SettingsMenuBridge(workspace).open_liquify()


def _apply_mask(workspace, _monkeypatch) -> None:
    workspace.start.mask = np.zeros((SIZE, SIZE), dtype=np.uint8)
    _LayerMenuBridge(workspace).apply_mask()


CHANGING = {"filter": _invert, "cut": _cut, "liquify": _liquify, "apply mask": _apply_mask}


@pytest.mark.parametrize("action", CHANGING)
@pytest.mark.parametrize("kind", PIXELLESS)
def test_a_menu_action_that_reworks_pixels_says_why_not(
        action, kind, monkeypatch, fake_clipboard):
    workspace = _Workspace(kind)
    before = workspace.start.image.copy()
    CHANGING[action](workspace, monkeypatch)
    assert np.array_equal(workspace.start.image, before)
    assert workspace.commits == []
    assert [level for level, _ in workspace.toast.calls] == ["warning"]
    assert "…" not in workspace.toast.calls[0][1]
    assert (workspace.toast.actions[0] is not None) == (kind == "vector")
    if action == "apply mask":
        assert workspace.start.mask is not None


@pytest.mark.parametrize("action", CHANGING)
def test_a_menu_action_on_a_text_layer_survives_editing_the_text(
        action, monkeypatch, fake_clipboard):
    workspace = _Workspace("text")
    before = workspace.start.image.copy()
    CHANGING[action](workspace, monkeypatch)
    assert not np.array_equal(workspace.start.image, before)
    assert workspace.start.text_data is None
    assert workspace.toast.calls == []


def test_apply_mask_without_a_mask_stays_quiet():
    workspace = _Workspace("vector")
    _LayerMenuBridge(workspace).apply_mask()
    assert workspace.toast.calls == []


@pytest.mark.parametrize("kind", PIXELLESS)
def test_quick_mask_is_not_entered_where_its_overlay_would_be_lost(kind):
    workspace = _Workspace(kind)
    assert workspace.enter_quick_mask() is False
    assert not workspace.is_quick_mask_active()
    assert [level for level, _ in workspace.toast.calls] == ["warning"]


def test_quick_mask_still_works_on_an_ordinary_layer():
    workspace = _Workspace("raster")
    assert workspace.enter_quick_mask()
    assert workspace.exit_quick_mask()
    assert workspace.toast.calls == []


def test_the_message_offers_to_make_the_vector_layer_ordinary():
    workspace = _Workspace("vector")
    shown = workspace.redraw()
    tell_refused(workspace, "Eraser", "vector")
    label, make_ordinary = workspace.toast.actions[0]
    make_ordinary()
    assert workspace.start.vector_data is None
    assert np.array_equal(workspace.redraw(), shown)
    assert workspace.commits == [label]
    assert layer_to_change(workspace, "Eraser") is workspace.start


def test_the_offer_does_nothing_once_the_layer_is_gone():
    workspace = _Workspace("vector")
    workspace.document.remove_active_layer()
    assert rasterise(workspace, workspace.start) is False
    assert workspace.commits == []


def test_messages_replace_each_other():
    class _Card:
        dismissed = False

        def dismiss(self):
            self.dismissed = True

    cards = []

    def show(*_args, **_kwargs):
        cards.append(_Card())
        return cards[-1]

    workspace = _Workspace("vector")
    workspace.toast = SimpleNamespace(
        info=show, warning=show,
        visible_cards=lambda: [card for card in cards if not card.dismissed])
    tell_refused(workspace, "Eraser", "vector")
    tell_refused(workspace, "Eraser", "vector")
    tell_placed(workspace, workspace.start, "vector")
    assert [card.dismissed for card in cards] == [True, True, False]


def test_a_host_without_messages_is_no_trouble():
    workspace = SimpleNamespace(canvas=_Workspace("adjustment").canvas)
    assert layer_to_change(workspace, "Blur") is None
    tell_placed(workspace, SimpleNamespace(name="Layer 1"), "vector")


@pytest.mark.parametrize("module_name", [
    *(f"Imervue.multi_language.{language}" for language in (
        "english", "chinese", "traditional_chinese", "japanese", "korean")),
    "spanish_translation.spanish"])
def test_every_language_has_the_messages(module_name):
    import importlib
    module = importlib.import_module(module_name)
    words = next(value for name, value in vars(module).items() if name.endswith("word_dict"))
    for kind in PIXELLESS:
        assert "{name}" in words[f"paint_pixels_placed_{kind}"]
        assert "{action}" in words[f"paint_pixels_refused_{kind}"]
    assert words["paint_pixels_rasterise"]
    assert set(pixel_target_notice._PLACED) == set(PIXELLESS)  # noqa: SLF001
