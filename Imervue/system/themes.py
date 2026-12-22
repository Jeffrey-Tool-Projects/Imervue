"""Built-in colour themes for the main window.

A theme is a colour set registered under a name. Every one of them runs on the
Fusion style with that set as the application palette and the same stylesheet
(:mod:`Imervue.system.modern_theme`), so the themes differ in colour and in
nothing else. The active theme name lives in ``user_setting_dict["theme"]``; it
is applied to the ``QApplication`` at startup and again as soon as another one
is picked in Preferences.

A profile that never chose a theme gets ``DEFAULT_THEME_NAME`` (Modern Dark).
``SYSTEM_THEME_NAME`` is the platform's native look: no stylesheet, and the
style and palette the application started with.
"""
from __future__ import annotations

from dataclasses import dataclass

from Imervue.system.modern_theme import (
    FUSION_STYLE,
    MODERN_DARK,
    MODERN_LIGHT,
    ThemeColours,
    build_palette,
    build_stylesheet,
)
from Imervue.system.theme_controls import themed_controls


@dataclass(frozen=True)
class Theme:
    """One named theme. Stylesheet is QSS applied to the QApplication."""

    name: str
    label: str          # English name shown in the Preferences combo
    stylesheet: str     # full QSS string; empty means "no override"
    colours: ThemeColours | None = None   # set: Fusion style with this palette
    label_key: str = ""                   # translation key of the label, if it has one


# ---------------------------------------------------------------------------
# Theme palettes
# ---------------------------------------------------------------------------
# Colour values are picked from the canonical published palettes, with the
# secondary text lightened (or darkened) until it reads on a raised surface:
#   Dracula:   https://draculatheme.com/contribute
#   Nord:      https://www.nordtheme.com/docs/colors-and-palettes
#   Solarized: https://ethanschoonover.com/solarized/

_DRACULA = ThemeColours(
    window="#282a36", surface="#21222c", raised="#44475a", border="#565a75",
    text="#f8f8f2", muted="#b8bdda", accent="#bd93f9", accent_text="#282a36",
    link="#8be9fd", canvas="#191a21", focus="#f1fa8c",
)

_NORD = ThemeColours(
    window="#2e3440", surface="#292e39", raised="#434c5e", border="#4c566a",
    text="#e5e9f0", muted="#bcc6d6", accent="#88c0d0", accent_text="#2e3440",
    link="#8fd0cf", canvas="#22262f", focus="#ebcb8b",
)

_SOLARIZED_DARK = ThemeColours(
    window="#002b36", surface="#073642", raised="#0f4654", border="#2b5a66",
    text="#c3cfcf", muted="#a5b3b3", accent="#3a9bdc", accent_text="#00212b",
    link="#6cb8ea", canvas="#001f27", focus="#d9a400",
)

_SOLARIZED_LIGHT = ThemeColours(
    window="#fdf6e3", surface="#fffdf6", raised="#eee8d5", border="#d3cbb3",
    text="#3c4f55", muted="#55666c", accent="#1f76b4", accent_text="#ffffff",
    link="#1b679d", canvas="#e2dbc6", focus="#8f6a00",
)


def _shared_look(label: str, name: str, colours: ThemeColours, label_key: str = "") -> Theme:
    """A theme that is the common stylesheet in *colours*."""
    return Theme(name=name, label=label, stylesheet=build_stylesheet(colours),
                 colours=colours, label_key=label_key)


SYSTEM_THEME_NAME = "default"

THEMES: dict[str, Theme] = {theme.name: theme for theme in (
    _shared_look("Modern Dark", "modern_dark", MODERN_DARK, "theme_modern_dark"),
    _shared_look("Modern Light", "modern_light", MODERN_LIGHT, "theme_modern_light"),
    Theme(name=SYSTEM_THEME_NAME, label="System default", stylesheet="",
          label_key="theme_system_default"),
    _shared_look("Dracula", "dracula", _DRACULA),
    _shared_look("Nord", "nord", _NORD),
    _shared_look("Solarized Dark", "solarized_dark", _SOLARIZED_DARK),
    _shared_look("Solarized Light", "solarized_light", _SOLARIZED_LIGHT),
)}

DEFAULT_THEME_NAME = "modern_dark"
# Settings flag: this profile has been moved to the modern default once.
MODERN_OFFERED_KEY = "theme_modern_offered"

# Style name and palette the application started with, kept the first time a
# theme replaces them so the system theme can put them back.
_native_look: dict = {}
# Colours of the theme in use, for what is painted by hand (OpenGL, QPainter).
_active: dict[str, ThemeColours] = {}


def list_themes() -> list[Theme]:
    """Return the registered themes in stable display order."""
    return list(THEMES.values())


def get_theme(name: str) -> Theme:
    """Return the theme for ``name``, falling back to the default."""
    return THEMES.get(name) or THEMES[DEFAULT_THEME_NAME]


def theme_label(theme: Theme) -> str:
    """The theme's name in the current language (its English label without a translation)."""
    if not theme.label_key:
        return theme.label
    from Imervue.multi_language.language_wrapper import language_wrapper
    return language_wrapper.language_word_dict.get(theme.label_key, theme.label)


def apply_theme(app, name: str) -> str:
    """Apply the named theme to ``app`` and return the name actually used."""
    theme = get_theme(name)
    # While a stylesheet is set, ``app.style()`` is Qt's stylesheet proxy and has
    # no name to restore later, so the old sheet goes before the style is read.
    app.setStyleSheet("")
    if theme.colours is None:
        _active.clear()
        if _native_look:
            app.setStyle(_native_look["style"])
            app.setPalette(_native_look["palette"])
            _native_look.clear()
        app.setStyleSheet(theme.stylesheet)
        return theme.name
    if not _native_look:
        _native_look["style"] = app.style().objectName()
        _native_look["palette"] = app.palette()
    app.setStyle(FUSION_STYLE)
    app.setPalette(build_palette(theme.colours))
    app.setStyleSheet(theme.stylesheet + themed_controls(theme.colours))
    _active["colours"] = theme.colours
    return theme.name


def active_colours() -> ThemeColours:
    """Colours for hand-painted surfaces: the theme in use, or Modern Dark on the system look."""
    return _active.get("colours", MODERN_DARK)


def rgb_floats(colour: str) -> tuple[float, float, float]:
    """``#rrggbb`` as three 0-1 floats, for ``glClearColor`` / ``glColor``."""
    red, green, blue = (int(colour[start:start + 2], 16) / 255 for start in (1, 3, 5))
    return red, green, blue


def offer_modern_theme(settings: dict) -> bool:
    """Move a profile still on the system look to the modern default, once.

    Preferences stored ``"default"`` on every OK, so that value does not show
    the system look was chosen. The first launch with the modern themes
    switches it; the flag set here makes a later pick of *System default* in
    Preferences stay. Returns whether the theme was changed.
    """
    if settings.get(MODERN_OFFERED_KEY):
        return False
    settings[MODERN_OFFERED_KEY] = True
    if settings.get("theme", SYSTEM_THEME_NAME) != SYSTEM_THEME_NAME:
        return False
    settings["theme"] = DEFAULT_THEME_NAME
    return True


def load_and_apply_theme(app) -> str:
    """Read ``theme`` from user settings and apply to ``app``."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    offer_modern_theme(user_setting_dict)
    name = user_setting_dict.get("theme", DEFAULT_THEME_NAME)
    return apply_theme(app, str(name))
