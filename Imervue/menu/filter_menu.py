"""
篩選選單
Filter menu — its rating, tag, colour label, file type and cull entries set
conditions of the browse filter (``set_filter_condition``), so they combine
with the filter row and show there as removable chips.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING


from Imervue.image.browser_state_filter import KIND_EXTENSIONS
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.retranslation import mnemonic_safe
from Imervue.user_settings.user_setting_dict import user_setting_dict

if TYPE_CHECKING:
    from Imervue.Imervue_main_window import ImervueMainWindow

# The file types of By Extension, shared with the filter spec.
_EXT_GROUPS = KIND_EXTENSIONS


def build_filter_menu(ui: ImervueMainWindow, parent=None):
    """The Filter menu: on the menu bar, or inside *parent* (the window puts it in Library)."""
    lang = language_wrapper.language_word_dict

    owner = parent if parent is not None else ui.menuBar()
    filter_menu = owner.addMenu(lang.get("filter_menu_title", "Filter"))

    _add_extension_menu(ui, filter_menu, lang)
    _add_color_menu(ui, filter_menu, lang)
    _add_rating_menu(ui, filter_menu, lang)

    # ===== 依標籤 / 依相簿 =====
    # Built as they open: a tag or album added since start-up was missing until a restart.
    _live_submenu(ui, filter_menu.addMenu(lang.get("filter_by_tag", "By Tag")), _build_tag_filter)
    _live_submenu(ui, filter_menu.addMenu(lang.get("filter_by_album", "By Album")),
                  _build_album_filter)

    filter_menu.addSeparator()

    # ===== 多標籤過濾 (AND/OR) / 進階過濾 =====
    multi_tag_action = filter_menu.addAction(
        lang.get("filter_multi_tag", "Multi-Tag Filter…")
    )
    multi_tag_action.triggered.connect(lambda: _open_multi_tag(ui))
    adv_action = filter_menu.addAction(
        lang.get("filter_advanced", "Advanced Filter…")
    )
    adv_action.triggered.connect(lambda: _open_advanced(ui))

    filter_menu.addSeparator()

    _add_cull_menu(ui, filter_menu, lang)

    # ===== Stack RAW+JPEG =====
    stack_action = filter_menu.addAction(
        lang.get("filter_stack_raw_jpeg", "Stack RAW+JPEG pairs"))
    stack_action.setCheckable(True)
    stack_action.setChecked(bool(user_setting_dict.get("stack_raw_jpeg_pairs")))
    stack_action.toggled.connect(lambda checked: _toggle_stack_mode(ui, checked))

    # ===== 清除篩選 =====
    clear_action = filter_menu.addAction(lang.get("filter_clear", "Clear Filter"))
    clear_action.triggered.connect(lambda: _clear_filter(ui))

    ui._filter_menu = filter_menu
    return filter_menu


def _live_submenu(ui: ImervueMainWindow, menu, build) -> None:
    """Fill *menu* with *build* now and again each time it opens, so it lists what exists."""
    def refill() -> None:
        menu.clear()
        build(ui, menu)

    refill()
    menu.aboutToShow.connect(refill)


def _add_extension_menu(ui: ImervueMainWindow, filter_menu, lang: dict) -> None:
    """By Extension: one entry per group in ``_EXT_GROUPS``."""
    ext_menu = filter_menu.addMenu(lang.get("filter_by_extension", "By Extension"))
    for key in _EXT_GROUPS:
        label = lang.get(f"filter_ext_{key}", key.upper() if key != "all" else "All")
        action = ext_menu.addAction(label)
        action.triggered.connect(lambda checked, k=key: _apply_ext_filter(ui, k))


def _add_color_menu(ui: ImervueMainWindow, filter_menu, lang: dict) -> None:
    """By Color Label: All / Any label / No label, a separator, then each colour."""
    color_menu = filter_menu.addMenu(lang.get("filter_by_color", "By Color Label"))
    for key, fallback, value in (
        ("filter_color_all", "All", None),
        ("filter_color_any", "Any label", "any"),
        ("filter_color_none", "No label", "none"),
    ):
        action = color_menu.addAction(lang.get(key, fallback))
        action.triggered.connect(lambda checked, v=value: _apply_color_filter(ui, v))
    color_menu.addSeparator()
    for c in ("red", "yellow", "green", "blue", "purple"):
        a = color_menu.addAction(lang.get(f"color_label_{c}", c.title()))
        a.triggered.connect(lambda checked, cc=c: _apply_color_filter(ui, cc))


def _add_rating_menu(ui: ImervueMainWindow, filter_menu, lang: dict) -> None:
    """By Rating: All (0), Favorited (-1), then one to five stars."""
    rating_menu = filter_menu.addMenu(lang.get("filter_by_rating", "By Rating"))
    entries = [(lang.get("filter_rating_all", "All"), 0),
               (lang.get("filter_rating_favorited", "Favorited"), -1)]
    entries += [("★" * star, star) for star in range(1, 6)]
    for label, rating in entries:
        action = rating_menu.addAction(label)
        action.triggered.connect(lambda checked, r=rating: _apply_rating_filter(ui, r))


def _add_cull_menu(ui: ImervueMainWindow, filter_menu, lang: dict) -> None:
    """By Cull State: All, then picks / rejects / unflagged only."""
    cull_menu = filter_menu.addMenu(lang.get("filter_by_cull", "By Cull State"))
    cull_all = cull_menu.addAction(lang.get("filter_cull_all", "All"))
    cull_all.triggered.connect(lambda: _apply_cull_filter(ui, None))
    for state_key, fallback in (
        ("pick", "Picks only"),
        ("reject", "Rejects only"),
        ("unflagged", "Unflagged only"),
    ):
        a = cull_menu.addAction(lang.get(f"filter_cull_{state_key}", fallback))
        a.triggered.connect(lambda checked, s=state_key: _apply_cull_filter(ui, s))


def _apply_color_filter(ui: ImervueMainWindow, color: str | None):
    """Keep images flagged ``color`` ("any", "none" or a colour; None clears it)."""
    ui.set_filter_condition("color", color or "")


def _apply_ext_filter(ui: ImervueMainWindow, ext_key: str):
    """Keep one file type (a ``KIND_EXTENSIONS`` key; "all" clears it)."""
    ui.set_filter_condition("kind", "" if ext_key == "all" else ext_key)


def _apply_rating_filter(ui: ImervueMainWindow, min_rating: int):
    """Keep ``min_rating`` stars or more; -1 keeps favourites, 0 clears it."""
    from Imervue.image.browser_state_query import FAVOURITES
    value = {0: "", -1: FAVOURITES}.get(min_rating, f">={min_rating}")
    ui.set_filter_condition("rating", value)


def _apply_cull_filter(ui: ImervueMainWindow, state: str | None):
    """Keep picks, rejects or unflagged images (None clears it)."""
    ui.set_filter_condition("cull", state or "")


def _open_advanced(ui: ImervueMainWindow):
    from Imervue.gui.advanced_filter_dialog import open_advanced_filter
    open_advanced_filter(ui)


def _open_multi_tag(ui: ImervueMainWindow):
    from Imervue.gui.tag_filter_dialog import open_tag_filter_dialog
    open_tag_filter_dialog(ui)


def _clear_filter(ui: ImervueMainWindow):
    """Drop every condition, the filter row's and the menu's alike."""
    ui._reset_image_filters()  # noqa: SLF001


def _toggle_stack_mode(ui: ImervueMainWindow, enabled: bool) -> None:
    """Persist stack setting and reload current folder so collapse applies."""
    from Imervue.user_settings.user_setting_dict import schedule_save
    user_setting_dict["stack_raw_jpeg_pairs"] = bool(enabled)
    schedule_save()
    folder = user_setting_dict.get("user_last_folder")
    if folder and Path(folder).is_dir():
        from Imervue.gpu_image_view.images.image_loader import open_path
        open_path(main_gui=ui.viewer, path=str(folder))


def _build_tag_filter(ui: ImervueMainWindow, menu):
    from Imervue.user_settings.tags import get_all_tags
    tags = get_all_tags()
    if not tags:
        lang = language_wrapper.language_word_dict
        action = menu.addAction(lang.get("filter_no_tags", "(No tags)"))
        action.setEnabled(False)
        action.setProperty("disabledReason", lang.get(
            "command_no_tags", "Add a tag to an image before filtering by tag."))
        return
    for tag_name in sorted(tags.keys()):
        count = len(tags[tag_name])
        action = menu.addAction(mnemonic_safe(f"{tag_name}  ({count})"))
        action.triggered.connect(
            lambda checked, t=tag_name: _apply_tag_filter(ui, t))


def _apply_tag_filter(ui: ImervueMainWindow, tag_name: str):
    """Keep images tagged ``tag_name``: the filter row's tag condition."""
    ui.set_filter_condition("tag", tag_name)


def _build_album_filter(ui: ImervueMainWindow, menu):
    from Imervue.user_settings.tags import get_all_albums
    albums = get_all_albums()
    if not albums:
        lang = language_wrapper.language_word_dict
        action = menu.addAction(lang.get("filter_no_albums", "(No albums)"))
        action.setEnabled(False)
        action.setProperty("disabledReason", lang.get(
            "command_no_albums", "Create an album before filtering by album."))
        return
    for album_name in sorted(albums.keys()):
        count = len(albums[album_name])
        action = menu.addAction(mnemonic_safe(f"{album_name}  ({count})"))
        action.triggered.connect(
            lambda checked, a=album_name: _apply_album_filter(ui, a))


def _apply_album_filter(ui: ImervueMainWindow, album_name: str):
    from Imervue.user_settings.tags import get_album_images
    from pathlib import Path
    images = [p for p in get_album_images(album_name) if Path(p).is_file()]
    if not images:
        return
    viewer = ui.viewer
    viewer.clear_tile_grid()
    viewer.load_tile_grid_async(images)
