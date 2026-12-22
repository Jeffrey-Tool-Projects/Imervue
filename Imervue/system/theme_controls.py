"""Check boxes, combo boxes, spin boxes and close buttons drawn in the theme's own line icons.

Qt draws none of the arrow or tick of a control whose box a stylesheet shapes,
and a stylesheet can only take an image from a file. The few glyphs needed are
written as SVG files, in the theme's colours, to the per-user data folder; the
file name carries a hash of the drawing, so a changed colour is a new file and
an existing one is never rewritten. When the folder cannot be written the
controls stay as the Fusion style draws them.
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from Imervue.system.modern_theme import ThemeColours

logger = logging.getLogger("Imervue.theme_controls")

_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none" '
        'stroke="{colour}" stroke-width="{width}" stroke-linecap="round" '
        'stroke-linejoin="round">{path}</svg>')

# Icon name -> (drawing on a 16-unit grid, stroke width, colour it takes from the theme).
_GLYPHS = {
    "check": ('<path d="m3.5 8.5 3 3 6-7"/>', 2.0, "accent_text"),
    "partial": ('<path d="M4 8h8"/>', 2.0, "accent_text"),
    "dot": ('<circle cx="8" cy="8" r="2.2" fill="{colour}"/>', 1.0, "accent_text"),
    "menu_check": ('<path d="m3.5 8.5 3 3 6-7"/>', 1.8, "text"),
    "down": ('<path d="m4 6.2 4 4 4-4"/>', 1.6, "muted"),
    "up": ('<path d="m4 9.8 4-4 4 4"/>', 1.6, "muted"),
    "down_off": ('<path d="m4 6.2 4 4 4-4"/>', 1.6, "border"),
    "up_off": ('<path d="m4 9.8 4-4 4 4"/>', 1.6, "border"),
    "close": ('<path d="m4.5 4.5 7 7M11.5 4.5l-7 7"/>', 1.5, "muted"),
    "close_hover": ('<path d="m4.5 4.5 7 7M11.5 4.5l-7 7"/>', 1.5, "text"),
    "float": ('<path d="M6.5 3.5h6v6M9.5 6.5v6h-6v-6z"/>', 1.4, "muted"),
}

_TEMPLATE = """
QCheckBox, QRadioButton {{ spacing: 0.5em; }}
QCheckBox::indicator, QGroupBox::indicator, QAbstractItemView::indicator {{
    width: 1.1em; height: 1.1em; border: 1px solid {muted}; border-radius: 3px;
    background: {surface}; }}
QRadioButton::indicator {{ width: 1.1em; height: 1.1em; border: 1px solid {muted};
    border-radius: 0.6em; background: {surface}; }}
QCheckBox::indicator:hover, QGroupBox::indicator:hover, QRadioButton::indicator:hover,
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {accent}; }}
QCheckBox::indicator:checked, QGroupBox::indicator:checked,
QAbstractItemView::indicator:checked {{
    background: {accent}; border-color: {accent}; image: url("{check}"); }}
QCheckBox::indicator:indeterminate, QAbstractItemView::indicator:indeterminate {{
    background: {accent}; border-color: {accent}; image: url("{partial}"); }}
QRadioButton::indicator:checked {{
    background: {accent}; border-color: {accent}; image: url("{dot}"); }}
QCheckBox::indicator:disabled, QGroupBox::indicator:disabled, QRadioButton::indicator:disabled {{
    background: {window}; border-color: {border}; }}
QCheckBox::indicator:checked:disabled, QGroupBox::indicator:checked:disabled,
QRadioButton::indicator:checked:disabled {{ background: {muted}; }}

QMenu::indicator:non-exclusive:checked, QMenu::indicator:exclusive:checked {{
    image: url("{menu_check}"); }}

QComboBox {{ background: {surface}; border: 1px solid {border}; border-radius: 5px;
    padding: 0.3em 0.55em; selection-background-color: {accent};
    selection-color: {accent_text}; }}
QComboBox:hover {{ border-color: {muted}; }}
QComboBox:focus, QComboBox:on {{ border-color: {accent}; }}
QComboBox:disabled {{ color: {muted}; background: {window}; }}
QComboBox::drop-down {{ border: 0; width: 1.6em; subcontrol-origin: border;
    subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: url("{down}"); width: 1em; height: 1em; }}
QComboBox::down-arrow:disabled {{ image: url("{down_off}"); }}

QAbstractSpinBox {{ background: {surface}; border: 1px solid {border}; border-radius: 5px;
    padding: 0.3em 0.1em 0.3em 0.45em; selection-background-color: {accent};
    selection-color: {accent_text}; }}
QAbstractSpinBox:hover {{ border-color: {muted}; }}
QAbstractSpinBox:focus {{ border-color: {accent}; }}
QAbstractSpinBox:disabled {{ color: {muted}; background: {window}; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ border: 0; width: 1.4em;
    subcontrol-origin: border; background: transparent; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; margin: 1px 1px 0 0;
    border-top-right-radius: 4px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; margin: 0 1px 1px 0;
    border-bottom-right-radius: 4px; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
    background: {raised}; }}
QAbstractSpinBox::up-arrow {{ image: url("{up}"); width: 0.8em; height: 0.8em; }}
QAbstractSpinBox::down-arrow {{ image: url("{down}"); width: 0.8em; height: 0.8em; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{
    image: url("{up_off}"); }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{
    image: url("{down_off}"); }}

QTabBar::close-button {{ image: url("{close}"); subcontrol-position: right;
    border-radius: 3px; margin: 0.1em; }}
QTabBar::close-button:hover {{ image: url("{close_hover}"); background: {border}; }}
QDockWidget {{ titlebar-close-icon: url("{close}"); titlebar-normal-icon: url("{float}"); }}
"""


def _svg(name: str, colours: ThemeColours) -> str:
    path, width, role = _GLYPHS[name]
    colour = getattr(colours, role)
    return _SVG.format(colour=colour, width=width, path=path.replace("{colour}", colour))


def icon_folder() -> Path:
    """Where the control glyphs are written (the tests point it at their own folder)."""
    from Imervue.system.overwrite_journal import user_data_dir
    return user_data_dir() / "theme"


def write_control_icons(colours: ThemeColours, folder: Path) -> dict[str, str]:
    """Write the glyphs in *colours* under *folder*; name -> path for a stylesheet ``url()``.

    A glyph already there is left alone. Raises :class:`OSError` when the folder
    cannot be written.
    """
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name in _GLYPHS:
        drawing = _svg(name, colours)
        digest = hashlib.sha256(drawing.encode("utf-8")).hexdigest()[:12]
        target = folder / f"{name}-{digest}.svg"
        if not target.is_file():
            target.write_text(drawing, encoding="utf-8")
        paths[name] = target.as_posix()
    return paths


def control_stylesheet(colours: ThemeColours, icons: dict[str, str]) -> str:
    """The rules that draw the controls with *icons* (from :func:`write_control_icons`)."""
    return _TEMPLATE.format(
        window=colours.window, surface=colours.surface, raised=colours.raised,
        border=colours.border, muted=colours.muted, accent=colours.accent,
        accent_text=colours.accent_text, **icons,
    )


def themed_controls(colours: ThemeColours) -> str:
    """:func:`control_stylesheet` with its icons on disk; empty when they cannot be written."""
    try:
        return control_stylesheet(colours, write_control_icons(colours, icon_folder()))
    except OSError:
        logger.warning("Theme icons could not be written; controls keep the Fusion look",
                       exc_info=True)
        return ""
