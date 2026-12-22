"""The interface typeface and base size.

On Windows, Qt starts with the shell font of the system locale at 9 pt. On a
Chinese, Japanese or Korean system that is a CJK face whose Latin letters and
digits are thin and widely spaced, and 9 pt was small enough that single
controls (the tabs) had been enlarged by hand. Latin text now comes from Segoe
UI, each CJK language from its own system face, and the base size is a little
larger. macOS and Linux keep the desktop's own font.
"""
from __future__ import annotations

import sys

# Body text at 100 % UI scale; the scale in Preferences multiplies it.
BASE_POINT_SIZE = 9.75

_LATIN = ("Segoe UI Variable Text", "Segoe UI")
_CJK = {
    "Traditional_Chinese": "Microsoft JhengHei UI",
    "Chinese": "Microsoft YaHei UI",
    "Japanese": "Yu Gothic UI",
    "Korean": "Malgun Gothic",
}


def ui_font_families(language: str, platform: str = sys.platform) -> list[str]:
    """Font families for *language*, first choice first; empty to keep the system font.

    The language's own CJK face goes ahead of the others, because the same
    character is drawn differently in Chinese, Japanese and Korean.
    """
    if platform != "win32":
        return []
    own = _CJK.get(language)
    others = [family for family in _CJK.values() if family != own]
    return [*_LATIN, *([own] if own else []), *others]


def set_font_families(app, language: str, *, platform: str = sys.platform) -> bool:
    """Switch *app* to the faces for *language* at its current size; whether it changed."""
    families = ui_font_families(language, platform)
    if not families:
        return False
    font = app.font()
    font.setFamilies(families)
    app.setFont(font)
    return True


def apply_ui_font(app, language: str, *, platform: str = sys.platform) -> bool:
    """At startup, before the UI scale: the faces for *language* at the base size.

    A desktop that already uses a larger font keeps its size. Returns whether
    the font was changed.
    """
    if not set_font_families(app, language, platform=platform):
        return False
    font = app.font()
    if font.pointSizeF() < BASE_POINT_SIZE:
        font.setPointSizeF(BASE_POINT_SIZE)
        app.setFont(font)
    return True
