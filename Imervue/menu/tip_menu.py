"""
操作說明選單 + 快捷鍵一覽對話框
Instructions menu with a shortcut cheat-sheet dialog.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget,
    QWidget, QGridLayout, QScrollArea, QPushButton, QFrame,
    QSizePolicy,
)

from Imervue.multi_language.english import english_word_dict
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.retranslation import mnemonic_safe
from Imervue.system.ui_scale import font_px

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow


# ===========================
# 快捷鍵定義
# ===========================

def _mouse_shortcuts(lang: dict) -> list[tuple[str, str]]:
    """``(name of the mouse action, key of its description)`` in the UI language."""
    return [(lang.get(name, english_word_dict[name]), description) for name, description in (
        ("tip_mouse_middle", "mouse_control_middle_tip"),
        ("tip_mouse_left_click", "mouse_control_left_tip"),
        ("tip_mouse_left_drag", "mouse_control_multi_select_tip"),
        ("tip_mouse_right", "tip_mouse_right_desc"),
        ("tip_mouse_scroll", "tip_mouse_scroll_desc"),
    )]


# The Keyboard tab: a tuple names the remappable actions (``DEFAULT_SHORTCUTS``
# of the shortcut editor) whose current keys the row shows; a string is a key
# the viewer handles itself. Ordered so related keys cluster: core →
# rating / label → navigation → view modes → advanced → animation.
KEYBOARD_ROWS: tuple[tuple[tuple[str, ...] | str, str], ...] = (
    # --- Core ---
    ("Esc", "keyboard_control_esc_tip"),
    (("fullscreen",), "keyboard_f_tip"),
    (("rotate_cw", "rotate_ccw"), "keyboard_r_tip"),
    (("reset_view",), "keyboard_home_tip"),
    (("edit",), "keyboard_e_tip"),
    (("slideshow",), "keyboard_slideshow_tip"),
    (("tags",), "keyboard_t_tip"),
    (("histogram",), "keyboard_h_tip"),
    (("fit_width", "fit_height"), "keyboard_w_tip"),
    (("bookmark",), "keyboard_b_tip"),
    (("delete",), "keyboard_control_delete_tip"),
    (("copy",), "keyboard_ctrl_c_tip"),
    (("paste",), "keyboard_ctrl_v_tip"),
    (("undo",), "keyboard_undo_tip"),
    (("redo_alt",), "keyboard_redo_tip"),
    (("search", "search_alt"), "keyboard_search_tip"),
    # --- Rating + colour labels ---
    ("1 ~ 5", "keyboard_rating_tip"),
    (("favorite",), "keyboard_favorite_tip"),
    ("F1 ~ F5", "keyboard_color_label_tip"),
    # --- Navigation ---
    ("\u2190 \u2192", "keyboard_arrow_lr_tip"),
    ("\u2191 \u2193 \u2190 \u2192", "keyboard_arrow_tile_tip"),
    ("Ctrl+Shift+\u2190 / \u2192", "keyboard_cross_folder_tip"),
    (("history_back", "history_forward"), "keyboard_history_tip"),
    (("goto",), "keyboard_goto_tip"),
    (("random_image",), "keyboard_random_tip"),
    # --- View modes ---
    (("theater",), "keyboard_theater_tip"),
    ("Ctrl+L", "keyboard_list_mode_tip"),
    (("split_view",), "keyboard_split_view_tip"),
    (("dual_page", "dual_page_rtl"), "keyboard_dual_page_tip"),
    (("multi_monitor",), "keyboard_multi_monitor_tip"),
    # --- Advanced overlays ---
    ("F8  /  Ctrl+F8", "keyboard_osd_tip"),
    (("pixel_view",), "keyboard_pixel_view_tip"),
    (("color_mode_cycle",), "keyboard_color_mode_tip"),
    # --- Culling (Pick / Reject / Unflag) ---
    (("cull_pick",), "keyboard_cull_pick_tip"),
    (("cull_reject",), "keyboard_cull_reject_tip"),
    (("cull_unflag",), "keyboard_cull_unflag_tip"),
    # --- Productivity ---
    (("command_palette",), "keyboard_command_palette_tip"),
    (("macro_replay",), "keyboard_macro_replay_tip"),
    # --- Animation ---
    (("anim_toggle",), "keyboard_anim_play_tip"),
    (("anim_prev", "anim_next"), "keyboard_anim_frame_tip"),
    (("anim_slower", "anim_faster"), "keyboard_anim_speed_tip"),
)


def keys_text(spec: tuple[str, ...] | str, key_of) -> str:
    """What the Keys column shows for *spec*: the fixed text, or each action's key.

    *key_of* maps an action id to its current key text ("" when unbound); an
    unbound action is left out, and a row with none left shows an en dash.
    """
    if isinstance(spec, str):
        return spec
    keys = [key for key in (key_of(action) for action in spec) if key]
    return "  /  ".join(keys) if keys else "\u2013"


def _keyboard_shortcuts() -> list[tuple[str, str]]:
    """The Keyboard tab's rows, with the keys as the user has bound them now."""
    from Imervue.gui.shortcut_settings_dialog import shortcut_manager

    def key_of(action: str) -> str:
        return shortcut_manager.key_to_string(*shortcut_manager.get_key(action))

    return [(keys_text(spec, key_of), tip) for spec, tip in KEYBOARD_ROWS]


