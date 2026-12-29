"""Tests for ImageListModel / ImageListView."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt


@pytest.fixture
def list_mod(qapp):
    from Imervue.gui.image_list_view import ImageListModel, ImageListView
    return ImageListModel, ImageListView


class TestImageListModel:
    def test_empty_model_has_zero_rows(self, list_mod):
        model_cls, _ = list_mod
        m = model_cls()
        assert m.rowCount() == 0
        assert m.columnCount() == model_cls.COL_COUNT

    def test_set_paths_resets(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        m = model_cls()
        a = str(tmp_path / "a.png")
        b = str(tmp_path / "b.png")
        m.set_paths([a, b])
        assert m.rowCount() == 2
        assert m.path_at(0) == a
        assert m.path_at(1) == b

    def test_name_display_uses_basename(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        path = str(tmp_path / "sub" / "pic.jpg")
        Path(path).parent.mkdir()
        Path(path).write_bytes(b"fake")
        m = model_cls([path])
        idx = m.index(0, model_cls.COL_NAME)
        assert m.data(idx, Qt.ItemDataRole.DisplayRole) == "pic.jpg"

    def test_type_display_is_upper_extension(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        m = model_cls([str(tmp_path / "pic.PnG")])
        idx = m.index(0, model_cls.COL_TYPE)
        assert m.data(idx, Qt.ItemDataRole.DisplayRole) == "PNG"

    def test_sort_by_name(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        m = model_cls([
            str(tmp_path / "charlie.png"),
            str(tmp_path / "alpha.png"),
            str(tmp_path / "beta.png"),
        ])
        m.sort(model_cls.COL_NAME, Qt.SortOrder.AscendingOrder)
        names = [Path(m.path_at(i)).name for i in range(m.rowCount())]
        assert names == ["alpha.png", "beta.png", "charlie.png"]

    def test_user_role_returns_path(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        p = str(tmp_path / "x.png")
        m = model_cls([p])
        idx = m.index(0, 0)
        assert m.data(idx, Qt.ItemDataRole.UserRole) == p

    def test_missing_path_is_marked_in_name_column(self, list_mod, tmp_path):
        model_cls, _ = list_mod
        p = str(tmp_path / "gone.png")
        m = model_cls([p])
        idx = m.index(0, model_cls.COL_NAME)
        assert "gone.png" in m.data(idx, Qt.ItemDataRole.DisplayRole)
        assert "Missing" in m.data(idx, Qt.ItemDataRole.DisplayRole)
        assert m.is_missing_at(0) is True

    def test_rating_display_is_empty_when_unrated(self, list_mod, tmp_path):
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        model_cls, _ = list_mod
        p = str(tmp_path / "unrated.png")
        user_setting_dict.pop("image_ratings", None)
        m = model_cls([p])
        idx = m.index(0, model_cls.COL_RATING)
        assert m.data(idx, Qt.ItemDataRole.DisplayRole) == ""

    def test_rating_display_uses_filled_and_empty_stars(self, list_mod, tmp_path):
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        model_cls, _ = list_mod
        p = str(tmp_path / "rated.png")
        user_setting_dict["image_ratings"] = {p: 3}
        try:
            m = model_cls([p])
            idx = m.index(0, model_cls.COL_RATING)
            value = m.data(idx, Qt.ItemDataRole.DisplayRole)
            assert value == "\u2605\u2605\u2605\u2606\u2606"
        finally:
            user_setting_dict.pop("image_ratings", None)

    def test_sort_by_rating_is_numeric(self, list_mod, tmp_path):
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        model_cls, _ = list_mod
        low = str(tmp_path / "low.png")
        mid = str(tmp_path / "mid.png")
        high = str(tmp_path / "high.png")
        user_setting_dict["image_ratings"] = {low: 1, mid: 3, high: 5}
        try:
            m = model_cls([mid, low, high])
            m.sort(model_cls.COL_RATING, Qt.SortOrder.DescendingOrder)
            order = [Path(m.path_at(i)).name for i in range(m.rowCount())]
            assert order == ["high.png", "mid.png", "low.png"]
        finally:
            user_setting_dict.pop("image_ratings", None)

    def test_sort_remaps_persistent_indexes(self, list_mod, tmp_path):
        """A header sort must carry selection / current (persistent indexes)
        with the rows they point at, not leave them mapped to the old row."""
        from PySide6.QtCore import QPersistentModelIndex
        model_cls, _ = list_mod
        z = str(tmp_path / "z.png")
        a = str(tmp_path / "a.png")
        m = model_cls([z, a])                       # rows: [z, a]
        tracked = QPersistentModelIndex(m.index(0, model_cls.COL_NAME))
        assert m.path_at(tracked.row()) == z

        m.sort(model_cls.COL_NAME, Qt.SortOrder.AscendingOrder)   # rows: [a, z]

        assert m.path_at(1) == z
        assert tracked.row() == 1                   # persistent index followed z
        assert m.path_at(tracked.row()) == z

    def test_pixmap_from_image_null_yields_placeholder(self, list_mod):
        from PySide6.QtGui import QImage
        model_cls, _ = list_mod
        placeholder = model_cls._pixmap_from_image(QImage())  # noqa: SLF001
        assert not placeholder.isNull()             # dark placeholder, not empty
        real = model_cls._pixmap_from_image(          # noqa: SLF001
            QImage(10, 10, QImage.Format.Format_RGBA8888))
        assert (real.width(), real.height()) == (10, 10)


class TestImageListViewBasics:
    def test_view_builds_with_empty_model(self, list_mod, qapp):
        _, view_cls = list_mod
        # MainWindow mock: only tolerates attribute access
        from unittest.mock import MagicMock
        v = view_cls(MagicMock())
        assert v.selected_paths() == []


# ---------------------------------------------------------------------------
# Phase 21 — empty-state hint when the model carries no rows.
# ---------------------------------------------------------------------------


def test_empty_state_hint_renders_when_no_paths(qapp):
    """The view paints a centred message when there are no images
    so users opening an empty folder don't stare at a blank table."""
    from Imervue.gui.image_list_view import ImageListView
    view = ImageListView(main_window=None)
    try:
        view.set_paths([])
        assert view._model.rowCount() == 0  # noqa: SLF001
        # The paint-event branch can be exercised by triggering a
        # repaint into a QImage — verifying it doesn't crash on the
        # empty path is the contract.
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QImage, QPaintEvent
        view.resize(200, 80)
        img = QImage(view.size(), QImage.Format.Format_RGB32)
        img.fill(0)
        evt = QPaintEvent(QRect(0, 0, 200, 80))
        view.paintEvent(evt)
    finally:
        view.deleteLater()


