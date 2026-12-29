"""Tests for the central image load issue panel."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import (
    QCoreApplication, QEvent, QItemSelection, QItemSelectionModel, QPersistentModelIndex, Qt,
)
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QPushButton, QWidget
from shiboken6 import isValid

from Imervue.gui import image_issue_panel
from Imervue.gui.image_issue_panel import ImageIssuePanel
from Imervue.system import file_manager


class _FakeModel:
    def __init__(self, images=None):
        self.images = list(images or [])

    def set_images(self, paths):
        self.images = list(paths)


def _make_ui(images=None):
    ui = QWidget()
    ui.viewer = SimpleNamespace(
        model=_FakeModel(images),
        _unfiltered_images=list(images or []),
        tile_errors={},
        offline_paths=set(),
        _load_generation=0,
    )
    ui.filter_calls = []
    ui._apply_image_filter = lambda: ui.filter_calls.append(True)
    ui.replacements = []

    def apply(mapping):
        ui.replacements.append(mapping)
        return True

    ui._apply_missing_replacements = apply
    return ui


@pytest.fixture
def panel(qapp):
    ui = _make_ui()
    try:
        yield ImageIssuePanel(ui)
    finally:
        ui.deleteLater()


def _paths(panel):
    return [panel._list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(panel._list.count())]


def _add_issues(panel, paths):
    for path in paths:
        panel.add_issue(path, "offline")


def _button(panel, key, fallback):
    label = image_issue_panel.language_wrapper.language_word_dict.get(key, fallback)
    return next(button for button in panel.findChildren(QPushButton) if button.text() == label)


def test_issue_burst_inserts_each_path_once_and_only_repaints_changed_errors(panel):
    model = panel._list.model()
    inserted = []
    model.rowsInserted.connect(lambda _, start, end: inserted.append(end - start + 1))
    resets = QSignalSpy(model.modelReset)
    paths = [f"photo-{i:03}.jpg" for i in range(64)]
    _add_issues(panel, reversed(paths))
    assert _paths(panel) == paths
    assert sum(inserted) == len(paths)

    item = panel._list.item(17)
    changes = QSignalSpy(model.dataChanged)
    shown = []
    panel._ui._image_issue_dock = SimpleNamespace(show=lambda: shown.append(True))
    panel.add_issue(paths[17], "offline")
    assert changes.count() == 0 and shown == [True]
    panel.add_issue(paths[17], "")
    assert changes.count() == 1 and shown == [True, True]
    assert panel._list.item(17) is item and item.text() == f"{paths[17]} - Load failed"
    assert item.toolTip() == item.data(Qt.ItemDataRole.UserRole) == paths[17]
    assert resets.count() == 0 and sum(inserted) == len(paths)


def test_equal_filenames_follow_arrival_order_across_updates_and_reinsertion(panel):
    first, second, third = "/z/Pic.PNG", "/a/pic.png", "/b/PIC.png"
    _add_issues(panel, (first, second, "apple.png", third))
    panel._list.setCurrentRow(2)
    current = QPersistentModelIndex(panel._list.currentIndex())
    panel.add_issue(second, "new error")
    assert _paths(panel) == ["apple.png", first, second, third]
    panel.clear_issue(first)
    panel.add_issue(first, "back")
    assert _paths(panel) == ["apple.png", second, third, first]
    assert current == panel._list.currentIndex() and current.row() == 1
    assert panel.selected_paths() == [second]


def test_an_error_between_press_and_click_keeps_the_remove_targets(panel, monkeypatch):
    paths = ["alpha.png", "beta.png", "gamma.png"]
    _add_issues(panel, paths)
    view = panel._list
    view.setCurrentRow(2)
    view.item(0).setSelected(True)
    current = QPersistentModelIndex(view.currentIndex())
    selected = panel.selected_paths()
    changes = []
    view.itemSelectionChanged.connect(lambda: changes.append(panel.selected_paths()))
    removed = []
    monkeypatch.setattr(image_issue_panel, "remove_from_view",
                        lambda _, selection, __: removed.append(selection))
    button = _button(panel, "image_issues_remove", "Remove")
    button.pressed.connect(lambda: panel.add_issue("earlier.png", "new"))
    button.click()
    assert removed == [{paths[0], paths[2]}]
    assert current == view.currentIndex() and current.row() == 3
    assert panel.selected_paths() == selected
    assert all(selection == selected for selection in changes)


def test_an_insert_inside_a_selected_range_keeps_the_reveal_target(panel, monkeypatch):
    revealed = []
    monkeypatch.setattr(image_issue_panel, "reveal_or_warn", revealed.append)
    paths = ["a.jpg", "c.jpg", "e.jpg"]
    _add_issues(panel, paths)
    panel._list.selectAll()
    panel.add_issue("b.jpg", "new")
    panel.reveal_selected()
    assert panel.selected_paths() == paths
    assert revealed == [paths[0]]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("change", ["insert", "resolve"])
def test_disjoint_ranges_keep_the_first_visible_target(panel, monkeypatch, reverse, change):
    paths = [f"{i:02}.jpg" for i in range(0, 14, 2)]
    _add_issues(panel, paths)
    model = panel._list.model()
    selection = QItemSelection()
    ranges = [(0, 3), (5, 6)]
    for first, last in reversed(ranges) if reverse else ranges:
        selection.select(model.index(first, 0), model.index(last, 0))
    panel._list.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.Select)
    expected = paths[:4] + paths[5:]
    before = panel.selected_paths()

    revealed = []
    monkeypatch.setattr(image_issue_panel, "reveal_or_warn", revealed.append)
    button = _button(panel, "image_issues_reveal", "Reveal")
    if change == "insert":
        button.pressed.connect(lambda: panel.add_issue("01.jpg", "new"))
    else:
        button.pressed.connect(lambda: panel.clear_issue(paths[1]))
    button.click()
    assert revealed == [paths[0]]
    assert before == expected
    if change == "resolve":
        expected.remove(paths[1])
    assert panel.selected_paths() == expected

    monkeypatch.setattr(image_issue_panel.QFileDialog, "getOpenFileName",
                        lambda *_: ("replacement.jpg", ""))
    _button(panel, "missing_relocate", "Relocate Missing File...").click()
    assert panel._ui.replacements == [{paths[0]: "replacement.jpg"}]


@pytest.mark.parametrize("clear_current", [False, True])
def test_batch_clear_only_deselects_resolved_paths(panel, clear_current):
    paths = [f"{i}.jpg" for i in range(8)]
    _add_issues(panel, paths)
    view = panel._list
    view.setCurrentRow(5)
    view.item(2).setSelected(True)
    view.item(6).setSelected(True)
    current = QPersistentModelIndex(view.currentIndex())
    before = set(panel.selected_paths())
    selections = []
    view.itemSelectionChanged.connect(lambda: selections.append(set(panel.selected_paths())))
    removals = QSignalSpy(view.model().rowsRemoved)
    resets = QSignalSpy(view.model().modelReset)
    resolved = [paths[6], paths[0], "absent", paths[6], paths[3]]
    if clear_current:
        resolved.append(paths[5])
    panel.clear_issues(iter(resolved))
    kept = before.difference(resolved)
    assert _paths(panel) == [p for p in paths if p not in resolved]
    assert set(panel.selected_paths()) == kept
    assert all(kept <= selected <= before for selected in selections)
    assert removals.count() == 3  # Rows 5 and 6 can leave together.
    if clear_current:
        assert not current.isValid() and view.currentItem() is None
    else:
        assert current == view.currentIndex() and current.row() == 3

    panel.clear_issues(panel._issues)
    assert panel.issue_count() == view.count() == 0
    assert removals.count() == 4 and resets.count() == 0
    assert not panel.selected_paths()
    panel.add_issue(paths[3], "back")
    assert _paths(panel) == [paths[3]] and not panel.selected_paths()


def test_clearing_the_only_selected_row_does_not_select_its_neighbour(panel):
    _add_issues(panel, ["a.jpg", "b.jpg", "c.jpg"])
    panel._list.setCurrentRow(1)
    panel.clear_issue("b.jpg")
    assert panel._list.currentItem() is None
    assert not panel.selected_paths()


@pytest.mark.parametrize("row", [0, 38, 55])
def test_updates_above_scrolled_rows_keep_the_same_photo_visible(panel, pump_until, row):
    view = panel._list
    paths = [f"pic-{i:03}.png" for i in range(60)]
    _add_issues(panel, paths)
    panel._ui.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    panel.resize(520, 240)
    panel._ui.show()
    bar = view.verticalScrollBar()
    assert pump_until(lambda: bar.maximum() > 30)
    view.setCurrentRow(row)
    view.scrollToItem(view.currentItem(), view.ScrollHint.PositionAtCenter)
    item = view.currentItem()
    y = view.visualItemRect(item).top()
    early = [f"early-{i}.jpg" for i in range(20)]
    _add_issues(panel, early)
    assert view.currentItem() is item
    assert pump_until(lambda: view.visualItemRect(item).top() == y)
    panel.clear_issues(early[:15])
    assert pump_until(lambda: view.visualItemRect(item).top() == y)
    assert panel.selected_paths() == [paths[row]]

    # A manual scroll before the deferred layout takes precedence.
    panel.add_issue("above.png", "new")
    bar.setValue(1)
    assert pump_until(lambda: bar.value() == 1)


@pytest.mark.parametrize("during", ["chooser", "apply"])
def test_relocation_cannot_reuse_or_clear_a_reissued_error(panel, monkeypatch, during):
    path = "gone.jpg"
    panel.add_issue(path, "missing")
    panel._list.selectAll()

    def reissue():
        panel.clear_issue(path)
        panel.add_issue(path, "missing")

    def choose(*_):
        if during == "chooser":
            reissue()
        return "found.jpg", ""

    def apply(mapping):
        panel._ui.replacements.append(mapping)
        if during == "apply":
            reissue()
        return True

    monkeypatch.setattr(image_issue_panel.QFileDialog, "getOpenFileName", choose)
    panel._ui._apply_missing_replacements = apply
    panel.relocate_selected()
    assert panel._ui.replacements == ([] if during == "chooser" else [{path: "found.jpg"}])
    assert panel._issues == {path: "missing"}


def test_image_issue_panel_tracks_and_clears(qapp):
    ui = _make_ui()
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("bad.png", "decode failed")
        assert panel.issue_count() == 1
        assert panel._list.count() == 1
        assert panel._list.item(0).toolTip() == "bad.png"

        panel.clear_issue("bad.png")
        assert panel.issue_count() == 0
        assert panel._list.count() == 0
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_add_issue_ignores_empty_path_and_defaults_message(qapp):
    ui = _make_ui()
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("", "boom")
        assert panel.issue_count() == 0

        panel.add_issue("x.png", "")
        assert panel._issues["x.png"] == "Load failed"
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_add_issue_shows_dock_and_clear_unknown_is_noop(qapp):
    ui = _make_ui()
    shown = []
    ui._image_issue_dock = SimpleNamespace(show=lambda: shown.append(True))
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("a.png", "err")
        assert shown == [True]

        panel.clear_issue("unknown.png")
        assert panel.issue_count() == 1
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_issue_list_sorted_by_filename(qapp):
    ui = _make_ui()
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/zebra.png", "e1")
        panel.add_issue("/p/Apple.png", "e2")
        names = [panel._list.item(i).text() for i in range(panel._list.count())]
        assert names[0].startswith("Apple.png")
        assert names[1].startswith("zebra.png")
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_remove_selected_drops_paths_from_viewer_and_reapplies_filter(qapp):
    images = ["/p/a.png", "/p/b.png"]
    ui = _make_ui(images)
    ui.viewer.tile_errors["/p/a.png"] = "err"
    ui.viewer.offline_paths.add("/p/a.png")
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "err")
        panel._list.selectAll()
        panel.remove_selected()

        assert ui.viewer.model.images == ["/p/b.png"]
        assert ui.viewer._unfiltered_images == ["/p/b.png"]
        assert ui.viewer.tile_errors == {}
        assert ui.viewer.offline_paths == set()
        assert panel.issue_count() == 0
        assert ui.filter_calls == [True]
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_remove_selected_without_selection_is_noop(qapp):
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "err")
        panel.remove_selected()
        assert ui.viewer.model.images == ["/p/a.png"]
        assert panel.issue_count() == 1
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_reveal_selected_opens_the_first_selected_path(qapp, monkeypatch):
    revealed = []
    monkeypatch.setattr(image_issue_panel, "reveal_or_warn", revealed.append)
    ui = _make_ui(["/p/a.png", "/p/b.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "err")
        panel.add_issue("/p/b.png", "err")
        panel._list.item(0).setSelected(True)
        panel.reveal_selected()
        assert revealed == ["/p/a.png"]
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_reveal_selected_without_selection_is_noop(qapp, monkeypatch):
    revealed = []
    monkeypatch.setattr(image_issue_panel, "reveal_or_warn", revealed.append)
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "err")
        panel.reveal_selected()
        assert revealed == []
    finally:
        panel.deleteLater()
        ui.deleteLater()


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_reveal_selected_reaches_the_file_manager(qapp, monkeypatch, tmp_path, platform):
    """Regression: the panel called a file-tree helper that no longer exists."""
    launched = []
    monkeypatch.setattr(file_manager, "sys", SimpleNamespace(platform=platform))
    monkeypatch.setattr(file_manager.subprocess, "Popen", lambda command: launched.append(command))
    image = tmp_path / "a.png"
    image.write_bytes(b"x")
    ui = _make_ui([str(image)])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue(str(image), "err")
        panel._list.item(0).setSelected(True)
        panel.reveal_selected()
        expected = {
            "win32": f'explorer /select,"{image}"',
            "darwin": ["open", "-R", str(image)],
            "linux": ["xdg-open", str(image.parent)],
        }
        assert launched == [expected[platform]]
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_reveal_failure_is_logged_not_raised(qapp, monkeypatch, caplog):
    def refuse(_command):
        raise OSError("no file manager")
    monkeypatch.setattr(file_manager.subprocess, "Popen", refuse)
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "err")
        panel._list.item(0).setSelected(True)
        panel.reveal_selected()
        assert "Could not reveal" in caplog.text
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_relocate_selected_applies_replacement(qapp, monkeypatch):
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "missing")
        panel._list.selectAll()
        monkeypatch.setattr(
            "Imervue.gui.image_issue_panel.QFileDialog.getOpenFileName",
            staticmethod(lambda *a, **k: ("/q/a.png", "")),
        )
        panel.relocate_selected()

        assert ui.replacements == [{"/p/a.png": "/q/a.png"}]
        assert panel.issue_count() == 0
    finally:
        panel.deleteLater()
        ui.deleteLater()


def test_relocate_selected_cancelled_keeps_issue(qapp, monkeypatch):
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "missing")
        panel._list.selectAll()
        monkeypatch.setattr(
            "Imervue.gui.image_issue_panel.QFileDialog.getOpenFileName",
            staticmethod(lambda *a, **k: ("", "")),
        )
        panel.relocate_selected()

        assert ui.replacements == []
        assert panel.issue_count() == 1
    finally:
        panel.deleteLater()
        ui.deleteLater()


@pytest.mark.parametrize("available", [True, False])
def test_failed_or_unavailable_relink_keeps_the_selected_issue(qapp, monkeypatch, available):
    ui = _make_ui(["/p/a.png"])
    panel = ImageIssuePanel(ui)
    try:
        panel.add_issue("/p/a.png", "missing")
        panel._list.selectAll()
        if available:
            ui._apply_missing_replacements = lambda _mapping: False
        else:
            del ui._apply_missing_replacements
        monkeypatch.setattr(image_issue_panel.QFileDialog, "getOpenFileName",
                            lambda *_: ("/q/a.png", ""))
        panel.relocate_selected()

        assert panel.selected_paths() == ["/p/a.png"]
        assert panel.issue_count() == 1
    finally:
        panel.deleteLater()
        ui.deleteLater()


@pytest.mark.parametrize("change", ["window", "panel", "cleared", "replaced"])
def test_chooser_cannot_apply_to_a_closed_or_changed_issue(qapp, monkeypatch, change):
    path = "/p/a.png"
    ui = _make_ui([path])
    panel = ImageIssuePanel(ui)

    def choose(*_args):
        if change in ("window", "panel"):
            widget = ui if change == "window" else panel
            widget.deleteLater()
            QCoreApplication.sendPostedEvents(widget, QEvent.Type.DeferredDelete)
        else:
            panel.clear_issue(path)
            if change == "replaced":
                panel.add_issue(path, "failed to decode")
        return "/q/a.png", ""

    try:
        panel.add_issue(path, "missing")
        panel._list.selectAll()
        monkeypatch.setattr(image_issue_panel.QFileDialog, "getOpenFileName", choose)
        panel.relocate_selected()
        assert ui.replacements == []
        if change == "replaced":
            assert panel._issues[path] == "failed to decode"
    finally:
        if isValid(ui):
            ui.deleteLater()
