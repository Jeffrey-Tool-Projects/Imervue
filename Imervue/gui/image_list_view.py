"""Image-list Qt view and compatibility exports."""

from __future__ import annotations
from collections.abc import Set
from typing import TYPE_CHECKING

from PIL import Image
from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    Qt,
    QSize,
    Signal,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QTableView,
    QHeaderView,
    QAbstractItemView,
    QStyledItemDelegate,
)
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.file_manager import reveal_or_warn

from Imervue.gpu_image_view.tile_loader_offline import FileSignature
from Imervue.gpu_image_view.worker_pools import MAX_THUMBNAIL_WORKERS
from Imervue.gui.image_list_model import ImageListModel
from Imervue.gui.image_list_edit import ImageListEditMixin
from Imervue.gui.image_list_keyboard import ImageListKeyboardMixin
from Imervue.gui.image_list_context import ImageListContextMixin
from Imervue.gui.image_list_rows import _RowMeta
from Imervue.gui.image_list_worker import _ThumbWorker, _ThumbWorkerSignals
from Imervue.gui.image_list_values import (
    _THUMB_SIZE,
    LIST_MARK_ACTIONS,
    _MAX_THUMB_RETRIES,
    _STAR_FILLED,
    _STAR_EMPTY,
    _RATING_MAX,
    _rating_for,
    _format_rating,
    star_at,
    _fmt_size,
)
from Imervue.gui.muted_text import muted_text_color

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow


__all__ = [
    "ImageListModel",
    "ImageListView",
    "star_at",
    "LIST_MARK_ACTIONS",
    "_RowMeta",
    "_ThumbWorker",
    "_ThumbWorkerSignals",
    "_MAX_THUMB_RETRIES",
    "_STAR_EMPTY",
    "_rating_for",
    "_format_rating",
    "_fmt_size",
    "Image",
]


class _RowDelegate(QStyledItemDelegate):
    """Fixed 48-px row height for consistent thumbnail rendering."""

    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        return QSize(s.width(), max(s.height(), _THUMB_SIZE + 4))