# ===========================
# 對話框
# ===========================

class ShortcutDialog(QDialog):
    """快捷鍵 & 操作說明對話框"""

    def __init__(self, parent: ImervueMainWindow):
        super().__init__(parent)
        lang = language_wrapper.language_word_dict

        self.setWindowTitle(lang.get("main_window_tip_menu", "Instructions"))
        self.setMinimumSize(560, 440)

        layout = QVBoxLayout(self)

        tabs = QTabWidget()
        layout.addWidget(tabs)

        # ===== 滑鼠頁籤 =====
        mouse_tab = self._build_tab(_mouse_shortcuts(lang), lang)
        tabs.addTab(mouse_tab, lang.get("main_window_mouse_tip_menu", "Mouse"))

        # ===== 鍵盤頁籤 =====
        keyboard_tab = self._build_tab(_keyboard_shortcuts(), lang)
        tabs.addTab(keyboard_tab, lang.get("main_window_keyboard_tip_menu", "Keyboard"))

        # 關閉按鈕
        close_btn = QPushButton(lang.get("tip_close", "Close"))
        close_btn.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    @staticmethod
    def _build_tab(shortcuts: list[tuple[str, str]], lang: dict) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        grid = QGridLayout(container)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)
        grid.setSpacing(0)
        grid.setContentsMargins(12, 8, 12, 8)

        for row, (shortcut, desc_key) in enumerate(shortcuts):
            # 快捷鍵標籤（帶底色）
            key_label = QLabel(shortcut)
            key_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            key_label.setStyleSheet(
                "QLabel {"
                "  background: palette(button); color: palette(button-text);"
                "  border: 1px solid palette(mid); border-radius: 4px;"
                "  padding: 4px 10px; font-family: 'Consolas', 'Courier New', monospace;"
                f"  {font_px(13)} font-weight: bold;"
                "}"
            )
            key_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

            # 說明文字
            desc_text = lang.get(desc_key, desc_key)
            desc_label = QLabel(desc_text)
            desc_label.setWordWrap(True)
            desc_label.setStyleSheet(
                f"QLabel {{ padding: 6px 12px; {font_px(13)} }}"
            )

            grid.addWidget(key_label, row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(desc_label, row, 1, Qt.AlignmentFlag.AlignVCenter)

            # 分隔線
            if row < len(shortcuts) - 1:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                line.setStyleSheet("QFrame { color: palette(mid); }")
                grid.addWidget(line, row, 0, 1, 2,
                               Qt.AlignmentFlag.AlignBottom)

        grid.setRowStretch(len(shortcuts), 1)
        scroll.setWidget(container)
        return scroll


# ===========================
# 選單入口
# ===========================

def build_tip_menu(ui_we_want_to_set: ImervueMainWindow):
    tip_menu = ui_we_want_to_set.menuBar().addMenu(
        language_wrapper.language_word_dict.get("menu_help_title", "Help")
    )
    tip_menu.setObjectName("menu.help")
    # Plugins goes before Help when it is built later (plugin_menu.build_plugin_menu).
    ui_we_want_to_set._help_menu = tip_menu

    action = tip_menu.addAction(mnemonic_safe(
        language_wrapper.language_word_dict.get("tip_show_shortcuts", "Keyboard & Mouse Shortcuts")
    ))
    action.triggered.connect(lambda: _show_dialog(ui_we_want_to_set))

    whats_new_action = tip_menu.addAction(
        language_wrapper.language_word_dict.get("whats_new_title", "What's New")
    )
    whats_new_action.triggered.connect(lambda: _show_whats_new(ui_we_want_to_set))

    cheat_sheet_action = tip_menu.addAction(
        language_wrapper.language_word_dict.get(
            "cheat_sheet_export", "Export Cheat Sheet (PDF)",
        )
    )
    cheat_sheet_action.triggered.connect(
        lambda: _export_cheat_sheet(ui_we_want_to_set))

    error_report_action = tip_menu.addAction(
        language_wrapper.language_word_dict.get(
            "error_report_action", "Generate Support Bundle…",
        )
    )
    error_report_action.triggered.connect(
        lambda: _generate_error_report(ui_we_want_to_set))

    onboarding_action = tip_menu.addAction(
        language_wrapper.language_word_dict.get(
            "onboarding_menu", "Show Welcome Tour",
        )
    )
    onboarding_action.triggered.connect(
        lambda: _show_onboarding(ui_we_want_to_set))

    return tip_menu


def _show_dialog(ui: ImervueMainWindow):
    dlg = ShortcutDialog(ui)
    dlg.exec()


def _show_whats_new(ui: ImervueMainWindow) -> None:
    from Imervue.gui.whats_new_dialog import open_whats_new_dialog
    open_whats_new_dialog(parent=ui)


def _show_onboarding(ui: ImervueMainWindow) -> None:
    from Imervue.gui.onboarding_dialog import open_onboarding_dialog
    open_onboarding_dialog(parent=ui)


def _generate_error_report(ui: ImervueMainWindow) -> None:
    """Ask where to save the bundle (it used to land silently in the app folder), then build it."""
    from PySide6.QtWidgets import QFileDialog

    from Imervue.gui.file_filters import name_filter
    from Imervue.system.error_report import build_report, default_report_path
    from Imervue.system.file_manager import reveal_or_warn

    lang = language_wrapper.language_word_dict
    chosen, _ = QFileDialog.getSaveFileName(
        ui, lang.get("error_report_action", "Generate Support Bundle…"),
        str(Path.home() / default_report_path().name), name_filter("ZIP", [".zip"]))
    if not chosen:
        return
    try:
        path = build_report(chosen)
    except (OSError, ValueError) as exc:
        if hasattr(ui, "toast"):
            ui.toast.error(
                f"{lang.get('error_report_failed', 'Report failed')}: {exc}",
            )
        return
    if hasattr(ui, "toast"):
        ui.toast.success(
            lang.get(
                "error_report_done",
                "Support bundle saved to {path}",
            ).format(path=path),
            action=(lang.get("video_edit_show_in_folder", "Show in Folder"),
                    lambda: reveal_or_warn(str(path))),
        )


def _export_cheat_sheet(ui: ImervueMainWindow) -> None:
    from PySide6.QtWidgets import QFileDialog

    from Imervue.export.cheat_sheet import (
        CheatSheetOptions,
        generate_cheat_sheet,
    )

    lang = language_wrapper.language_word_dict
    out_path, _ = QFileDialog.getSaveFileName(
        ui,
        lang.get("cheat_sheet_export", "Export Cheat Sheet (PDF)"),
        "Imervue-Shortcuts.pdf",
        "PDF (*.pdf)",
    )
    if not out_path:
        return
    try:
        generate_cheat_sheet(out_path, CheatSheetOptions())
    except (OSError, ValueError) as exc:
        if hasattr(ui, "toast"):
            ui.toast.error(f"{lang.get('cheat_sheet_failed', 'Export failed')}: {exc}")
        return
    if hasattr(ui, "toast"):
        ui.toast.info(
            lang.get("cheat_sheet_done", "Cheat sheet saved to {path}").format(
                path=out_path,
            )
        )
