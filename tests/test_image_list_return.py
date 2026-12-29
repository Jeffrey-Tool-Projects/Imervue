"""Return from deep zoom to the viewed photo in a separately sorted list."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QItemSelection, QItemSelectionModel, QPersistentModelIndex, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStackedWidget, QWidget

from Imervue.gpu_image_view.images.image_model import ImageModel
from Imervue.gpu_image_view.key_input_handler import KeyInputHandler
from Imervue.gpu_image_view.view_browse_actions import ViewBrowseActionsMixin
from Imervue.gui.image_list_sort_worker import _SortWorker
from Imervue.gui.image_list_view import ImageListView
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.image.browser_state import ImageMetadataIndex


class _Viewer(ViewBrowseActionsMixin, QWidget):
    """Use the real key handler and a warm tile cache without starting a GL surface."""

    def __init__(self, window):
        super().__init__()
        self.main_window = window
        self.model = ImageModel()
        self.tile_grid_mode = True
        self._tile_size_dirty = False
        self._saved_tile_state = None
        self._deep_zoom_loading = None

    def keyPressEvent(self, event):  # noqa: N802 - Qt override
        KeyInputHandler(self).handle(event)

    def load_deep_zoom_image(self, path):
        self.deep_zoom = path

    def _clear_deep_zoom(self):
        self.deep_zoom = self._deep_zoom_loading = None

    def _cancel_deep_zoom_worker(self):
        pass

    def _cancel_all_prefetch(self):
        pass


class _Browser(MainWindowBrowseMixin, MainWindowFoldersMixin, MainWindowFilterMixin):
    _browse_mode = "list"

    def isFullScreen(self):  # noqa: N802 - Qt API
        return False

    def _prime_metadata(self, paths):
        pass

    def show_list(self, paths):
        self.viewer.model.set_images(paths)
        self.viewer.tile_cache = dict.fromkeys(paths, object())
        self.refresh_list_view()
        self._view_stack.setCurrentWidget(self.image_list_view)
        self._view_stack.show()

    def open_row(self, row, *, through=None):
        table = self.image_list_view
        model = table.model()
        table.setCurrentIndex(model.index(row, model.COL_TYPE))
        if through is not None:
            flags = QItemSelectionModel.SelectionFlag
            span = QItemSelection(model.index(row, 0), model.index(through, 0))
            table.selectionModel().select(span, flags.ClearAndSelect | flags.Rows)
        QTest.keyClick(table, Qt.Key.Key_Return)
        assert self._view_stack.currentWidget() is self.viewer
        assert self.viewer.deep_zoom == table.model().path_at(row)


@pytest.fixture
def browser(qapp):
    window = _Browser()
    window._image_metadata_index = ImageMetadataIndex()
    stack = window._view_stack = QStackedWidget()
    stack.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    stack.resize(1200, 192)
    window.viewer = _Viewer(window)
    table = window.image_list_view = ImageListView(window)
    window.jobs = []
    table.model()._pool = SimpleNamespace(start=window.jobs.append)
    table.image_activated.connect(window._on_list_activated)
    stack.addWidget(window.viewer)
    stack.addWidget(table)
    try:
        yield window
    finally:
        stack.hide()
        stack.deleteLater()


def _assert_return(browser, path, selected):
    table = browser.image_list_view
    QTest.keyClick(browser.viewer, Qt.Key.Key_Escape)
    assert browser._view_stack.currentWidget() is table
    current = table.currentIndex()
    assert current.data(Qt.ItemDataRole.UserRole) == path
    assert current.column() == table.model().COL_TYPE
    assert table.selected_paths() == selected
    assert table.viewport().rect().intersects(table.visualRect(current))


@pytest.mark.parametrize("loading", [False, True])
@pytest.mark.parametrize("cause", ["filter", "refresh"])
def test_removed_photo_leaves_the_list_as_soon_as_its_neighbour_opens(browser, cause, loading):
    left, gone, right = paths = ["keep-a.jpg", "remove.jpg", "keep-b.jpg"]
    browser.show_list(paths)
    table = browser.image_list_view
    model = table.model()
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.DescendingOrder)
    survivor = QPersistentModelIndex(model.index(1, model.COL_TYPE))
    browser.open_row(0)
    if loading:
        browser.viewer.deep_zoom = None
        browser.viewer._deep_zoom_loading = gone

    if cause == "filter":
        browser._apply_image_filter(text="keep")
    else:
        browser._apply_refreshed_image_list([left, right])

    assert browser.viewer.deep_zoom == right
    assert [model.path_at(i) for i in range(model.rowCount())] == [right, left]
    _assert_return(browser, right, [right])
    assert survivor.isValid() and survivor == table.currentIndex()


@pytest.mark.parametrize("multiple", [False, True])
def test_return_follows_the_viewed_photo_in_display_order(browser, multiple):
    paths = [f"photo{i}.jpg" for i in [25, 1, *range(2, 25)]]
    browser.show_list(paths)
    table = browser.image_list_view
    model = table.model()
    table.sortByColumn(model.COL_NAME, Qt.SortOrder.DescendingOrder)
    browser.open_row(0, through=1 if multiple else None)
    QTest.keyClick(browser.viewer, Qt.Key.Key_Right)
    assert browser.viewer.deep_zoom == paths[1]
    _assert_return(browser, paths[1], [paths[0], paths[-1]] if multiple else [paths[1]])


def test_same_photo_retains_the_focused_duplicate_occurrence(browser):
    repeated = "twice.jpg"
    browser.show_list([repeated, "other.jpg", repeated])
    browser.open_row(2)
    _assert_return(browser, repeated, [repeated])
    assert browser.image_list_view.currentIndex().row() == 2


def test_return_scrolls_to_the_new_position_after_a_selection_observer_sorts(browser):
    paths = [f"photo{i}.jpg" for i in range(25)]
    browser.show_list(paths)
    browser.open_row(0)
    QTest.keyClick(browser.viewer, Qt.Key.Key_Right)
    table = browser.image_list_view
    table.selectionModel().currentChanged.connect(
        lambda *_: table.sortByColumn(table.model().COL_NAME, Qt.SortOrder.DescendingOrder))

    _assert_return(browser, paths[1], [paths[1]])
    assert table.currentIndex().row() == len(paths) - 2


def test_cursor_and_selection_follow_late_metadata_sort(browser, tmp_path, pump_until):
    files = [tmp_path / f"{i}.jpg" for i in range(25)]
    for i, file in enumerate(files):
        file.write_bytes(bytes(i + 1))
    paths = [str(file) for file in files]
    browser.show_list(paths)
    table = browser.image_list_view
    table.sortByColumn(table.model().COL_SIZE, Qt.SortOrder.DescendingOrder)
    first = next(job for job in browser.jobs if isinstance(job, _SortWorker))
    browser.open_row(0)
    first.run()
    QTest.keyClick(browser.viewer, Qt.Key.Key_Right)
    _assert_return(browser, paths[1], [paths[1]])
    cursor = QPersistentModelIndex(table.currentIndex())

    resumed = next(job for job in browser.jobs if isinstance(job, _SortWorker) and job is not first)
    resumed.run()

    assert pump_until(lambda: cursor.row() == len(paths) - 2)
    assert cursor == table.currentIndex()
    assert table.selected_paths() == [paths[1]]


@pytest.mark.parametrize("viewer_empty", [False, True])
def test_return_with_no_matching_row_leaves_the_table_empty(browser, viewer_empty):
    browser.show_list(["only.jpg"])
    browser.open_row(0)
    table = browser.image_list_view
    table.set_paths([])
    if viewer_empty:
        browser.viewer.model.set_images([])

    QTest.keyClick(browser.viewer, Qt.Key.Key_Escape)

    assert browser._view_stack.currentWidget() is table
    assert not table.currentIndex().isValid()
    assert not table.selected_paths()


def test_grid_mode_leaves_the_hidden_table_alone(browser):
    browser.show_list(["leave.jpg", "keep.jpg"])
    browser.open_row(0)
    browser._browse_mode = "grid"
    browser._apply_image_filter(text="keep")
    QTest.keyClick(browser.viewer, Qt.Key.Key_Escape)
    assert browser._view_stack.currentWidget() is browser.viewer
    assert browser.viewer.tile_grid_mode
    assert browser.image_list_view.selected_paths() == ["leave.jpg"]
