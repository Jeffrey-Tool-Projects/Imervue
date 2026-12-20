"""Tab moves through each dialog in reading order: down a column, then to the next column.

Qt's focus chain follows the order widgets are created, which usually matches
the layout; a widget added out of order makes Tab jump back up the dialog.
Moving to a column on the right may go back up — that is how two side-by-side
panels read — but inside a column Tab must never go back up.
"""
from __future__ import annotations

import importlib

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QAbstractScrollArea, QWidget

# Dialogs that build without a window; each is checked on its own.
_DIALOGS = (
    "advanced_filter_dialog.AdvancedFilterDialog", "bookmark_dialog.BookmarkDialog",
    "cache_maintenance_dialog.CacheMaintenanceDialog",
    "calendar_view_dialog.CalendarViewDialog", "contact_sheet_dialog.ContactSheetDialog",
    "culling_dialog.CullingDialog", "dual_pane_dialog.DualPaneDialog",
    "external_editors_settings.ExternalEditorsDialog", "focus_stack_dialog.FocusStackDialog",
    "hdr_merge_dialog.HdrMergeDialog", "hierarchical_tags_dialog.HierarchicalTagsDialog",
    "keyword_vocabulary_dialog.KeywordVocabularyDialog",
    "library_search_dialog.LibrarySearchDialog", "macro_manager_dialog.MacroManagerDialog",
    "overwrite_journal_dialog.OverwriteJournalDialog", "panorama_dialog.PanoramaDialog",
    "preferences_dialog.PreferencesDialog", "print_layout_dialog.PrintLayoutDialog",
    "profiles_dialog.ProfilesDialog", "slideshow_mp4_dialog.SlideshowMp4Dialog",
    "smart_albums_dialog.SmartAlbumsDialog", "stack_blend_dialog.StackBlendDialog",
    "tag_filter_dialog.TagFilterDialog", "test_charts_dialog.TestChartsDialog",
    "watch_folder_dialog.WatchFolderDialog", "web_gallery_dialog.WebGalleryDialog",
    "workspace_dialog.WorkspaceDialog",
)
# Moving up by less than this (a row's height difference) is not a jump back.
_ROW_SLACK = 8


def tab_stops(dialog: QWidget) -> list[QWidget]:
    """The widgets Tab visits in *dialog*, in order."""
    stops, widget = [], dialog.nextInFocusChain()
    while widget is not dialog and len(stops) < 500:
        if (widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.isVisibleTo(dialog)
                and widget.isEnabled()):
            stops.append(widget)
        widget = widget.nextInFocusChain()
    return stops


def _scrolled(dialog: QWidget, widget: QWidget) -> bool:
    """Inside a scroll area, where the position is in its content, not on screen."""
    parent = widget.parentWidget()
    while parent is not None and parent is not dialog:
        if isinstance(parent, QAbstractScrollArea):
            return True
        parent = parent.parentWidget()
    return False


def back_jumps(dialog: QWidget, stops: list[QWidget]) -> list[tuple[str, str]]:
    """Steps that go back up the dialog without moving to a column on the right."""
    jumps = []
    for before, after in zip(stops, stops[1:], strict=False):
        if _scrolled(dialog, before) or _scrolled(dialog, after):
            continue
        a = before.mapTo(dialog, QPoint(0, 0))
        b = after.mapTo(dialog, QPoint(0, 0))
        if b.y() + _ROW_SLACK < a.y() and b.x() <= a.x():
            jumps.append((type(before).__name__, type(after).__name__))
    return jumps


@pytest.mark.parametrize("dotted", _DIALOGS)
def test_tab_follows_reading_order(qapp, dotted):
    module_name, class_name = dotted.rsplit(".", 1)
    cls = getattr(importlib.import_module(f"Imervue.gui.{module_name}"), class_name)
    try:
        dialog = cls(None)
    except TypeError:
        dialog = cls()
    try:
        dialog.show()
        qapp.processEvents()
        stops = tab_stops(dialog)
        assert stops
        assert back_jumps(dialog, stops) == []
    finally:
        dialog.close()
        dialog.deleteLater()


def test_a_jump_back_in_the_same_column_is_caught(qapp):
    from PySide6.QtWidgets import QPushButton, QVBoxLayout
    dialog = QWidget()
    try:
        layout = QVBoxLayout(dialog)
        top, bottom = QPushButton("top"), QPushButton("bottom")
        layout.addWidget(top)
        layout.addWidget(bottom)
        QWidget.setTabOrder(bottom, top)                # Tab goes bottom → top
        dialog.show()
        qapp.processEvents()
        assert back_jumps(dialog, [bottom, top]) == [("QPushButton", "QPushButton")]
        assert back_jumps(dialog, [top, bottom]) == []
    finally:
        dialog.deleteLater()