def test_empty_state_hint_skipped_with_paths(qapp, tmp_path):
    """A populated model never enters the hint branch — the table
    paints rows normally."""
    from PIL import Image as PILImage
    from Imervue.gui.image_list_view import ImageListView
    img_path = tmp_path / "x.png"
    PILImage.new("RGB", (4, 4)).save(img_path)
    view = ImageListView(main_window=None)
    try:
        view.set_paths([str(img_path)])
        assert view._model.rowCount() == 1  # noqa: SLF001
    finally:
        view.deleteLater()


def test_ctrl_c_copies_selected_paths_to_clipboard(qapp, tmp_path, fake_clipboard):
    """Ctrl+C on a selection writes the file paths to the system
    clipboard so the user can paste them elsewhere — common QoL
    in file browsers."""
    from PIL import Image as PILImage
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    from Imervue.gui.image_list_view import ImageListView

    images = []
    for name in ("a.png", "b.png"):
        p = tmp_path / name
        PILImage.new("RGB", (4, 4)).save(p)
        images.append(str(p))
    view = ImageListView(main_window=None)
    try:
        view.set_paths(images)
        view.selectAll()
        evt = QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_C,
            Qt.KeyboardModifier.ControlModifier,
        )
        view.keyPressEvent(evt)
        clipboard = QApplication.clipboard().text()
        assert "a.png" in clipboard
        assert "b.png" in clipboard
    finally:
        view.deleteLater()


