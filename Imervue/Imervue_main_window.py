import logging
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QMenu, QTabWidget,
)

from Imervue.system.qt_timers import call_later
from Imervue.system.app_paths import icon_path as _app_icon_path
from Imervue.system.best_effort import best_effort
from Imervue.gpu_image_view.actions.delete import commit_pending_deletions, pending_delete_actions
from Imervue.gpu_image_view.actions.delete_observation import guard_for
from Imervue.gui.deletion_notice import notify_protected
from Imervue.gui.file_tree_view import _FileTreeView, _next_duplicate_name  # noqa: F401  # _next_duplicate_name re-exported for tests
from Imervue.gui.settings_notice import warn_if_settings_unreadable
from Imervue.gui.trash_failure_notice import finish_pending_commit, offer_permanent_delete
from Imervue.gui.toast import ToastManager
from Imervue.gui.background_jobs import drain_background_jobs
from Imervue.gui.control_tooltips import enable_control_tooltips
from Imervue.gui.tab_sizing import fit_tab_text
from Imervue.plugin.worker_retirement import drain_retiring_workers
from Imervue.image.browser_state import (
    ImageMetadataIndex,
)
from Imervue.integration_guide import _init_plugin_system_example
from Imervue.menu.extra_tools_menu import build_extra_tools_menu
from Imervue.menu.file_menu import build_file_menu
from Imervue.menu.filter_menu import build_filter_menu
from Imervue.menu.language_menu import build_language_menu
from Imervue.menu.modify_menu import build_modify_menu
from Imervue.menu.sort_menu import build_sort_menu
from Imervue.menu.tip_menu import build_tip_menu
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.plugin.plugin_manager import apply_saved_language
from Imervue.user_settings.user_setting_dict import (
    write_user_setting, read_user_setting, user_setting_dict, cancel_pending_save,
)
import weakref
from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.gui.main_window_missing import MainWindowMissingMixin
from Imervue.gui.main_window_folders import MainWindowFoldersMixin
from Imervue.gui.main_window_tabs import MainWindowTabsMixin
from Imervue.gui.main_window_layout import MainWindowLayoutMixin
from Imervue.gui.main_window_docks import MainWindowDocksMixin, make_dock_host
from Imervue.gui.main_window_screens import MainWindowScreensMixin
from Imervue.gui.main_window_views import MainWindowViewsMixin
from Imervue.gui.main_window_status import MainWindowStatusMixin
from Imervue.gui.main_window_browse import MainWindowBrowseMixin
from Imervue.gui.main_window_navigation import MainWindowNavigationMixin
from Imervue.gui.main_window_feature_tabs import MainWindowFeatureTabsMixin
from Imervue.gui.main_window_workspaces import MainWindowWorkspacesMixin

# 拖曳視窗時 moveEvent 連續觸發；停止移動這麼久後才檢查螢幕是否改變。
_SCREEN_ADAPT_DEBOUNCE_MS = 300
# Long enough for the first paint of the window, short enough not to be noticed.
STARTUP_PLUGIN_DELAY_MS = 50


_logger = logging.getLogger("Imervue.main_window")

def _other_live_windows_remain(registry, closing) -> bool:
    """True if any live main window other than *closing* is still registered.

    Pure so the last-window decision behind the ``os._exit`` on close can be
    unit-tested with plain objects (``QApplication.topLevelWidgets`` /
    ``isinstance`` are not fake-friendly)."""
    return any(window is not closing for window in registry)


