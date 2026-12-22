"""Widget layout of the main window.

File tree, viewer column, image tab bar, view stack, workspace tabs and status bar.

``MainWindowLayoutMixin`` holds the ``_build_*`` methods ``ImervueMainWindow``'s
constructor calls to create its widgets; each stores the widgets it creates on
the window and returns the container it built.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFileSystemModel, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QProgressBar,
    QStackedWidget, QStatusBar, QTabBar, QVBoxLayout, QWidget,
)

from Imervue.gui.exif_sidebar import ExifSidebar
from Imervue.gui.file_tree_sort import FileTreeSortProxy
from Imervue.gui.file_tree_view import _FileTreeView
from Imervue.gui.folder_thumbnail_model import DEFAULT_ICON_SIZE, FolderThumbnailModel
from Imervue.gui.main_window_docks import CanvasHost, make_dock_host
from Imervue.gui.tab_sizing import fit_tab_text
from Imervue.image.formats import VIEWER_EXTENSIONS
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.ui_scale import scaled_px
from Imervue.user_settings.user_setting_dict import user_setting_dict


def _paint_autosaves_pending() -> bool:
    """Whether a crashed Paint session left autosaves to offer back at launch."""
    from Imervue.paint.auto_save import pending_recovery_snapshots
    try:
        return bool(pending_recovery_snapshots())
    except OSError:
        return False


class MainWindowLayoutMixin:
    """The main window's widget builders, mixed into ``ImervueMainWindow``."""

    _paint = None   # the Paint tab's workspace, built on first use

    @property
    def paint_workspace(self):
        """The Paint tab's workspace, built the first time anything asks for it.

        Building it took about 0.4 s of every launch (measured without a profiler,
        2026-09-26), so the tab starts as an empty page and a session that never
        paints never pays for it.
        """
        if self._paint is None:
            from Imervue.paint.paint_workspace import PaintWorkspace
            self._paint = PaintWorkspace(parent=self._paint_page)
            self._paint_page.layout().addWidget(self._paint)
        return self._paint

    def _build_file_tree(self) -> None:
        """File tree of tab 0: filtered model, view, sort and search controls."""
        # ===== 左側檔案樹 =====
        # FolderThumbnailModel 供縮圖與檔案系統存取；FileTreeSortProxy 供
        # 具名排序鍵（含 QFileSystemModel 沒有欄位的「建立日期」），並轉發
        # QFileSystemModel 介面，所以其餘程式照舊把它當檔案系統 model 用。
        source = FolderThumbnailModel()
        # No change notifications: a watched folder cannot have the folders above
        # it renamed or moved on Windows. The tree is refreshed instead
        # (``_FileTreeView.refresh``).
        source.setOption(QFileSystemModel.Option.DontWatchForChanges, True)
        self.model = FileTreeSortProxy(source)
        # 只篩選圖片格式 + 資料夾，隱藏不符合的檔案
        self.model.setNameFilters([f"*{ext}" for ext in sorted(VIEWER_EXTENSIONS)])
        self.model.setNameFilterDisables(False)

        # 設定起始路徑：有上次資料夾就用，否則從根開始
        last_folder = user_setting_dict.get("user_last_folder", "")
        start_path = last_folder if last_folder and Path(last_folder).is_dir() else ""

        self.tree = _FileTreeView(self)
        self.tree.setModel(self.model)
        self.tree.set_thumbnail_size(
            user_setting_dict.get("tree_thumbnail_size", DEFAULT_ICON_SIZE))
        self.tree.set_root_path(start_path)
        # 只顯示「名稱」欄，隱藏大小/類型/日期（省掉大量 stat() 呼叫）
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        # As wide as the panel: a fixed width kept a scroll bar under the list.
        # A name cut short shows in full in its tooltip.
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.setUniformRowHeights(True)
        self.tree.setAnimated(False)
        self.tree.clicked.connect(self.on_file_clicked)
        self.tree.search_path_activated.connect(self.preview_search_result)
        self.tree.open_requested.connect(self.open_and_focus_viewer)
        self.tree.parent_requested.connect(self.open_parent_folder)

        self.tree_search = QLineEdit()
        self.tree_search.setClearButtonEnabled(True)
        self.tree_search.setPlaceholderText(
            language_wrapper.language_word_dict.get(
                "tree_search_placeholder", "Search file tree...",
            ),
        )
        self.tree_search.textChanged.connect(self.tree.set_search_text)

        self._tree_panel = QWidget()
        # A dock squeezed below this cut the search box and the names to nothing.
        self._tree_panel.setMinimumWidth(scaled_px(160))
        tree_layout = QVBoxLayout(self._tree_panel)
        gap = scaled_px(4)
        tree_layout.setContentsMargins(gap, gap, gap, gap)
        tree_layout.setSpacing(gap)
        tree_layout.addWidget(self.tree_search)
        tree_layout.addWidget(self.tree.create_search_controls())
        tree_layout.addWidget(self.tree.create_sort_controls())
        tree_layout.addWidget(self.tree)
        # One column, sorted by the controls above it: its heading said only "Name".
        self.tree.setHeaderHidden(True)

        # 目錄載入完成後確保樹狀圖更新
        self.model.directoryLoaded.connect(self._on_directory_loaded)

    def _build_viewer_column(self):
        """Viewer column of tab 0: image tabs, location row, filter row, viewer and view stack."""
        # ===== 右側 GPU Viewer + Label =====
        right_widget = QWidget()
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_widget.setLayout(right_layout)

        right_layout.addWidget(self._build_image_tab_bar())

        right_layout.addWidget(self._build_location_row())
        right_layout.addWidget(self._build_filter_row())

        from Imervue.gpu_image_view.gpu_image_view import GPUImageView
        self.viewer = GPUImageView(main_window=self)
        self._browse_controls.show_size(self.viewer.thumbnail_size)
        from Imervue.gui.browser_empty_state import BrowserEmptyState
        from Imervue.menu.file_menu import open_folder
        self._browse_empty_state = BrowserEmptyState(
            self.viewer, open_folder=lambda: open_folder(self),
            clear_filters=self._reset_image_filters,
            filter_active=lambda: any(self._filter_state().values()),
            folder_open=lambda: not self.breadcrumb.isHidden())

        self.exif_sidebar = ExifSidebar(self)

        right_layout.addWidget(self._build_view_stack(), stretch=1)

        from Imervue.gui.image_issue_panel import ImageIssuePanel
        self.image_issue_panel = ImageIssuePanel(self)

        self.viewer.on_filename_changed = self._on_viewer_filename_changed
        return right_widget

    def _build_location_row(self) -> QWidget:
        """One row: the folder's path, the open photo's name, thumbnail size and grid / list.

        The Deep Zoom panel toggles join it at both ends (``_build_deep_zoom_chrome``).
        """
        # ===== 麵包屑路徑列 =====
        from Imervue.gui.breadcrumb_bar import BreadcrumbBar
        from Imervue.gui.browse_controls import BrowseControls
        from Imervue.gui.main_window_status import ElidedLabel
        self.breadcrumb = BreadcrumbBar(self)
        self.filename_label = ElidedLabel()
        self.filename_label.setObjectName("currentFilename")
        self.filename_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._browse_controls = BrowseControls()
        self._browse_controls.size_chosen.connect(self.change_tile_size)
        self._browse_controls.mode_chosen.connect(self.set_browse_mode)
        self._filename_row = QWidget()
        row = QHBoxLayout(self._filename_row)
        side, edge = scaled_px(6), scaled_px(2)
        row.setContentsMargins(side, edge, side, edge)
        row.setSpacing(scaled_px(2))
        row.addWidget(self.breadcrumb)
        row.addWidget(self.filename_label, stretch=1)
        row.addWidget(self._browse_controls)
        return self._filename_row

    def _build_deep_zoom_chrome(self) -> None:
        """Deep Zoom folds the side docks and the filter row into icon buttons by the path."""
        from Imervue.gui.deep_zoom_chrome import (
            PANEL_FILTERS, PANEL_FOLDERS, PANEL_INFO, DeepZoomChrome,
        )
        lang = language_wrapper.language_word_dict
        tips = {
            PANEL_FOLDERS: lang.get("deep_zoom_toggle_folders", "Show or hide the Folders panel"),
            PANEL_FILTERS: lang.get("deep_zoom_toggle_filters", "Show or hide the filter bar"),
            PANEL_INFO: lang.get("deep_zoom_toggle_info", "Show or hide the Image Info panel"),
        }
        self._deep_zoom_chrome = DeepZoomChrome(
            {PANEL_FOLDERS: self._tree_dock, PANEL_FILTERS: self._filter_bar,
             PANEL_INFO: self._info_dock},
            tips, self._deep_zoom_chrome_wanted, parent=self,
            on_folded=self._on_deep_zoom_folded)
        buttons = self._deep_zoom_chrome.buttons
        row = self._filename_row.layout()
        row.insertWidget(0, buttons[PANEL_FOLDERS])
        row.insertWidget(1, buttons[PANEL_FILTERS])
        row.addWidget(buttons[PANEL_INFO])
        self._view_stack.currentChanged.connect(self._deep_zoom_chrome.schedule_sync)

    def _deep_zoom_chrome_wanted(self) -> bool | None:
        """Fold the panels in Deep Zoom; ``None`` while theater mode owns them."""
        if self.is_theater_mode():
            return None
        viewer = self.viewer
        in_deep_zoom = any(getattr(viewer, name, None) is not None for name in (
            "deep_zoom", "_deep_zoom_path", "_deep_zoom_loading"))
        return in_deep_zoom and self._view_stack.currentWidget() is viewer

    def _build_image_tab_bar(self) -> QTabBar:
        """Browser-style bar of the open deep-zoom images; returns it for the layout."""
        # ===== 圖片分頁 (Browser-style tab bar) =====
        # 每個分頁 = 一張目前開啟的 deep-zoom 圖片。分頁列常駐顯示，
        # 切換分頁會觸發 ``load_deep_zoom_image`` 到對應路徑。
        # Tile grid / 資料夾瀏覽時分頁狀態保持不動，僅在 deep zoom 時同步。
        self._image_tabs: list[dict] = []  # [{"path": str, "title": str}, ...]
        self._tab_switching: bool = False  # re-entrancy guard

        self._tab_bar = QTabBar()
        self._tab_bar.setTabsClosable(True)
        self._tab_bar.setMovable(True)
        self._tab_bar.setExpanding(False)
        fit_tab_text(self._tab_bar, self)
        self._tab_bar.setElideMode(Qt.TextElideMode.ElideMiddle)
        self._tab_bar.setDocumentMode(True)
        self._tab_bar.currentChanged.connect(self._on_tab_changed)
        self._tab_bar.tabCloseRequested.connect(self._on_tab_close)
        self._tab_bar.tabMoved.connect(self._on_tab_moved)
        self._tab_bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tab_bar.customContextMenuRequested.connect(self._on_tab_context_menu)
        return self._tab_bar

    def _build_view_stack(self) -> QStackedWidget:
        """Grid / list / dual view stack; returns it for the viewer column."""
        # ===== 檢視模式堆疊 (Grid/List/Dual) =====
        # viewer 在 index 0，ImageListView 在 index 1，DualImageView 在 index 2。
        from Imervue.gui.image_list_view import ImageListView
        from Imervue.gui.dual_image_view import DualImageView
        self.image_list_view = ImageListView(self)
        self.image_list_view.image_activated.connect(self._on_list_activated)

        self.dual_view = DualImageView(self)
        self.dual_view.closed.connect(self._on_dual_closed)

        self._view_stack = QStackedWidget()
        self._view_stack.addWidget(self.viewer)          # 0: viewer
        self._view_stack.addWidget(self.image_list_view)   # 1: list
        self._view_stack.addWidget(self.dual_view)         # 2: dual
        self._browse_mode: str = "grid"  # "grid" | "list"
        self._dual_active: bool = False
        self._pre_dual_mode: str = "grid"
        return self._view_stack


    def _build_workspace_tabs(self) -> None:
        """Tabs 1-3: Modify panel, Paint and Video Edit, plus the tab-bar key filter."""
        # Tab 1: 修改面板 — 工具 dock | 圖片 | 調整 dock
        # --------------------------------------------------------
        from Imervue.gui.develop_panel import DevelopPanel
        lang = language_wrapper.language_word_dict
        self.modify_panel = DevelopPanel(self.viewer)
        self.modify_panel.recipe_committed.connect(
            self.viewer._on_recipe_committed,
        )
        self.modify_panel.use_undo_stack(self.viewer.undo_manager)

        # 巢狀 QMainWindow：中央的 CanvasHost 在綁定圖片時換上 AnnotationCanvas，
        # 並永遠拿到兩側 dock 剩下的寬度；主檢視器留在 Imervue 分頁。
        self._modify_window = make_dock_host()
        self._modify_canvas_host = CanvasHost(
            lang.get("modify_no_image", "Open an image in the Imervue tab to edit it here."),
            on_browse=lambda: self._main_tabs.setCurrentIndex(0))
        self._modify_window.setCentralWidget(self._modify_canvas_host)
        # 左 dock：註解工具 + 方向；右 dock：繪圖屬性 + 顯影滑桿 + 重設。
        self._build_modify_docks(
            self.modify_panel.build_left_panel(), self.modify_panel.build_right_panel())

        self._main_tabs.addTab(
            self._modify_window,
            lang.get("modify_menu_title", "Modify"),
        )

        # --------------------------------------------------------
        # Tab 2: Paint workspace — full-featured painting surface, built on
        # first use (see ``paint_workspace``). Autosaves from a crashed
        # session are still offered at launch, as they always were.
        # --------------------------------------------------------
        self._paint_page = QWidget()
        QVBoxLayout(self._paint_page).setContentsMargins(0, 0, 0, 0)
        self._main_tabs.addTab(
            self._paint_page,
            lang.get("paint_tab_title", "Paint"),
        )
        if _paint_autosaves_pending():
            _ = self.paint_workspace

        # --------------------------------------------------------
        # Tab 3: Video Edit, built on first use. Puppet and Desktop Pet are
        # opened from Tools > Workspaces (see ``main_window_feature_tabs``).
        # --------------------------------------------------------
        self._build_feature_tabs()

        self._main_tabs.currentChanged.connect(self._on_main_tab_changed)
        # On the Modify / Paint tabs, Left/Right should page images (like
        # DeepZoom) instead of the tab bar's default "switch tab". Filter the
        # tab bar's key events — it is the widget that holds focus after a tab
        # click and consumes the arrows.
        self._workspace_tab_bar.installEventFilter(self)

    def _build_status_bar(self) -> None:
        """Status bar with its info slots and the VRAM pressure indicator."""
        # ===== 狀態列 =====
        self._status_bar = QStatusBar()
        edge = scaled_px(8)
        self._status_bar.setContentsMargins(edge, 0, edge, 0)
        self.setStatusBar(self._status_bar)
        from Imervue.gui.main_window_status import StatusMessage, ViewerStatusFields
        self._status_label = StatusMessage()
        self._progress_bar = QProgressBar()
        self._progress_bar.setMaximumWidth(scaled_px(180))
        self._progress_bar.setMinimumWidth(scaled_px(64))
        # The message beside it gives the count; a percentage on the bar was unreadable.
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setFixedHeight(scaled_px(8))
        self._progress_bar.setVisible(False)
        self._progress_hide_timer = QTimer(self)
        self._progress_hide_timer.setSingleShot(True)
        self._progress_hide_timer.setInterval(800)
        self._progress_hide_timer.timeout.connect(self._hide_progress)
        # Permanent-side info slots: index · resolution · size · zoom · cursor
        # These are only populated by the viewer; empty strings keep the
        # separators from showing up when nothing is loaded yet.
        self._status_info_index = QLabel("")
        self._status_info_resolution = QLabel("")
        self._status_info_size = QLabel("")
        self._status_info_zoom = QLabel("")
        self._status_info_cursor = QLabel("")
        self._status_info_label = QLabel("")  # Colour-label chip
        for lbl in (
                self._status_info_index, self._status_info_resolution,
                self._status_info_size, self._status_info_zoom,
                self._status_info_cursor,
        ):
            lbl.setStyleSheet(f"padding: 0 {scaled_px(6)}px;")
            lbl.setEnabled(False)   # the palette's muted text, in any theme
        self._status_fields = ViewerStatusFields(
            self._status_info_label, self._status_info_index, self._status_info_zoom,
            self._status_info_resolution, self._status_info_size, self._status_info_cursor,
        )
        self._status_bar.addWidget(self._status_label, stretch=1)
        self._status_bar.addPermanentWidget(self._status_fields)
        tabs = getattr(self, "_main_tabs", None)
        if tabs is not None:
            tabs.currentChanged.connect(
                lambda index: self._status_fields.setVisible(index == 0))
            self._status_fields.setVisible(tabs.currentIndex() == 0)
        # VRAM tile-cache pressure indicator — green / yellow / red
        # dot + percentage. Polls the viewer; click clears the cache.
        from Imervue.gpu_image_view.memory_pressure import (
            MemoryPressureIndicator,
        )
        self._memory_pressure = MemoryPressureIndicator(
            source=self._collect_memory_pressure,
            clear_cache=self._on_memory_pressure_clear,
        )
        self._status_bar.addPermanentWidget(self._memory_pressure)
        self._status_bar.addPermanentWidget(self._progress_bar)
        from Imervue.gui.job_indicator import install_job_indicator
        self._job_indicator = install_job_indicator(self)
