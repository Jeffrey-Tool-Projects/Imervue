"""The main window's on-demand workspace tabs: Video Edit, Puppet and Desktop Pet.

Video Edit is a fixed tab after Paint whose workspace is built the first time
the tab is opened. Puppet and Desktop Pet are not tabs at startup: **Extra
Tools > Workspaces** adds one (:meth:`open_puppet_tab`,
:meth:`open_desktop_pet_tab`), builds its workspace and shows it. Their tabs
carry a close button that only takes the tab away: the workspace, its unsaved
puppet and a running desktop pet stay, and the menu brings the same tab back.
A pet set to show on launch has its workspace built at startup without a tab.
``ImervueMainWindow`` mixes these methods in.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStyle, QTabBar, QToolButton, QVBoxLayout, QWidget

from Imervue.gui import optional_tabs
from Imervue.multi_language.language_wrapper import language_wrapper

CLOSE_BUTTON_NAME = "featureTabCloseButton"


def _blank_page() -> QWidget:
    page = QWidget()
    QVBoxLayout(page).setContentsMargins(0, 0, 0, 0)
    return page


def video_tab_title(base: str, percent: int) -> str:
    """The Video Edit tab text: "<base> 42%" while an export runs (``percent`` >= 0)."""
    return f"{base} {percent}%" if percent >= 0 else base


class MainWindowFeatureTabsMixin:
    """On-demand workspace tabs of the main window; see the module docstring."""

    def _build_feature_tabs(self) -> None:
        """Add the Video Edit tab; prepare Puppet and Desktop Pet without adding their tabs."""
        lang = language_wrapper.language_word_dict
        self._video_page = _blank_page()
        self._video_edit = None
        self._main_tabs.addTab(self._video_page, lang.get("video_edit_tab_title", "Video Edit"))
        self.puppet_workspace = None
        self.pet_workspace = None
        self._pet_tray = None
        self._puppet_page = None
        self._pet_page = None
        if optional_tabs.pet_shows_on_launch():
            self._pet_page = _blank_page()
            self._build_pet_workspace()

    # ------------------------------------------------------------------
    # Video Edit
    # ------------------------------------------------------------------
    @property
    def video_edit_workspace(self):
        """The Video Edit workspace, built in its tab the first time it is asked for."""
        if self._video_edit is None:
            from Imervue.video_edit.workspace import VideoEditWorkspace
            self._video_edit = VideoEditWorkspace(
                self._video_page, current_video=self._viewer_current_path)
            self._video_page.layout().addWidget(self._video_edit)
            self._video_edit.export_progress.connect(self._show_video_export_progress)
        return self._video_edit

    def _show_video_export_progress(self, percent: int) -> None:
        """Show a running export's percentage on the Video Edit tab, so it is seen from any tab."""
        index = self._main_tabs.indexOf(self._video_page)
        if index < 0:
            return
        base = getattr(self, "_video_tab_title", None)
        if base is None:
            base = self._video_tab_title = self._main_tabs.tabText(index)
        self._main_tabs.setTabText(index, video_tab_title(base, percent))

    def _viewer_current_path(self) -> str | None:
        """The file the viewer has open in Deep Zoom, or None on the thumbnail wall."""
        viewer = self.viewer
        images = viewer.model.images
        if viewer.tile_grid_mode or not 0 <= viewer.current_index < len(images):
            return None
        return images[viewer.current_index]

    def edit_video(self, path: str) -> None:
        """Open *path* in the Video Edit tab (right-click "Edit Video", or a drop on that tab)."""
        self._main_tabs.setCurrentWidget(self._video_page)
        workspace = self.video_edit_workspace
        if workspace.source != str(path):
            workspace.load(str(path))

    def video_tab_is_current(self) -> bool:
        """Whether the Video Edit tab is the one showing."""
        return self._main_tabs.currentWidget() is self._video_page

    def _on_video_tab_shown(self) -> None:
        """Build the workspace, and pick up the viewer's video when nothing is loaded yet."""
        workspace = self.video_edit_workspace
        if workspace.source is None:
            from Imervue.image.video_frames import is_video_path
            path = self._viewer_current_path()
            if path and is_video_path(path):
                workspace.load(path)

    def _pause_video_edit(self) -> None:
        if self._video_edit is not None:
            self._video_edit.pause()

    # ------------------------------------------------------------------
    # Puppet and Desktop Pet
    # ------------------------------------------------------------------
    def open_puppet_tab(self) -> None:
        """Show the Puppet tab, adding it and building its workspace when needed."""
        if self._puppet_page is None:
            self._puppet_page = _blank_page()
        lang = language_wrapper.language_word_dict
        self._show_feature_tab(self._puppet_page, lang.get("puppet_tab_title", "Puppet"))
        if self.puppet_workspace is None:
            self._build_puppet_workspace()

    def open_desktop_pet_tab(self) -> None:
        """Show the Desktop Pet tab, adding it and building its workspace when needed."""
        if self._pet_page is None:
            self._pet_page = _blank_page()
        lang = language_wrapper.language_word_dict
        self._show_feature_tab(self._pet_page, lang.get("desktop_pet_tab_title", "Desktop Pet"))
        if self.pet_workspace is None:
            self._build_pet_workspace()

    def _show_feature_tab(self, page: QWidget, title: str) -> None:
        """Make ``page`` the current tab, appending it with a close button if it is not a tab."""
        tabs = self._main_tabs
        index = tabs.indexOf(page)
        if index < 0:
            index = tabs.addTab(page, title)
            tabs.tabBar().setTabButton(
                index, QTabBar.ButtonPosition.RightSide, self._close_button(page))
        tabs.setCurrentIndex(index)

    def _close_button(self, page: QWidget) -> QToolButton:
        button = QToolButton()
        button.setObjectName(CLOSE_BUTTON_NAME)
        button.setAutoRaise(True)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setIcon(button.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton))
        button.setToolTip(language_wrapper.language_word_dict.get(
            "feature_tab_close", "Close this tab (reopen it from Extra Tools > Workspaces)"))
        button.clicked.connect(lambda: self.close_feature_tab(page))
        return button

    def close_feature_tab(self, page: QWidget | None) -> None:
        """Take ``page``'s tab away; its workspace stays, so reopening it loses nothing."""
        if page is None:
            return
        index = self._main_tabs.indexOf(page)
        if index >= 0:
            self._main_tabs.removeTab(index)

    def _build_optional_tab_on_open(self, index: int) -> None:
        """Build the Puppet, Desktop Pet or Video Edit workspace when its tab is first opened."""
        page = self._main_tabs.widget(index)
        if page is None:
            return
        if page is self._video_page:
            self._on_video_tab_shown()
            return
        self._pause_video_edit()
        if page is self._puppet_page and self.puppet_workspace is None:
            self._build_puppet_workspace()
        elif page is self._pet_page and self.pet_workspace is None:
            self._build_pet_workspace()

    def _build_puppet_workspace(self) -> None:
        """The Puppet tab's 2D rigged-puppet workspace, in its page."""
        if not optional_tabs.prepare_workspace(self._puppet_page, self._on_rigora_installed):
            return
        from rigora.puppet import PuppetWorkspace
        self.puppet_workspace = PuppetWorkspace(parent=self._puppet_page)
        self._puppet_page.layout().addWidget(self.puppet_workspace)

    def _build_pet_workspace(self) -> None:
        """The Desktop Pet tab's control panel, its tray icon, and the plugins' pet hooks.

        The tab body is the control panel; the character lives in a separate
        top-level window. The tray icon lets the user show or hide the pet
        without finding the tab, and exists only where the platform has a tray.
        """
        if not optional_tabs.prepare_workspace(self._pet_page, self._on_rigora_installed):
            return
        from rigora.desktop_pet import PetTrayIcon, PetWorkspace
        self.pet_workspace = PetWorkspace(parent=self._pet_page)
        self._pet_page.layout().addWidget(self.pet_workspace)
        if PetTrayIcon.is_available():
            self._pet_tray = PetTrayIcon(self.pet_workspace, parent=self)
            self.pet_workspace.attach_tray(self._pet_tray)
            self._pet_tray.show()
        manager = getattr(self, "plugin_manager", None)
        if manager is not None:
            manager.connect_pet_hooks()

    def _on_rigora_installed(self) -> None:
        """Replace each opened tab's install notice with its workspace after an install."""
        for page, workspace, build in (
                (self._puppet_page, "puppet_workspace", self._build_puppet_workspace),
                (self._pet_page, "pet_workspace", self._build_pet_workspace),
        ):
            if page is None:
                continue
            optional_tabs.clear_install_notice(page)
            if getattr(self, workspace, None) is None:
                build()
