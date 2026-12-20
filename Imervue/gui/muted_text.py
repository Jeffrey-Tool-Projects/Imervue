"""Secondary ("hint") text that stays readable on every theme.

Hints under controls were painted ``#888`` everywhere: on the light themes
that grey reaches only about 3.2:1 against the window, below the 4.5:1 that
WCAG AA asks of small text. The hint colour is now the theme's own text
colour faded towards the window background only as far as that contrast
allows, so it reads as secondary yet stays legible in every theme.
"""
from __future__ import annotations

MIN_CONTRAST = 4.5
_FADE = 0.45          # how far towards the background a hint starts out


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG relative luminance of an sRGB colour."""
    r, g, b = (_channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    """WCAG contrast ratio between two sRGB colours (1 to 21)."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def faded_text(text: tuple[int, int, int], background: tuple[int, int, int],
               *, min_ratio: float = MIN_CONTRAST) -> tuple[int, int, int]:
    """*text* moved towards *background* as far as *min_ratio* contrast still holds."""
    fade = _FADE
    while fade > 0:
        mixed = tuple(round(t + (bg - t) * fade) for t, bg in zip(text, background, strict=True))
        if contrast_ratio(mixed, background) >= min_ratio:
            return mixed
        fade = round(fade - 0.05, 2)
    return tuple(text)


def muted_text_color() -> str:
    """The hint colour for the theme in use, as ``#rrggbb``."""
    from PySide6.QtGui import QGuiApplication, QPalette
    app = QGuiApplication.instance()
    palette = app.palette() if app is not None else QPalette()
    text = palette.color(QPalette.ColorRole.WindowText)
    window = palette.color(QPalette.ColorRole.Window)
    r, g, b = faded_text((text.red(), text.green(), text.blue()),
                         (window.red(), window.green(), window.blue()))
    return f"#{r:02x}{g:02x}{b:02x}"


def hint_style(px: float | None = None) -> str:
    """A style sheet for a hint label: the readable muted colour, and a size if given."""
    from Imervue.system.ui_scale import font_px
    size = f" {font_px(px)}" if px is not None else ""
    return f"color: {muted_text_color()};{size}"