class ImageListView(ImageListKeyboardMixin, ImageListEditMixin, ImageListContextMixin, QTableView):
    """QTableView configured for image browsing.

    Renders an "empty state" hint overlay when the model carries no
    rows so users opening a fresh / image-less folder don't stare at
    a blank table — they get a one-line cue confirming the folder is
    empty (rather than e.g. broken).
    """

    image_activated = Signal(str)  # emitted on double-click / Enter

    def __init__(self, main_window: ImervueMainWindow):
        super().__init__()
        self._main_window = main_window

        self._model = ImageListModel(defer_presence=True)
        self._model._queue.limit = MAX_THUMBNAIL_WORKERS
        self._model.setParent(self)
        self.setModel(self._model)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSortingEnabled(True)
        # No column sorted until the user clicks one: the rows keep the viewer's order.
        self.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setHighlightSections(False)
        self.setItemDelegate(_RowDelegate(self))

        h = self.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h.setStretchLastSection(True)
        self.setColumnWidth(ImageListModel.COL_THUMB, 64)
        self.setColumnWidth(ImageListModel.COL_LABEL, 70)
        self.setColumnWidth(ImageListModel.COL_RATING, 86)
        self.setColumnWidth(ImageListModel.COL_NAME, 320)
        self.setColumnWidth(ImageListModel.COL_RES, 110)
        self.setColumnWidth(ImageListModel.COL_SIZE, 100)
        self.setColumnWidth(ImageListModel.COL_TYPE, 70)

        self._follow_sort: tuple[int, Qt.SortOrder] | None = None
        h.sortIndicatorChanged.connect(self._cancel_sort_scroll)
        self._model.headerDataChanged.connect(self._cancel_sort_scroll)
        self.verticalScrollBar().valueChanged.connect(self._cancel_sort_scroll)
        self.verticalScrollBar().valueChanged.connect(self._trim_reads)
        self.horizontalScrollBar().valueChanged.connect(self._cancel_sort_scroll)
        self.horizontalScrollBar().valueChanged.connect(self._trim_reads)
        self._model.layoutAboutToBeChanged.connect(self._check_sort_scroll)
        self._model.layoutChanged.connect(self._finish_sort_scroll)
        # A completion can start another read before Qt repaints the new order.
        for change in (self._model.layoutChanged, self._model.rowsInserted,
                       self._model.rowsRemoved, self._model.rowsMoved):
            change.connect(self._trim_reads)
        self.doubleClicked.connect(self._on_activate)

    # --- Public API ---
    def set_paths(self, paths: list[str], metadata_index=None, *,
                  incremental: bool = False) -> None:
        """Reload the list, optionally retaining unchanged rows during a browse refresh."""
        header = self.horizontalHeader()
        column, order = header.sortIndicatorSection(), header.sortIndicatorOrder()
        if incremental:
            self._model.sync_paths(paths, metadata_index, column, order)
            self.viewport().update()
        else:
            self._model.set_paths(paths, metadata_index=metadata_index)
            self._model.sort(column, order)

    def remove_paths(self, paths) -> None:
        """Drop *paths* from the list in place (a delete): no rebuild, no re-sort."""
        self._model.remove_paths(paths)

    def refetch(self, paths) -> None:
        """Read *paths* again: they changed on disk (see :meth:`ImageListModel.refetch`)."""
        self._model.refetch(paths)

    def selected_paths(self) -> list[str]:
        """Return the fully selected paths in the table's current display order."""
        paths, _ = self._selected_paths_and_anchor()
        return paths

    def preview_signatures(self, paths: Set[str]) -> dict[str, FileSignature | None]:
        """Freeze the cached versions for these paths before removing any rows."""
        return self._model._previews.signatures(paths)

    # --- Events ---
    def scrollTo(
        self, index: QModelIndex | QPersistentModelIndex,
        hint: QAbstractItemView.ScrollHint = QAbstractItemView.ScrollHint.EnsureVisible,
    ) -> None:
        """Keep a keyboard move or return from zoom visible when its pending sort finishes."""
        super().scrollTo(index, hint)
        # Qt also scrolls to a temporary neighbour while removing the current row.
        self._follow_sort = None
        if (self._model._busy_column is not None and index == self.currentIndex()
                and self.state() != self.State.CollapsingState):
            self._follow_sort = self._model._sort_state

    def _cancel_sort_scroll(self) -> None:
        self._follow_sort = None

    def _check_sort_scroll(self) -> None:
        if self._follow_sort is None:
            return
        current = self.visualRect(self.currentIndex())
        if not self.isVisible() or not self.viewport().rect().intersects(current):
            self._follow_sort = None

    def _finish_sort_scroll(self) -> None:
        if (self._follow_sort and self._model._busy_column is None
                and self._follow_sort == self._model._sort_state):
            self.scrollTo(self.currentIndex())

    def _trim_reads(self) -> None:
        if not self.isVisible():
            return
        first = self.rowAt(0)
        height = self.viewport().height()
        if first < 0 or height <= 0 or self.columnAt(0) < 0:
            self._model._queue.clear()
            self._model._previews.set_visible()
            return
        rows = self._visible_rows(first, height)
        columns = (self._model.COL_THUMB,)
        if not self._column_visible(self._model.COL_THUMB):
            columns = tuple(c for c in self._model._METADATA_COLUMNS if self._column_visible(c))
        self._model._keep_visible_reads(rows, columns)

    def _visible_rows(self, first: int, height: int) -> range | set[int]:
        end = self._model.rowCount()
        if not self.verticalHeader().sectionsHidden():
            last = self.rowAt(height - 1)
            return range(first, end if last < 0 else min(end, last + 1))
        # Step over displayed sections so a large hidden gap costs one rowAt call.
        rows = set()
        y = 0
        while y < height and 0 <= (i := self.rowAt(y)) < end:
            rows.add(i)
            y = max(y + 1, self.rowViewportPosition(i) + self.rowHeight(i))
        return rows

    def _column_visible(self, column: int) -> bool:
        width = self.columnWidth(column)
        return width > 0 and -width < self.columnViewportPosition(column) < self.viewport().width()

    def hideEvent(self, event) -> None:
        """Stop an unfinished folder scan while the wall or the viewer is active."""
        self._model._queue.paused = True
        self._model._queue.clear()
        self._model._previews.set_visible()
        self._model._pause_metadata_sort(True)
        super().hideEvent(event)

    def showEvent(self, event) -> None:
        """Resume the current sort after any changes made while hidden."""
        super().showEvent(event)
        self._model._queue.paused = False
        self._model._pause_metadata_sort(False)

    def _on_activate(self, index: QModelIndex) -> None:
        path = self._model.path_at(index.row())
        if path:
            self.image_activated.emit(path)

    def mousePressEvent(self, event):  # noqa: N802 - Qt override
        """A left click in the Rating column rates that row by the star it lands on.

        The same star again clears it, as the rating keys do. The click still
        selects the row.
        """
        index = self.indexAt(event.position().toPoint())
        if (event.button() != Qt.MouseButton.LeftButton or not index.isValid()
                or index.column() != ImageListModel.COL_RATING or self._main_window is None):
            return super().mousePressEvent(event)
        rect = self.visualRect(index)
        strip = self.fontMetrics().horizontalAdvance(_STAR_FILLED * _RATING_MAX)
        star = star_at(event.position().x(), rect.center().x(), strip)
        clicked = QPersistentModelIndex(index)
        super().mousePressEvent(event)
        # Qt can defer collapsing a multi-selection until release, when a different
        # photo may already be under the pointer.
        if not event.modifiers() and clicked.isValid() and self.currentIndex() == clicked:
            self._select_row_at(self.currentIndex())
        if clicked.isValid() and (path := self._model.path_at(clicked.row())):
            self._mark_rows(f"rate_{star}", [path], clicked.row(), keyboard=False)

    @staticmethod
    def _reveal_path(path: str) -> None:
        """Open the OS file manager with ``path`` selected, as Show in Explorer does."""
        reveal_or_warn(path)

    def paintEvent(self, event):  # noqa: N802 - Qt override
        """Draw an empty-state hint when the model has no rows.

        Paint after the base class so the hint sits on top of the
        empty viewport. The same widget paints a populated table
        normally — the hint only shows when ``rowCount`` is 0.
        """
        self._trim_reads()
        super().paintEvent(event)
        if self._model.rowCount() > 0:
            return
        from PySide6.QtGui import QPainter, QFont

        lang = language_wrapper.language_word_dict
        msg = lang.get(
            "image_list_empty_hint",
            "No images in this folder",
        )
        painter = QPainter(self.viewport())
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setPen(QColor(muted_text_color()))
            font = QFont(painter.font())
            font.setPointSize(font.pointSize() + 2)
            painter.setFont(font)
            painter.drawText(
                self.viewport().rect(),
                Qt.AlignmentFlag.AlignCenter,
                msg,
            )
        finally:
            painter.end()