def test_context_menu_no_op_on_empty_selection(qapp):
    """Right-clicking with nothing selected mustn't raise — the
    handler returns early so the menu never appears."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QContextMenuEvent
    from Imervue.gui.image_list_view import ImageListView
    view = ImageListView(main_window=None)
    try:
        view.set_paths([])
        evt = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse,
            QPoint(10, 10),
            QPoint(10, 10),
        )
        view.contextMenuEvent(evt)
    finally:
        view.deleteLater()


def test_reveal_in_folder_selects_the_photo(qapp, tmp_path, monkeypatch):
    """Reveal used to open the folder with nothing selected; Show in Explorer elsewhere selects.

    The file manager is stubbed so the test never opens a real window.
    """
    from Imervue.gui import image_list_view
    revealed: list = []
    monkeypatch.setattr(image_list_view, "reveal_or_warn", revealed.append)
    view = image_list_view.ImageListView(main_window=None)
    try:
        view._reveal_path(str(tmp_path / "a.png"))  # noqa: SLF001
    finally:
        view.deleteLater()
    assert revealed == [str(tmp_path / "a.png")]


class TestThumbFetchRetry:
    """A transient stat/decode failure must retry, not blank the row forever."""

    @staticmethod
    def _model(model_cls, path, monkeypatch):
        m = model_cls([path])
        started: list = []
        monkeypatch.setattr(m._pool, "start", started.append)  # noqa: SLF001
        return m, started

    @staticmethod
    def _image():
        # The worker now hands the model a QImage (QPixmap is GUI-thread-only).
        from PySide6.QtGui import QImage
        return QImage(48, 48, QImage.Format.Format_RGBA8888)

    def test_success_populates_row_and_clears_state(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, _started = self._model(model_cls, p, monkeypatch)
        m._on_fetched(p, self._image(), 100, 80, 12.5, 1.0, True)  # noqa: SLF001
        _, row = m._row_index(p)  # noqa: SLF001
        assert row.fetched is True
        assert (row.width, row.height) == (100, 80)
        assert p not in m._in_flight  # noqa: SLF001
        assert p not in m._retry  # noqa: SLF001

    def test_transient_failure_requeues_without_caching(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, started = self._model(model_cls, p, monkeypatch)
        m._on_fetched(p, self._image(), 0, 0, 0.0, 0.0, False)  # noqa: SLF001
        _, row = m._row_index(p)  # noqa: SLF001
        assert row.fetched is False           # not cached as a permanent blank
        assert m._retry[p] == 1               # noqa: SLF001
        assert p in m._in_flight              # re-queued  # noqa: SLF001
        assert len(started) == 1

    def test_failure_caps_then_falls_back_to_placeholder(self, list_mod, tmp_path, monkeypatch):
        from Imervue.gui.image_list_view import _MAX_THUMB_RETRIES
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, _started = self._model(model_cls, p, monkeypatch)
        for _ in range(_MAX_THUMB_RETRIES):
            m._on_fetched(p, self._image(), 0, 0, 0.0, 0.0, False)  # noqa: SLF001
        assert m._row_index(p)[1].fetched is False  # noqa: SLF001
        # One failure past the cap caches the placeholder so it stops retrying.
        m._on_fetched(p, self._image(), 0, 0, 0.0, 0.0, False)  # noqa: SLF001
        _, row = m._row_index(p)  # noqa: SLF001
        assert row.fetched is True
        assert row.width is None and row.size_kb is None
        assert p not in m._retry  # noqa: SLF001

    def test_late_callback_for_removed_path_is_ignored(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, _started = self._model(model_cls, p, monkeypatch)
        # A callback arriving after the folder changed must be a safe no-op.
        m._on_fetched(str(tmp_path / "gone.png"), self._image(),  # noqa: SLF001
                      1, 1, 1.0, 1.0, True)
        assert m._row_index(p)[1].fetched is False  # noqa: SLF001


def _run_list_thumb(path):
    from Imervue.gui.image_list_view import _ThumbWorker

    worker = _ThumbWorker(path)
    emitted: list = []
    worker.signals.done.connect(lambda *args: emitted.append(args))
    worker.run()   # the QRunnable body, inline
    return emitted


def test_list_thumb_missing_file_emits_failure_quietly(qapp, tmp_path, caplog):
    with caplog.at_level("DEBUG", logger="Imervue"):
        (args,) = _run_list_thumb(str(tmp_path / "gone.png"))
    assert args[-1] is False
    assert caplog.records == []


def test_list_thumb_bug_is_logged_and_still_emits(qapp, tmp_path, monkeypatch, caplog):
    from Imervue.gui import image_list_view

    path = tmp_path / "a.png"
    path.write_bytes(b"x")

    def broken(*_args, **_kwargs):
        raise RuntimeError("decoder bug")

    monkeypatch.setattr(image_list_view.Image, "open", broken)
    with caplog.at_level("DEBUG", logger="Imervue"):
        (args,) = _run_list_thumb(str(path))
    assert args[-1] is False
    (record,) = caplog.records
    assert record.exc_info[0] is RuntimeError


class TestRefetch:
    """A row whose file another program rewrote, removed or restored is read again."""

    @staticmethod
    def _fetched_model(model_cls, paths, monkeypatch):
        m = model_cls(paths)
        started: list = []
        monkeypatch.setattr(m._pool, "start", started.append)  # noqa: SLF001
        for p in paths:
            m._on_fetched(p, TestThumbFetchRetry._image(), 100, 80, 1.0, 1.0, True)  # noqa: SLF001
        return m, started

    def test_a_refetched_row_keeps_its_thumbnail_until_read_again(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        a, b = str(tmp_path / "a.png"), str(tmp_path / "b.png")
        m, started = self._fetched_model(model_cls, [a, b], monkeypatch)
        old_icon = m._row_index(b)[1].icon  # noqa: SLF001
        changed: list = []
        m.dataChanged.connect(lambda top, bottom, roles: changed.append((top.row(), bottom.row(), roles)))
        m.refetch({b})
        row = m._row_index(b)[1]  # noqa: SLF001
        assert row.fetched is False
        assert row.icon is old_icon
        assert changed == [(1, 1, [Qt.ItemDataRole.DecorationRole])]
        assert m._row_index(a)[1].fetched is True  # noqa: SLF001
        assert started == []          # nothing read until the row is painted
        m.data(m.index(1, m.COL_THUMB), Qt.ItemDataRole.DecorationRole)
        assert len(started) == 1

    def test_a_read_under_way_is_dropped_and_done_again(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m = model_cls([p])
        started: list = []
        monkeypatch.setattr(m._pool, "start", started.append)  # noqa: SLF001
        m.data(m.index(0, m.COL_THUMB), Qt.ItemDataRole.DecorationRole)
        assert len(started) == 1
        m.refetch([p])                # the file changed while it was being read
        m._on_fetched(p, TestThumbFetchRetry._image(), 100, 80, 1.0, 1.0, True)  # noqa: SLF001
        row = m._row_index(p)[1]  # noqa: SLF001
        assert row.fetched is False
        assert row.width is None      # the old read's result was not applied
        assert len(started) == 2
        m._on_fetched(p, TestThumbFetchRetry._image(), 120, 90, 1.0, 1.0, True)  # noqa: SLF001
        assert (row.fetched, row.width) == (True, 120)

    def test_refetch_resets_the_retry_budget(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, _started = self._fetched_model(model_cls, [p], monkeypatch)
        m._retry[p] = 2  # noqa: SLF001
        m.refetch([p])
        assert p not in m._retry  # noqa: SLF001

    def test_paths_outside_the_list_are_ignored(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m, _started = self._fetched_model(model_cls, [p], monkeypatch)
        m.refetch([str(tmp_path / "elsewhere.png")])
        assert m._row_index(p)[1].fetched is True  # noqa: SLF001

    def test_a_new_folder_forgets_stale_reads(self, list_mod, tmp_path, monkeypatch):
        model_cls, _ = list_mod
        p = str(tmp_path / "a.png")
        m = model_cls([p])
        monkeypatch.setattr(m._pool, "start", lambda _worker: None)  # noqa: SLF001
        m.data(m.index(0, m.COL_THUMB), Qt.ItemDataRole.DecorationRole)
        m.refetch([p])
        m.set_paths([p])
        assert m._stale == set()  # noqa: SLF001


def test_an_external_save_shows_in_the_list(qapp, tmp_path, pump_until):
    from PIL import Image

    from Imervue.gui.image_list_view import ImageListView
    path = tmp_path / "a.png"
    Image.new("RGB", (40, 30), "red").save(path)
    view = ImageListView(main_window=None)
    try:
        model = view.model()
        view.set_paths([str(path)])
        index = model.index(0, model.COL_RES)
        model.data(model.index(0, model.COL_THUMB), Qt.ItemDataRole.DecorationRole)
        assert pump_until(lambda: model.data(index) == "40×30")
        Image.new("RGB", (64, 48), "blue").save(path)   # another program saves over it
        view.refetch({str(path)})
        model.data(model.index(0, model.COL_THUMB), Qt.ItemDataRole.DecorationRole)
        assert pump_until(lambda: model.data(index) == "64×48")
    finally:
        view.deleteLater()


def test_the_main_window_passes_changed_paths_to_the_list():
    from types import SimpleNamespace

    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    got: list = []
    window = SimpleNamespace(image_list_view=SimpleNamespace(refetch=got.append))
    MainWindowBrowseMixin.refetch_list_rows(window, {"a.png"})
    assert got == [{"a.png"}]



class _EditWindow:
    """Records what the list asks the main window to delete or undo."""

    def __init__(self):
        self.deleted: list = []
        self.undos = 0

    def delete_list_selection(self, paths):
        self.deleted.append(list(paths))

    def undo_from_list(self):
        self.undos += 1


def _press(view, key, modifiers=Qt.KeyboardModifier.NoModifier, *, repeat=False):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    event = QKeyEvent(QEvent.Type.KeyPress, key, modifiers, "", repeat)
    event.ignore()   # a new event starts accepted: make the handler say so itself
    view.keyPressEvent(event)
    return event


def _list_with(qapp, tmp_path, names, window):
    from PySide6.QtCore import QItemSelectionModel

    from Imervue.gui.image_list_view import ImageListView
    view = ImageListView(main_window=window)
    view.set_paths([str(tmp_path / name) for name in names])
    return view, QItemSelectionModel


@pytest.fixture
def list_shortcuts(monkeypatch):
    from Imervue.gui import shortcut_settings_dialog as dialog
    manager = dialog.ShortcutManager()
    monkeypatch.setattr(dialog, "shortcut_manager", manager)
    return manager


def test_delete_in_the_list_deletes_the_selected_rows(qapp, tmp_path):
    """Delete did nothing in the List view: only the wall and Deep Zoom listened for it."""
    window = _EditWindow()
    view, selection = _list_with(qapp, tmp_path, ["a.png", "b.png", "c.png"], window)
    try:
        model = view.model()
        flags = selection.SelectionFlag.Select | selection.SelectionFlag.Rows
        view.selectionModel().select(model.index(0, 0), flags)
        view.selectionModel().select(model.index(1, 0), flags)
        event = _press(view, Qt.Key.Key_Delete)
    finally:
        view.deleteLater()
    assert window.deleted == [[str(tmp_path / "a.png"), str(tmp_path / "b.png")]]
    assert event.isAccepted()


@pytest.mark.parametrize("key", [Qt.Key.Key_Delete, Qt.Key.Key_D])
def test_delete_selects_the_next_row_but_holding_does_not_delete_it(tmp_path, focused_list, list_shortcuts, key):
    view, window = focused_list
    list_shortcuts.set_key("delete", key.value, 0)
    _press(view, key)
    repeats = [_press(view, key, repeat=True) for _ in range(3)]
    assert window.deleted == [[str(tmp_path / "b.png")]]
    assert view.selected_paths() == [str(tmp_path / "c.png")]
    assert all(event.isAccepted() for event in repeats)
    _press(view, key)
    assert window.deleted == [[str(tmp_path / "b.png")], [str(tmp_path / "c.png")]]


def test_ctrl_z_in_the_list_undoes(qapp, tmp_path):
    window = _EditWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        event = _press(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    finally:
        view.deleteLater()
    assert window.undos == 1
    assert event.isAccepted()


def test_delete_with_nothing_selected_does_nothing(qapp, tmp_path):
    window = _EditWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        view.clearSelection()
        _press(view, Qt.Key.Key_Delete)
    finally:
        view.deleteLater()
    assert window.deleted == []


def test_a_rebound_delete_key_is_followed(qapp, tmp_path, monkeypatch):
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager
    window = _EditWindow()
    monkeypatch.setattr(shortcut_manager, "get_action",
                        lambda key, _mods: "delete" if key == Qt.Key.Key_X else None)
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        view.selectRow(0)
        _press(view, Qt.Key.Key_Delete)
        assert window.deleted == []
        _press(view, Qt.Key.Key_X)
    finally:
        view.deleteLater()
    assert window.deleted == [[str(tmp_path / "a.png")]]


def test_a_list_without_a_main_window_ignores_delete(qapp, tmp_path):
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], None)
    try:
        view.selectRow(0)
        _press(view, Qt.Key.Key_Delete)   # must not raise
    finally:
        view.deleteLater()


def test_the_main_window_deletes_the_list_rows_like_the_wall(monkeypatch):
    from types import SimpleNamespace

    from Imervue.gpu_image_view.actions import delete
    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    seen, removed = [], []
    monkeypatch.setattr(delete, "delete_selected_tiles",
                        lambda viewer: seen.append(set(viewer.selected_tiles)))
    viewer = SimpleNamespace(selected_tiles={"stale.png"})
    window = SimpleNamespace(
        viewer=viewer, _browse_mode="list",
        refresh_list_view=lambda: pytest.fail("a delete must not rebuild the list"),
        image_list_view=SimpleNamespace(remove_paths=removed.append))
    MainWindowBrowseMixin.delete_list_selection(window, ["a.png", "b.png"])
    assert seen == [{"a.png", "b.png"}]
    assert removed == [["a.png", "b.png"]]


def test_removing_rows_keeps_the_others_in_order_without_a_reset(qapp):
    from Imervue.gui.image_list_model import ImageListModel
    model = ImageListModel([f"/p/{name}.png" for name in "abcdef"])
    resets, removed = [], []
    model.modelReset.connect(lambda: resets.append(True))
    model.rowsRemoved.connect(lambda _parent, first, last: removed.append((first, last)))
    model._in_flight.add("/p/b.png")
    model.remove_paths(["/p/b.png", "/p/c.png", "/p/f.png", "/p/missing.png"])
    assert [model.path_at(row) for row in range(model.rowCount())] == [
        "/p/a.png", "/p/d.png", "/p/e.png"]
    assert removed == [(5, 5), (1, 2)]        # bottom run first, runs merged
    assert resets == []
    assert "/p/b.png" not in model._in_flight


def test_removing_nothing_emits_nothing(qapp):
    from Imervue.gui.image_list_model import ImageListModel
    model = ImageListModel(["/p/a.png"])
    removed = []
    model.rowsRemoved.connect(lambda *args: removed.append(args))
    model.remove_paths([])
    assert removed == [] and model.rowCount() == 1


def test_undo_from_the_list_runs_the_viewers_undo_and_shows_the_rows(monkeypatch):
    from types import SimpleNamespace

    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    actions, refreshed = [], []
    viewer = SimpleNamespace(run_shortcut_action=actions.append)
    window = SimpleNamespace(viewer=viewer, refresh_list_view=lambda: refreshed.append(True))
    MainWindowBrowseMixin.undo_from_list(window)
    assert actions == ["undo"]
    assert refreshed == [True]



class _MarkWindow(_EditWindow):
    def __init__(self):
        super().__init__()
        self.marked: list = []

    def mark_list_selection(self, action, paths):
        self.marked.append((action, list(paths)))


@pytest.mark.parametrize(("key", "modifiers", "action"), [
    (Qt.Key.Key_3, Qt.KeyboardModifier.NoModifier, "rate_3"),
    (Qt.Key.Key_0, Qt.KeyboardModifier.NoModifier, "favorite"),
    (Qt.Key.Key_P, Qt.KeyboardModifier.NoModifier, "cull_pick"),
    (Qt.Key.Key_X, Qt.KeyboardModifier.ShiftModifier, "cull_reject"),
    (Qt.Key.Key_U, Qt.KeyboardModifier.NoModifier, "cull_unflag"),
    (Qt.Key.Key_F2, Qt.KeyboardModifier.NoModifier, "label_yellow"),
    (Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier, "label_green"),
])
def test_marking_keys_act_on_the_selected_rows(qapp, tmp_path, key, modifiers, action):
    """In the List view these keys went to the table and did nothing."""
    window = _MarkWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png", "b.png"], window)
    try:
        view.selectRow(1)
        event = _press(view, key, modifiers)
        repeats = [_press(view, key, modifiers, repeat=True) for _ in range(3)]
        expected = (action, [str(tmp_path / "b.png")])
        assert window.marked == [expected]
        assert event.isAccepted() and all(repeat.isAccepted() for repeat in repeats)
        _press(view, key, modifiers)
        assert window.marked == [expected, expected]
    finally:
        view.deleteLater()


@pytest.mark.parametrize(("key", "modifiers", "action"), [
    (Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier, "rate_4"),
    (Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier, "cull_pick"),
    (Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier, "favorite"),
    (Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier, "favorite"),
])
def test_list_honours_rebound_marking_keys(qapp, tmp_path, list_shortcuts, key, modifiers, action):
    binding = Qt.Key.Key_Tab if key == Qt.Key.Key_Backtab else key
    list_shortcuts.set_key(action, binding.value, modifiers.value)
    window = _MarkWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        view.selectRow(0)
        assert _press(view, key, modifiers).isAccepted()
        assert _press(view, key, modifiers, repeat=True).isAccepted()
        assert window.marked == [(action, [str(tmp_path / "a.png")])]
    finally:
        view.deleteLater()


@pytest.fixture
def focused_list(qapp, tmp_path, pump_until):
    from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

    class _Window(_MarkWindow):
        def delete_list_selection(self, paths):
            super().delete_list_selection(paths)
            view.remove_paths(paths)

    window = _Window()
    view, selection = _list_with(qapp, tmp_path, ["a.png", "b.png", "c.png"], window)
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.addWidget(QLineEdit())
    layout.addWidget(view)
    layout.addWidget(QLineEdit())
    view.setUpdatesEnabled(False)
    try:
        host.show()
        view.setFocus()
        assert pump_until(view.hasFocus)
        flags = selection.SelectionFlag.ClearAndSelect | selection.SelectionFlag.Rows
        view.selectionModel().setCurrentIndex(view.model().index(1, 0), flags)
        assert view.selected_paths() == [str(tmp_path / "b.png")]
        yield view, window
    finally:
        host.close()
        host.deleteLater()


def _hold_tab(qapp, view, key, modifiers):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    for repeat in (False, True, True, True):
        if repeat:
            qapp.sendEvent(view, QKeyEvent(QEvent.Type.KeyRelease, key, modifiers, "", True, 1))
        qapp.sendEvent(view, QKeyEvent(QEvent.Type.KeyPress, key, modifiers, "", repeat, 1))
    qapp.sendEvent(view, QKeyEvent(QEvent.Type.KeyRelease, key, modifiers))


@pytest.mark.parametrize("delete", [False, True], ids=["mark", "delete"])
@pytest.mark.parametrize(("key", "modifiers"), [
    (Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier),
    (Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier),
    (Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier),
    (Qt.Key.Key_Backtab, Qt.KeyboardModifier.NoModifier),
])
def test_holding_a_bound_tab_edits_one_photo_once(qapp, tmp_path, focused_list, list_shortcuts,
                                                key, modifiers, delete):
    from PySide6.QtTest import QTest
    view, window = focused_list
    shift = Qt.KeyboardModifier.ShiftModifier if key == Qt.Key.Key_Backtab else modifiers
    action = "favorite" if shift else "rate_5"
    list_shortcuts.set_key("delete" if delete else action, Qt.Key.Key_Tab.value, shift.value)
    _hold_tab(qapp, view, key, modifiers)
    selected = [str(tmp_path / "b.png")]
    if delete:
        assert window.deleted == [selected]
        assert view.selected_paths() == [str(tmp_path / "c.png")]
    else:
        assert window.marked == [(action, selected)]
        assert view.selected_paths() == selected
    assert view.hasFocus()
    if shift:
        QTest.keyClick(view, Qt.Key.Key_Tab)
        assert view.currentIndex().column() == 1


def test_list_shift_tab_respects_a_binding_and_plain_tab_still_moves(tmp_path, focused_list, list_shortcuts):
    from PySide6.QtTest import QTest
    view, window = focused_list
    list_shortcuts.set_key("favorite", Qt.Key.Key_Tab.value, Qt.KeyboardModifier.ShiftModifier.value)
    QTest.keyClick(view, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert window.marked == [("favorite", [str(tmp_path / "b.png")])]
    assert view.hasFocus()
    QTest.keyClick(view, Qt.Key.Key_Tab)
    assert view.currentIndex().column() == 1


@pytest.mark.parametrize(("key", "modifiers"), [
    (Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier),
    (Qt.Key.Key_D, Qt.KeyboardModifier.ShiftModifier),
    (Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier),
    (Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier),
    (Qt.Key.Key_Delete, Qt.KeyboardModifier.ShiftModifier),
    (Qt.Key.Key_F1, Qt.KeyboardModifier.ShiftModifier),
])
def test_modified_delete_selects_the_next_row_for_a_new_press(tmp_path, focused_list, list_shortcuts,
                                                            key, modifiers):
    from PySide6.QtTest import QTest
    view, window = focused_list
    list_shortcuts.set_key("delete", key.value, modifiers.value)
    QTest.keyClick(view, key, modifiers)
    assert window.deleted == [[str(tmp_path / "b.png")]]
    assert view.selected_paths() == [str(tmp_path / "c.png")]
    assert view.currentIndex() == view.model().index(1, 0)
    QTest.keyClick(view, key, modifiers)
    assert window.deleted == [[str(tmp_path / "b.png")], [str(tmp_path / "c.png")]]
    assert view.currentIndex() == view.model().index(0, 0)
    assert view.selected_paths() == [str(tmp_path / "a.png")]
    QTest.keyClick(view, Qt.Key.Key_Tab)
    assert view.currentIndex().column() == 1


def test_unbound_tab_repeats_and_shift_tab_goes_back(qapp, focused_list):
    from PySide6.QtTest import QTest
    view, window = focused_list
    _hold_tab(qapp, view, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier)
    assert view.currentIndex().column() == 4
    QTest.keyClick(view, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert view.currentIndex().column() == 3
    QTest.keyClick(view, Qt.Key.Key_Tab)
    assert view.currentIndex().column() == 4
    assert window.marked == window.deleted == []


def test_held_arrow_still_moves_the_list_selection(qapp, tmp_path):
    view, _selection = _list_with(qapp, tmp_path, ["a.png", "b.png", "c.png"], _MarkWindow())
    try:
        view.selectRow(0)
        _press(view, Qt.Key.Key_Down)
        _press(view, Qt.Key.Key_Down, repeat=True)
        assert view.selected_paths() == [str(tmp_path / "c.png")]
    finally:
        view.deleteLater()


def test_a_colour_key_with_ctrl_is_not_a_label(qapp, tmp_path):
    window = _MarkWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        view.selectRow(0)
        _press(view, Qt.Key.Key_F1, Qt.KeyboardModifier.ControlModifier)
    finally:
        view.deleteLater()
    assert window.marked == []


def test_marking_keys_without_a_selection_are_left_to_the_table(qapp, tmp_path):
    window = _MarkWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        view.clearSelection()
        _press(view, Qt.Key.Key_3)
    finally:
        view.deleteLater()
    assert window.marked == []


class _Toast:
    def __init__(self):
        self.messages: list = []

    def info(self, message):
        self.messages.append(message)


def _browse_window():
    from types import SimpleNamespace

    from Imervue.multi_language.language_wrapper import language_wrapper
    repaints: list = []
    main = SimpleNamespace(toast=_Toast(), language_wrapper=language_wrapper)
    viewer = SimpleNamespace(
        main_window=main, deep_zoom=None, model=SimpleNamespace(images=[]), current_index=0,
        tile_grid_mode=True, tile_selection_mode=False, selected_tiles=set(),
        _hover_last_path=None, update=lambda: None)
    list_view = SimpleNamespace(viewport=lambda: SimpleNamespace(update=lambda: repaints.append(True)))
    return SimpleNamespace(viewer=viewer, image_list_view=list_view), repaints


def test_the_main_window_rates_and_favourites_the_rows(monkeypatch):
    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    user_setting_dict["image_ratings"] = {}
    user_setting_dict["image_favorites"] = []
    window, repaints = _browse_window()
    MainWindowBrowseMixin.mark_list_selection(window, "rate_4", ["a.png", "b.png"])
    MainWindowBrowseMixin.mark_list_selection(window, "favorite", ["b.png"])
    assert user_setting_dict["image_ratings"] == {"a.png": 4, "b.png": 4}
    assert user_setting_dict["image_favorites"] == ["b.png"]
    assert repaints == [True, True]


def test_the_main_window_labels_and_culls_the_rows(monkeypatch):
    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    from Imervue.library import image_index
    from Imervue.user_settings import color_labels
    culled, labelled = [], []
    monkeypatch.setattr(image_index, "set_cull_state", lambda path, state: culled.append((path, state)))
    monkeypatch.setattr(color_labels, "set_color_label", lambda path, color: labelled.append((path, color)))
    window, _repaints = _browse_window()
    MainWindowBrowseMixin.mark_list_selection(window, "cull_reject", ["a.png", "b.png"])
    MainWindowBrowseMixin.mark_list_selection(window, "label_green", ["a.png", "b.png"])
    assert culled == [("a.png", "reject"), ("b.png", "reject")]
    assert labelled == [("a.png", "green"), ("b.png", "green")]
    assert window.viewer.main_window.toast.messages   # the same toasts as on the wall



def test_the_name_column_sorts_naturally(list_mod, tmp_path):
    """A plain string sort put img10 before img2, unlike the wall and the folder tree."""
    model_cls, _ = list_mod
    m = model_cls([str(tmp_path / n) for n in ("img10.png", "img2.png", "img1.png")])
    m.sort(m.COL_NAME, Qt.SortOrder.AscendingOrder)
    assert [Path(m.path_at(i)).name for i in range(3)] == ["img1.png", "img2.png", "img10.png"]


def test_no_sort_column_keeps_the_rows(list_mod, tmp_path):
    model_cls, _ = list_mod
    names = ["b.png", "c.png", "a.png"]
    m = model_cls([str(tmp_path / n) for n in names])
    m.sort(-1, Qt.SortOrder.DescendingOrder)
    assert [Path(m.path_at(i)).name for i in range(3)] == names


def test_a_new_list_keeps_the_viewers_order_with_no_sort_arrow(qapp, tmp_path):
    from Imervue.gui.image_list_view import ImageListView
    view = ImageListView(main_window=None)
    try:
        view.set_paths([str(tmp_path / n) for n in ("b.png", "c.png", "a.png")])
        order = [Path(view.model().path_at(i)).name for i in range(3)]
        section = view.horizontalHeader().sortIndicatorSection()
    finally:
        view.deleteLater()
    assert order == ["b.png", "c.png", "a.png"]
    assert section == -1


def test_the_chosen_sort_survives_a_rebuild(qapp, tmp_path):
    """After a delete or a folder refresh the rows came back unsorted under the sort arrow."""
    from Imervue.gui.image_list_view import ImageListModel, ImageListView
    view = ImageListView(main_window=None)
    try:
        view.set_paths([str(tmp_path / n) for n in ("b.png", "c.png", "a.png")])
        view.sortByColumn(ImageListModel.COL_NAME, Qt.SortOrder.DescendingOrder)
        view.set_paths([str(tmp_path / n) for n in ("b.png", "d.png", "a.png")])
        order = [Path(view.model().path_at(i)).name for i in range(3)]
    finally:
        view.deleteLater()
    assert order == ["d.png", "b.png", "a.png"]



@pytest.mark.parametrize(("x", "star"), [(76, 1), (84, 1), (85, 2), (100, 3), (124, 5), (0, 1), (999, 5)])
def test_star_at_maps_a_click_to_a_star(x, star):
    from Imervue.gui.image_list_view import star_at
    assert star_at(x, center_x=100, strip_width=50) == star


def _click(view, index, x_offset=0, button=Qt.MouseButton.LeftButton):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    rect = view.visualRect(index)
    pos = QPointF(rect.center().x() + x_offset, rect.center().y())
    view.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, pos, button, button,
                                     Qt.KeyboardModifier.NoModifier))


def test_clicking_the_rating_column_rates_the_row(qapp, tmp_path):
    """The docs promised it; the column only showed the stars."""
    window = _MarkWindow()
    view, _selection = _list_with(qapp, tmp_path, ["a.png", "b.png"], window)
    try:
        view.resize(1200, 400)
        model = view.model()
        strip = view.fontMetrics().horizontalAdvance("\u2605" * 5)
        _click(view, model.index(1, model.COL_RATING), x_offset=strip // 2 - 1)   # the last star
        _click(view, model.index(0, model.COL_RATING))                           # the middle one
        _click(view, model.index(0, model.COL_NAME))                             # not the rating
        _click(view, model.index(0, model.COL_RATING), button=Qt.MouseButton.RightButton)
    finally:
        view.deleteLater()
    assert window.marked == [("rate_5", [str(tmp_path / "b.png")]), ("rate_3", [str(tmp_path / "a.png")])]



def test_escape_in_the_list_asks_the_window_to_leave_it(qapp, tmp_path):
    """The docs say Esc closes the List mode; the key went nowhere."""
    class _Window(_MarkWindow):
        escapes = 0

        def escape_from_list(self):
            self.escapes += 1

    window = _Window()
    view, _selection = _list_with(qapp, tmp_path, ["a.png"], window)
    try:
        event = _press(view, Qt.Key.Key_Escape)
        _press(view, Qt.Key.Key_Escape, Qt.KeyboardModifier.ShiftModifier)
    finally:
        view.deleteLater()
    assert window.escapes == 1
    assert event.isAccepted()


@pytest.mark.parametrize(("fullscreen", "expected"), [(True, ["fullscreen"]), (False, ["grid"])])
def test_escape_leaves_fullscreen_before_the_list(monkeypatch, fullscreen, expected):
    from types import SimpleNamespace

    from Imervue.gpu_image_view.actions import keyboard_actions
    from Imervue.gui.main_window_browse import MainWindowBrowseMixin
    done: list = []
    monkeypatch.setattr(keyboard_actions, "toggle_fullscreen", lambda _viewer: done.append("fullscreen"))
    window = SimpleNamespace(viewer=object(), isFullScreen=lambda: fullscreen,
                             set_browse_mode=lambda mode: done.append(mode))
    MainWindowBrowseMixin.escape_from_list(window)
    assert done == expected
