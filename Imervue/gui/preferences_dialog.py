"""Application preferences dialog.

Centralised dialog for runtime-tunable user options that don't fit any
domain-specific dialog. Currently exposes:

* **VRAM tile-cache limit** — overrides the auto-detected GPU memory budget.
* UI scale, theme and the deep-zoom browsing aids.
* **Optional tabs** — Puppet and Desktop Pet; a tab that is off is not loaded.

The dialog persists changes through ``user_setting_dict`` + ``schedule_save``
so they round-trip across restarts. A restart is required for the VRAM limit
to take effect because it is consumed during ``GPUImageView.initializeGL``.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QApplication,
    QFormLayout,
    QFrame,
    QGroupBox,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Imervue.gpu_image_view.review_advance import ADVANCE_AFTER_MARK
from Imervue.gui.muted_text import hint_style
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.best_effort import best_effort
from Imervue.system.themes import DEFAULT_THEME_NAME, list_themes, theme_label
from Imervue.system.ui_scale import (
    UI_SCALE_DEFAULT_PERCENT,
    UI_SCALE_MAX_PERCENT,
    UI_SCALE_MIN_PERCENT,
    UI_SCALE_STEP_PERCENT,
)
from Imervue.user_settings.user_setting_dict import (
    schedule_save,
    user_setting_dict,
)

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow

VRAM_MIN_MB = 256
VRAM_MAX_MB = 8192
VRAM_DEFAULT_MB = 1536  # 1.5 GB conservative fallback
VRAM_STEP_MB = 128

# Style sheet for the dim "hint" labels under each tunable —
# centralised so a single edit recolours every hint.
def _hint_label_style() -> str:
    """Small grey text, sized for the UI scale in effect when the dialog is built."""
    return hint_style(11)


class PreferencesDialog(QDialog):
    """Modal preferences dialog editing values in ``user_setting_dict``."""

    def __init__(self, parent: ImervueMainWindow | None = None):
        super().__init__(parent)
        lang = language_wrapper.language_word_dict
        self.setWindowTitle(lang.get("preferences_title", "Preferences"))
        self.setModal(True)
        self.resize(self.sizeHint())

        layout = QVBoxLayout(self)
        self._search = QLineEdit()
        self._search.setPlaceholderText(lang.get("preferences_search", "Search settings…"))
        self._search.setClearButtonEnabled(True)
        layout.addWidget(self._search)
        find = QShortcut(QKeySequence.StandardKey.Find, self)
        find.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        find.activated.connect(self._focus_search)
        self._sections: list[tuple[QGroupBox, QFormLayout]] = []
        self._scroll = self._build_sections()
        layout.addWidget(self._scroll, 1)
        self._search.textChanged.connect(self._filter_sections)
        layout.addWidget(self._build_button_box())
        # The theme applies as it is picked; Cancel puts the one in use back.
        self._theme_at_open = str(self._theme_combo.currentData())
        self._theme_combo.currentIndexChanged.connect(self._preview_theme)

    def sizeHint(self) -> QSize:
        """Leave room for the window frame on small displays."""
        preferred = QSize(700, 620)
        screen = self.screen()
        if screen is not None:
            return preferred.boundedTo(screen.availableGeometry().size() * 0.9)
        return preferred

    def _build_sections(self) -> QScrollArea:
        lang = language_wrapper.language_word_dict
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.setContentsMargins(0, 0, 6, 0)
        for key, fallback, build in (
                ("preferences_section_performance", "Performance", self._build_vram_form),
                ("preferences_section_interface", "Interface", self._build_ui_scale_form),
                ("preferences_section_theme", "Theme", self._build_theme_form),
                ("preferences_section_browsing", "Browsing", self._build_browsing_form),
                ("preferences_section_confirmations", "Confirmations",
                 self._build_confirmations_form)):
            box = QGroupBox(lang.get(key, fallback))
            form = build()
            box.setLayout(form)
            layout.addWidget(box)
            self._sections.append((box, form))
        layout.addStretch(1)
        scroll.setWidget(body)
        return scroll

    def _focus_search(self) -> None:
        self._search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._search.selectAll()

    def focusNextPrevChild(self, forward: bool) -> bool:
        """Follow Tab and Backtab into the form from the search field or footer."""
        moved = super().focusNextPrevChild(forward)
        if moved:
            # Let QScrollArea finish centring the new focus before revealing its leading edge.
            QTimer.singleShot(0, self, self._reveal_focus)
        return moved

    def _reveal_focus(self) -> None:
        field = self.focusWidget()
        if field is None or not self._scroll.isAncestorOf(field):
            return
        # Include the entire field height and keep the checkbox indicator in view.
        margin = 8
        rect = field.rect()
        rect.setWidth(min(rect.width(), self._scroll.viewport().width() - 2 * margin))
        center = field.mapTo(self._scroll.widget(), rect.center())
        self._scroll.ensureVisible(center.x(), center.y(), rect.width() // 2 + margin,
                                   rect.height() // 2 + margin)

    def _filter_sections(self, query: str) -> None:
        from Imervue.gui.preferences_search import filter_section
        for box, form in self._sections:
            filter_section(box, form, query)
        self._scroll.verticalScrollBar().setValue(0)
        self._scroll.horizontalScrollBar().setValue(0)

    def _preview_theme(self, _index: int) -> None:
        """Show the picked theme at once instead of after a restart."""
        from Imervue.system.themes import apply_theme
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, str(self._theme_combo.currentData()))

    def reject(self) -> None:
        """Cancel: put back the theme that was in use when the dialog opened."""
        if str(self._theme_combo.currentData()) != self._theme_at_open:
            from Imervue.system.themes import apply_theme
            app = QApplication.instance()
            if app is not None:
                apply_theme(app, self._theme_at_open)
        super().reject()

    # ------------------------------------------------------------------
    # Form sections
    # ------------------------------------------------------------------

    def _build_vram_form(self) -> QFormLayout:
        lang = language_wrapper.language_word_dict
        form = QFormLayout()

        self._auto_vram = QCheckBox(
            lang.get("preferences_vram_auto", "Auto-detect from GPU")
        )
        auto = bool(user_setting_dict.get("vram_limit_auto", True))
        self._auto_vram.setChecked(auto)

        self._vram_spin = QSpinBox()
        self._vram_spin.setRange(VRAM_MIN_MB, VRAM_MAX_MB)
        self._vram_spin.setSingleStep(VRAM_STEP_MB)
        self._vram_spin.setSuffix(" MB")
        self._vram_spin.setValue(
            int(user_setting_dict.get("vram_limit_mb", VRAM_DEFAULT_MB))
        )
        self._vram_spin.setEnabled(not auto)
        self._auto_vram.toggled.connect(
            lambda checked: self._vram_spin.setEnabled(not checked)
        )

        hint = QLabel(
            lang.get(
                "preferences_vram_hint",
                "Tile-cache budget for the GPU viewer. Restart required.",
            )
        )
        hint.setStyleSheet(_hint_label_style())
        hint.setWordWrap(True)

        form.addRow(
            lang.get("preferences_vram_label", "GPU tile-cache limit:"),
            self._vram_spin,
        )
        form.addRow("", self._auto_vram)
        form.addRow(hint)
        return form

    def _build_ui_scale_form(self) -> QFormLayout:
        lang = language_wrapper.language_word_dict
        form = QFormLayout()

        self._ui_scale_spin = QSpinBox()
        self._ui_scale_spin.setRange(UI_SCALE_MIN_PERCENT, UI_SCALE_MAX_PERCENT)
        self._ui_scale_spin.setSingleStep(UI_SCALE_STEP_PERCENT)
        self._ui_scale_spin.setSuffix(" %")
        self._ui_scale_spin.setValue(
            int(user_setting_dict.get("ui_scale_percent", UI_SCALE_DEFAULT_PERCENT))
        )

        hint = QLabel(
            lang.get(
                "preferences_ui_scale_hint",
                "Scales every widget by adjusting the application font. Restart required.",
            )
        )
        hint.setStyleSheet(_hint_label_style())
        hint.setWordWrap(True)

        form.addRow(
            lang.get("preferences_ui_scale_label", "UI scale:"),
            self._ui_scale_spin,
        )
        form.addRow(hint)
        return form

    def _build_theme_form(self) -> QFormLayout:
        lang = language_wrapper.language_word_dict
        form = QFormLayout()

        self._theme_combo = QComboBox()
        current = str(user_setting_dict.get("theme", DEFAULT_THEME_NAME))
        for theme in list_themes():
            self._theme_combo.addItem(theme_label(theme), userData=theme.name)
            if theme.name == current:
                self._theme_combo.setCurrentIndex(self._theme_combo.count() - 1)

        hint = QLabel(
            lang.get(
                "preferences_theme_hint",
                "The theme applies as you pick it; Cancel goes back to the one in use.",
            )
        )
        hint.setStyleSheet(_hint_label_style())
        hint.setWordWrap(True)

        form.addRow(lang.get("preferences_theme_label", "Theme:"), self._theme_combo)
        form.addRow(hint)
        return form

    def _build_browsing_form(self) -> QFormLayout:
        lang = language_wrapper.language_word_dict
        form = QFormLayout()

        self._filmstrip_check = QCheckBox(
            lang.get("preferences_filmstrip", "Show the deep-zoom filmstrip")
        )
        self._filmstrip_check.setChecked(
            bool(user_setting_dict.get("filmstrip_enabled", True)))

        self._transition_check = QCheckBox(
            lang.get("preferences_transition", "Fade images in when switching")
        )
        self._transition_check.setChecked(
            bool(user_setting_dict.get("image_transition_enabled", True)))

        self._smooth_nav_check = QCheckBox(
            lang.get("preferences_smooth_nav",
                     "Smooth (eased) zoom and momentum pan")
        )
        self._smooth_nav_check.setChecked(
            bool(user_setting_dict.get("smooth_navigation_enabled", False)))

        self._advance_after_mark_check = QCheckBox(lang.get(
            "preferences_advance_after_mark", "Advance after rating, picking or rejecting a photo"))
        self._advance_after_mark_check.setToolTip(lang.get(
            "preferences_advance_hint",
            "Use a keyboard shortcut on one photo. Advancing stops at the last photo."))
        self._advance_after_mark_check.setChecked(
            user_setting_dict.get(ADVANCE_AFTER_MARK, False) is True)

        from Imervue.gui.hover_preview import HOVER_DELAY_RANGE, hover_preview_settings
        hover_on, hover_delay = hover_preview_settings()
        self._hover_check = QCheckBox(lang.get(
            "preferences_hover_preview", "Show a larger preview when resting on a thumbnail"))
        self._hover_check.setChecked(hover_on)
        self._hover_delay_spin = QSpinBox()
        self._hover_delay_spin.setRange(*HOVER_DELAY_RANGE)
        self._hover_delay_spin.setSingleStep(100)
        self._hover_delay_spin.setSuffix(" ms")
        self._hover_delay_spin.setValue(hover_delay)
        self._hover_delay_spin.setEnabled(hover_on)
        self._hover_check.toggled.connect(self._hover_delay_spin.setEnabled)

        # Also in Filter > Stack RAW+JPEG pairs and File > Auto-annotate
        # Clipboard Images; gathered here so every setting has one home.
        self._stack_check = QCheckBox(lang.get("filter_stack_raw_jpeg", "Stack RAW+JPEG pairs"))
        self._stack_check.setChecked(bool(user_setting_dict.get("stack_raw_jpeg_pairs")))
        monitor = getattr(self.parent(), "clipboard_monitor", None)
        self._clipboard_check = QCheckBox(lang.get(
            "file_menu_clipboard_monitor", "Auto-annotate Clipboard Images"))
        self._clipboard_check.setChecked(bool(monitor is not None and monitor.is_enabled()))
        self._clipboard_check.setEnabled(monitor is not None)

        hint = QLabel(
            lang.get("preferences_browsing_hint",
                     "Browsing changes take effect when you click OK.")
        )
        hint.setStyleSheet(_hint_label_style())
        hint.setWordWrap(True)

        form.addRow("", self._filmstrip_check)
        form.addRow("", self._transition_check)
        form.addRow("", self._smooth_nav_check)
        form.addRow("", self._advance_after_mark_check)
        form.addRow("", self._hover_check)
        form.addRow(lang.get("preferences_hover_delay", "Preview delay:"), self._hover_delay_spin)
        form.addRow("", self._stack_check)
        form.addRow("", self._clipboard_check)
        form.addRow(hint)
        return form

    def _build_confirmations_form(self) -> QFormLayout:
        """A button that asks every "Don't ask again" confirmation again."""
        from Imervue.gui.dialog_rows import SKIPPED_CONFIRMATIONS_KEY
        lang = language_wrapper.language_word_dict
        form = QFormLayout()
        skipped = user_setting_dict.get(SKIPPED_CONFIRMATIONS_KEY)
        count = len(skipped) if isinstance(skipped, list) else 0
        self._reset_confirmations_btn = QPushButton(
            lang.get("preferences_reset_confirmations", "Ask again ({count} skipped)").format(
                count=count))
        self._reset_confirmations_btn.setEnabled(count > 0)
        self._reset_confirmations_btn.clicked.connect(self._reset_confirmations)
        hint = QLabel(lang.get(
            "preferences_confirmations_hint",
            "Questions you turned off with \"Don't ask again\" are asked again."))
        hint.setStyleSheet(_hint_label_style())
        hint.setWordWrap(True)
        form.addRow(lang.get("preferences_confirmations_label", "Confirmations:"),
                    self._reset_confirmations_btn)
        form.addRow(hint)
        return form

    def _reset_confirmations(self) -> None:
        from Imervue.gui.dialog_rows import reset_skipped_confirmations
        reset_skipped_confirmations()
        lang = language_wrapper.language_word_dict
        self._reset_confirmations_btn.setText(
            lang.get("preferences_reset_confirmations", "Ask again ({count} skipped)").format(
                count=0))
        self._reset_confirmations_btn.setEnabled(False)

    def _build_button_box(self) -> QDialogButtonBox:
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults,
            Qt.Orientation.Horizontal,
            self,
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        restore_btn = buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults)
        if restore_btn is not None:
            restore_btn.clicked.connect(self.restore_defaults)
        return buttons

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def restore_defaults(self) -> None:
        """Reset every editable widget to its built-in default value.

        Cancel-revert is implicit: the dialog is transactional already
        (values aren't persisted until ``_accept``), so the user can
        click Restore Defaults, look at the form, then dismiss with
        Cancel and nothing on disk changes.
        """
        self._auto_vram.setChecked(True)
        self._vram_spin.setValue(VRAM_DEFAULT_MB)
        self._vram_spin.setEnabled(False)
        self._ui_scale_spin.setValue(UI_SCALE_DEFAULT_PERCENT)
        idx = self._theme_combo.findData(DEFAULT_THEME_NAME)
        if idx >= 0:
            self._theme_combo.setCurrentIndex(idx)
        self._filmstrip_check.setChecked(True)
        self._transition_check.setChecked(True)
        self._smooth_nav_check.setChecked(False)
        self._advance_after_mark_check.setChecked(False)
        from Imervue.gui.hover_preview import HOVER_DELAY_MS
        self._hover_check.setChecked(True)
        self._hover_delay_spin.setValue(HOVER_DELAY_MS)
        self._stack_check.setChecked(False)
        self._clipboard_check.setChecked(False)

    def _accept(self) -> None:
        user_setting_dict["vram_limit_auto"] = bool(self._auto_vram.isChecked())
        user_setting_dict["vram_limit_mb"] = int(self._vram_spin.value())
        user_setting_dict["ui_scale_percent"] = int(self._ui_scale_spin.value())
        user_setting_dict["theme"] = str(self._theme_combo.currentData())
        user_setting_dict["filmstrip_enabled"] = bool(self._filmstrip_check.isChecked())
        user_setting_dict["image_transition_enabled"] = bool(
            self._transition_check.isChecked())
        user_setting_dict["smooth_navigation_enabled"] = bool(
            self._smooth_nav_check.isChecked())
        user_setting_dict[ADVANCE_AFTER_MARK] = self._advance_after_mark_check.isChecked()
        from Imervue.gui.hover_preview import HOVER_DELAY_KEY, HOVER_ENABLED_KEY
        user_setting_dict[HOVER_ENABLED_KEY] = bool(self._hover_check.isChecked())
        user_setting_dict[HOVER_DELAY_KEY] = int(self._hover_delay_spin.value())
        schedule_save()
        self._apply_browse_settings_live()
        self._apply_gathered_settings()
        self.accept()

    def _apply_gathered_settings(self) -> None:
        """Apply the settings that also live in the Filter and File menus, if changed."""
        window = self.parent()
        stack = bool(self._stack_check.isChecked())
        if stack != bool(user_setting_dict.get("stack_raw_jpeg_pairs")):
            if getattr(window, "viewer", None) is None:
                user_setting_dict["stack_raw_jpeg_pairs"] = stack
            else:
                from Imervue.menu.filter_menu import _toggle_stack_mode
                _toggle_stack_mode(window, stack)     # also reloads the folder
        monitor = getattr(window, "clipboard_monitor", None)
        clipboard = bool(self._clipboard_check.isChecked())
        if monitor is not None and clipboard != monitor.is_enabled():
            monitor.set_enabled(clipboard)

    def _apply_browse_settings_live(self) -> None:
        """Push the browsing flags to the live viewer so they apply without a
        restart (the VRAM / scale / theme options still need one)."""
        viewer = getattr(self.parent(), "viewer", None)
        browse = getattr(viewer, "_browse", None)
        if browse is not None:
            with best_effort("reload the browse settings"):
                browse.reload_settings()


def open_preferences_dialog(parent: ImervueMainWindow) -> None:
    dlg = PreferencesDialog(parent)
    dlg.exec()