class ImervueMainWindow(
        MainWindowWorkspacesMixin, MainWindowFeatureTabsMixin, MainWindowNavigationMixin,
        MainWindowLayoutMixin, MainWindowDocksMixin, MainWindowBrowseMixin,
        MainWindowStatusMixin, MainWindowViewsMixin,
        MainWindowScreensMixin, MainWindowTabsMixin, MainWindowFoldersMixin,
        MainWindowMissingMixin, MainWindowFilterMixin, QMainWindow):
    # Every live main window registers here so closeEvent can tell whether it is
    # the LAST one. File -> New Window opens a second instance that shares this
    # closeEvent; without the check, closing any one window ran the app-global
    # plugin unload + os._exit and killed the whole process.
    _live_windows: "weakref.WeakSet[ImervueMainWindow]" = weakref.WeakSet()

    def __init__(self, debug: bool = False):
        super().__init__()
        ImervueMainWindow._live_windows.add(self)

        self.setWindowTitle("Imervue")
        self._set_app_user_model_id()
        # Accept image / folder drops anywhere on the window — not just
        # on the canvas — so artists can drop a file on the file tree
        # or status bar and have it open.
        self.setAcceptDrops(True)

        read_user_setting()
        last_folder = user_setting_dict.get("user_last_folder", "")
        # Opened by _finish_startup, once the window shows and the plugins are in.
        self._startup_folder = last_folder if last_folder and Path(last_folder).is_dir() else ""

        self._init_language_and_icon()

        # ===== 頂層 QTabWidget =====
        # Tab 0: Imervue 主頁面（不可關閉）
        # Tab 1: 修改面板（工具 dock | 圖片 | 調整 dock）
        self._main_tabs = QTabWidget()
        # Keep the wrapper alive; event filters must not reacquire it during dispatch.
        self._workspace_tab_bar = self._main_tabs.tabBar()
        self._main_tabs.setObjectName("workspaceTabs")
        fit_tab_text(self._workspace_tab_bar, self)
        from Imervue.gui.command_palette import open_command_palette
        from Imervue.gui.commands import PaletteButton
        self._main_tabs.setCornerWidget(
            PaletteButton(lambda: open_command_palette(self)), Qt.Corner.TopRightCorner)
        self._main_tabs.setTabsClosable(False)
        self._main_tabs.setMovable(False)
        self.setCentralWidget(self._main_tabs)

        # --------------------------------------------------------
        # Tab 0: Imervue 主頁面 — 巢狀 QMainWindow：檢視器欄在中央，
        # 檔案樹 / 圖片資訊 / 載入問題是它的 dock（見 main_window_docks）。
        # --------------------------------------------------------
        self._browse_window = make_dock_host()
        self._build_file_tree()
        self._browse_window.setCentralWidget(self._build_viewer_column())
        self._build_browse_docks()
        self._build_deep_zoom_chrome()
        self._main_tabs.addTab(self._browse_window, "Imervue")

        self._build_workspace_tabs()
        self._restore_dock_layouts()

        self._build_status_bar()

        self._init_services()
        enable_control_tooltips(self)

        self._restore_startup_geometry()

        # ===== Debug =====
        # Debug 模式下自動關閉
        # Auto close in debug mode
        if debug:
            self.debug_timer = QTimer()
            self.debug_timer.setInterval(10000)
            self.debug_timer.timeout.connect(self.debug_close)
            self.debug_timer.start()

    def _finish_startup(self) -> None:
        """Load the plugins, then open the last folder (so plugins see that first load). Once."""
        if getattr(self, "_startup_finished", False):
            return
        self._startup_finished = True
        _init_plugin_system_example(self)
        if self._startup_folder:
            self._open_startup_folder(self._startup_folder)
        from Imervue.gui.paint_recovery_notice import offer_paint_recovery
        offer_paint_recovery(self)

    def _init_language_and_icon(self) -> None:
        """Language, per-folder state stores and the window / application icon."""
        # 語言支援
        # Language support
        self.language_wrapper = language_wrapper
        # Registers a saved plugin language (Spanish) before any text is built.
        apply_saved_language(user_setting_dict.get("language", "English"))
        # Qt 自己的字串（確定 / 取消、檔案對話框…）也跟著語言走
        from Imervue.system.qt_translations import install_qt_translations
        install_qt_translations(QApplication.instance(), self.language_wrapper.language)
        self._image_metadata_index = ImageMetadataIndex()
        self._folder_view_sessions: dict[str, dict] = dict(
            user_setting_dict.get("folder_view_sessions") or {}
        )
        self._restoring_filter_controls = False

        self.icon_path = _app_icon_path()
        self.icon = QIcon(str(self.icon_path))
        app = QApplication.instance()
        if app is not None and not self.icon.isNull():
            app.setWindowIcon(self.icon)
        self.setWindowIcon(self.icon)

    def _init_services(self) -> None:
        """Toasts, clipboard monitor, menus, What's New, tab shortcuts, folder / screen watching."""
        # ===== Toast 通知 =====
        # Over the central widget, so a message shows on every tab and view.
        self.toast = ToastManager(self)
        # Unhandled exceptions become an error toast instead of only a log line.
        from Imervue.gui.error_notifier import ErrorNotifier
        self._error_notifier = ErrorNotifier(self)

        # ===== 剪貼簿監聽（ShareX 風格 PrintScreen → 註解視窗） =====
        from Imervue.system.clipboard_monitor import ClipboardMonitor
        self.clipboard_monitor = ClipboardMonitor(self)
        self.clipboard_monitor.image_captured.connect(self._on_clipboard_image_captured)

        # ===== 選單列 =====
        self.create_menu()

        # Plugins load once the window is on screen: an ML plugin importing its
        # runtime kept the window from appearing at all until it was done.
        call_later(STARTUP_PLUGIN_DELAY_MS, self, self._finish_startup)

        # ===== What's New 自動彈出（升級後第一次啟動）=====
        # 延遲到主視窗顯示後再跑,避免遮住啟動畫面
        call_later(800, self, self._maybe_show_whats_new)
        # A settings file that could not be read left ratings and tags looking lost.
        call_later(800, self, lambda: warn_if_settings_unreadable(self))

        # ===== 分頁快捷鍵 =====
        # Ctrl+T 新分頁 / Ctrl+W 關閉 / Ctrl+Tab 下一個 / Ctrl+Shift+Tab 上一個。
        # 模仿瀏覽器行為，註冊在 main window 範圍內。資料夾分頁列只在 Imervue
        # 分頁，其他分頁（Paint 的 Ctrl+T 變形、Ctrl+W 關閉畫布分頁）有自己的
        # 同鍵動作；同一視窗兩個同鍵快捷鍵 Qt 視為歧義、兩個都不觸發，所以
        # 離開 Imervue 分頁時停用（_on_main_tab_changed）。
        self._folder_tab_shortcuts = [
            QShortcut(QKeySequence("Ctrl+T"), self, activated=self._new_tab),
            QShortcut(QKeySequence("Ctrl+W"), self, activated=self._close_current_tab),
            QShortcut(QKeySequence("Ctrl+Tab"), self, activated=self._next_tab),
            QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, activated=self._prev_tab),
        ]
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.toggle_browse_mode)
        # The Command Palette key works on every tab but Paint, whose Panel Cutter
        # uses Ctrl+Shift+P (two window shortcuts on one key both stay silent).
        from Imervue.gui.command_palette import open_command_palette
        from Imervue.gui.commands import install_palette_shortcut
        self._palette_shortcut = install_palette_shortcut(
            self, lambda: open_command_palette(self))

        # ===== 資料夾監控 =====
        # Polled, not watched: a change-notification handle on the open folder
        # stops Windows from renaming or moving any folder above it.
        from Imervue.system.folder_poll import FolderPoller
        self._folder_watcher = FolderPoller(self)
        self._folder_watcher.directoryChanged.connect(self._on_watched_folder_changed)
        self._folder_change_events = 0
        self._folder_change_last_path = ""
        self._folder_refresh_timer = QTimer(self)
        self._folder_refresh_timer.setSingleShot(True)
        self._folder_refresh_timer.setInterval(500)  # 去抖動 500ms
        self._folder_refresh_timer.timeout.connect(self._do_folder_refresh)

        # The folder tree is not watched either (see ``_build_file_tree``): it
        # catches up when Imervue comes back to the front, on F5 / Refresh, and
        # when the open folder changes.
        QApplication.instance().applicationStateChanged.connect(self._on_application_state_changed)
        self._follows_app_state = True

        # ===== 拖到別的螢幕 → 視窗與 deep-zoom 圖片自動適配 =====
        # moveEvent 在拖曳期間連續觸發；用單發計時器去抖動，等視窗
        # 「停下來」再檢查是否落在不同螢幕上（見 _adapt_to_current_screen）。
        self._screen_adapt_timer = QTimer(self)
        self._screen_adapt_timer.setSingleShot(True)
        self._screen_adapt_timer.setInterval(_SCREEN_ADAPT_DEBOUNCE_MS)
        self._screen_adapt_timer.timeout.connect(self._adapt_to_current_screen)
        self._last_screen_avail: tuple[int, int, int, int] | None = None
        self._screen_signal_connected = False

    def _restore_startup_geometry(self) -> None:
        """Restore the window geometry and hook screen changes once the window exists."""
        # ===== 還原視窗位置與大小（多螢幕適配） =====
        self._restore_window_geometry()
        # Restoring geometry can jump the window from the primary screen it was
        # born on to a different monitor. Listen for that (and later drags) so
        # the view is re-fitted to the actual screen instead of keeping the
        # first screen's size. Deferred so windowHandle() exists.
        call_later(0, self, self._connect_screen_change_signal)

    # ==========================
    # 選單
    # ==========================
    def create_menu(self):
        # File, Edit, View, Image, Library, Tools, (Plugins), Help.
        build_file_menu(self)
        self._view_menu.addSeparator()
        build_language_menu(self, self._view_menu)
        image_menu, _library, _tools = build_extra_tools_menu(
            self, library_head=self._fill_library_head)
        # Plugin menu is built after plugin system init (in integration_guide.py),
        # and goes before Help.
        build_tip_menu(self)
        # 「修改」— 建立時隱藏，deep zoom 進入時由 viewer 顯示；放在 Image 選單最上方。
        build_modify_menu(self, image_menu)
        # Alt+F, Alt+E … open the top-level menus.
        from Imervue.menu.menu_mnemonics import apply_menu_mnemonics
        apply_menu_mnemonics(self)
        # QMenu hides per-action tooltips by default; enable on every
        # top-level menu so any setToolTip() on its actions surfaces
        # on hover. Walks the bar once at construction time so future
        # builders don't have to remember the flag.
        self._enable_tooltips_on_all_menus()

    def _fill_library_head(self, library) -> None:
        """Collections, Sort and Filter, at the top of the Library menu."""
        from Imervue.menu.file_menu import add_collections_menu
        add_collections_menu(self, library)
        build_sort_menu(self, library)
        build_filter_menu(self, library)

    def _enable_tooltips_on_all_menus(self) -> None:
        """Enable per-action tooltips on every menu of the window.

        Safe to call repeatedly — Qt's ``setToolTipsVisible`` is idempotent.
        The menus are found with ``findChildren``: walking them through
        ``QAction.menu()`` invalidated the cached ``language_menu`` wrapper
        (Imervue/gui/menu_tree.py), which is how plugin languages vanished
        from the Language menu.
        """
        for menu in self.findChildren(QMenu):
            try:
                menu.setToolTipsVisible(True)
            except RuntimeError:
                continue

    # ==========================
    # 狀態列
    # ==========================

    # ---------- Status bar info slots ----------

    # ==========================
    # 檢視模式 (Grid / List)
    # ==========================

    # ==========================
    # 雙圖顯示 (Split / Manga)
    # ==========================

    # ==========================
    # 多螢幕視窗
    # ==========================

    # ==========================
    # 劇場模式 (Theater mode)
    # ==========================

    # ==========================
    # 資料夾監控
    # ==========================

    def _maybe_show_whats_new(self) -> None:
        """Pop up the What's New dialog if the user just upgraded.

        Also runs the onboarding tour on first launch — both checks are
        cheap when not triggered, and we want exactly one auto-popup
        flow at startup so the two play together rather than racing.
        """
        try:
            from Imervue.gui.onboarding_dialog import show_onboarding_if_first_run
            from Imervue.gui.whats_new_dialog import show_whats_new_if_upgraded
        except ImportError:
            return
        from Imervue.user_settings.user_setting_dict import unreadable_settings_file
        if unreadable_settings_file() is not None:
            # The "settings could not be read" warning shows instead: with the
            # defaults loaded, the welcome tour would stack on top of it.
            return
        with best_effort("show onboarding or What's New at startup", _logger):
            shown = show_onboarding_if_first_run(self)
            if not shown:
                show_whats_new_if_upgraded(self)

    def _on_clipboard_image_captured(self, pil_image) -> None:
        """Open the annotation dialog when the clipboard monitor sees a new image."""
        from Imervue.gui.annotation_dialog import open_annotation_for_clipboard_image
        try:
            open_annotation_for_clipboard_image(self, pil_image)
        except Exception:
            import logging
            logging.getLogger("Imervue").exception("clipboard annotation dialog failed")

    def _set_app_user_model_id(self) -> None:
        """Tag the process with an AppUserModelID so Windows shows the
        right icon / groups taskbar entries. Silently no-op everywhere
        else (Linux / macOS lack the ctypes shell32 surface)."""
        self.id = "Imervue"
        try:
            from ctypes import windll
            windll.shell32.SetCurrentProcessExplicitAppUserModelID(self.id)
        except (ImportError, AttributeError):
            pass

    # ==========================
    # 圖片分頁 (Image tabs)
    # ==========================

    # ==========================
    # 拖到別的螢幕 → 自動適配
    # ==========================

    # ==========================
    # 多螢幕視窗位置記憶
    # ==========================

    def closeEvent(self, event):
        import logging
        logging.getLogger("Imervue").info("closeEvent triggered")

        # Paint's unsaved tabs: the teardown below ends in os._exit, so this is
        # the last chance to ask. The workspace is a tab page and never gets a
        # closeEvent of its own.
        paint = getattr(self, "_paint", None)
        if paint is not None and not paint.confirm_close():
            event.ignore()
            return

        puppet = getattr(self, "puppet_workspace", None)
        if puppet is not None and not puppet.confirm_discard_changes():
            event.ignore()
            return

        # Running exports / jobs and unsaved Modify annotations: ask before
        # closing stops or drops them.
        from Imervue.gui.close_guard import confirm_close_work
        last_window = not _other_live_windows_remain(ImervueMainWindow._live_windows, self)
        if not confirm_close_work(self, last_window=last_window):
            event.ignore()
            return

        with best_effort("stop showing unexpected errors", _logger):
            self._error_notifier.detach()
        self._release_for_close()
        self._persist_for_close()

        # Only the LAST main window runs the app-global teardown below. A
        # secondary window (File → New Window) shares this closeEvent; running
        # the app-closing hook + os._exit for it would kill the whole process.
        # Every window loads its own plugin instances, so a secondary window
        # unloads just those; the other windows keep theirs.
        ImervueMainWindow._live_windows.discard(self)
        if _other_live_windows_remain(ImervueMainWindow._live_windows, self):
            if hasattr(self, "plugin_manager"):
                with best_effort("unload this window's plugins", _logger):
                    self.plugin_manager.unload_all()
            event.accept()
            super().closeEvent(event)
            self.deleteLater()
            return

        # This path uses os._exit, so aboutToQuit is not guaranteed to run.
        with best_effort("finish retained background jobs", _logger):
            drain_background_jobs()
        with best_effort("finish retiring dialog workers", _logger):
            drain_retiring_workers()

        # Plugin hook: app closing
        if hasattr(self, "plugin_manager"):
            with best_effort("notify plugins the app is closing and unload them", _logger):
                self.plugin_manager.dispatch_app_closing(self)
                self.plugin_manager.unload_all()

        event.accept()
        super().closeEvent(event)
        # 用 os._exit 直接結束行程，跳過 Python 解釋器關閉階段的 GC。
        # PySide6 在 Windows 上的已知問題：Python shutdown 時 GC 以
        # 不確定順序銷毀 QApplication 與 QWidget，shiboken 和 Qt 對物件
        # 所有權認知不一致 → double-free → heap corruption (0xC0000374)。
        # 所有重要資料（設定、刪除佇列、外掛）都已在上面儲存完畢，
        # 此處不再需要 Python 的正常清理流程。
        import os as _os
        _os._exit(0)

    def _release_for_close(self) -> None:
        """Snapshot the folder session, then stop signals, watchers, workers and GL state.

        Each group is best-effort: a failure skips the rest of its group only.
        """
        # Snapshot the current folder's view state (incl. whether we're in deep
        # zoom) BEFORE any teardown clears the viewer, so relaunching can return
        # to where the user left off instead of always to the tile wall.
        with best_effort("save the folder session", _logger):
            self._save_current_folder_session()

        # --- 斷開分頁切換信號，避免銷毀過程中觸發 ---
        with best_effort("disconnect the tab-change signal", _logger):
            self._main_tabs.currentChanged.disconnect(self._on_main_tab_changed)

        # --- 停止資料夾輪詢與前景切換的通知 ---
        with best_effort("stop polling the open folder", _logger):
            self._folder_watcher.stop()
        with best_effort("cancel the active folder scan", _logger):
            from Imervue.gpu_image_view.images.image_loader import cancel_folder_scan
            cancel_folder_scan(self.viewer)
        if getattr(self, "_follows_app_state", False):
            with best_effort("stop following the application state", _logger):
                QApplication.instance().applicationStateChanged.disconnect(self._on_application_state_changed)
                self._follows_app_state = False

        # --- 等待背景刪除 worker，避免其 QThread 在 view 銷毀時仍在執行 ---
        # (次要視窗走 deleteLater → destroyed-while-running 崩潰；
        #  主視窗走 os._exit → 半途中止 OS 垃圾桶批次)
        with best_effort("stop the file-tree workers", _logger):
            self.tree.shutdown()

        for name in ("puppet_workspace", "pet_workspace", "_video_edit"):
            workspace = getattr(self, name, None)
            if workspace is not None:
                with best_effort(f"shut down {name}", _logger):
                    workspace.shutdown()

        with best_effort("write Rigora settings", _logger):
            from Imervue.system.rigora_integration import flush_rigora_settings
            flush_rigora_settings()

        # --- 安全關閉修改面板 ---
        # A develop edit still waiting for its debounce is written, not dropped.
        with best_effort("store the Modify panel's pending edit", _logger):
            self.modify_panel.flush_pending_recipe()
        with best_effort("disconnect the Modify panel's commits", _logger):
            self.modify_panel.recipe_committed.disconnect()
        with best_effort("destroy the Modify canvas", _logger):
            self.modify_panel._destroy_canvas()
        with best_effort("clear the Modify undo stack", _logger):
            self.modify_panel._undo_stack.clear()

        # --- 安全關閉 OpenGL viewer ---
        with best_effort("free the viewer's GL textures", _logger):
            self.viewer.makeCurrent()
            self.viewer._delete_all_tile_textures()
            self.viewer._clear_deep_zoom()
            self.viewer.doneCurrent()

    def _persist_for_close(self) -> None:
        """Save window geometry and settings, then commit pending deletions (best-effort)."""
        # 儲存視窗位置與大小（在寫入設定之前）
        with best_effort("save the window geometry", _logger):
            self._save_window_geometry()
        with best_effort("save the panel layout", _logger):
            self._save_dock_layouts()

        # 最優先：儲存使用者設定（在任何可能失敗的操作之前）
        # 先取消任何待處理的 debounced save，避免背景 timer 在關閉過程中
        # 與我們的 flush 競爭寫同一個檔案
        with best_effort("cancel the pending settings save", _logger):
            cancel_pending_save()
        with best_effort("write the user settings", _logger):
            write_user_setting()

        with best_effort("finish the running deletion commit", _logger):
            finish_pending_commit(self)
        with best_effort("commit pending deletions", _logger):
            guard = guard_for(pending_delete_actions(self.viewer.undo_stack))
            try:
                failed = commit_pending_deletions(self.viewer, guard=guard)
                offer_permanent_delete(self, failed, guard=guard)
            finally:
                if guard is not None:
                    notify_protected(self, guard.protected, closing=True)

    @classmethod
    def debug_close(cls) -> None:
        """Debug 模式下強制退出 / Force exit in debug mode"""
        sys.exit(0)


if __name__ == "__main__":
    from Imervue.system.log_setup import setup_logging
    setup_logging()

    # HiDPI 支援
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = ImervueMainWindow()
    # 視窗位置由 _restore_window_geometry() 在 __init__ 中自動還原
    sys.exit(app.exec())
