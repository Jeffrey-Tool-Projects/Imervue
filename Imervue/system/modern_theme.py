"""One colour set, a ``QPalette`` and a stylesheet: the look every built-in theme shares.

The chrome around a photo is a true neutral grey: a tinted surround shifts how
the eye reads the colours of the picture beside it. The accent (selection,
focus outlines, main actions) is the sky blue of the app icon; its sun yellow is
kept for the keyboard focus on the thumbnail wall and for rating stars.

A theme runs on Qt's Fusion style with a full palette, so every control takes
the colours without a rule of its own, and the stylesheet shapes the chrome:
workspace tabs, dock title bars, thin scroll bars, inputs and buttons. Check
boxes, combo boxes and spin boxes need image files for their ticks and arrows;
:mod:`Imervue.system.theme_controls` adds those when the theme is applied.

Every length that should follow the text is written in ``em``, so the UI scale
(a larger application font) enlarges paddings together with the text.
"""
from __future__ import annotations

from dataclasses import dataclass

FUSION_STYLE = "Fusion"


@dataclass(frozen=True)
class ThemeColours:
    """The colours one theme is built from (``#rrggbb`` strings)."""

    window: str        # window and panel background
    surface: str       # inputs, lists, menus
    raised: str        # buttons, hovered rows
    border: str
    text: str
    muted: str         # disabled and secondary text
    accent: str
    accent_text: str   # text on the accent colour
    link: str
    canvas: str = "#141414"   # behind the photos: thumbnail wall, Deep Zoom, Modify, Video Edit
    focus: str = "#ffc83d"    # keyboard focus on the wall, rating stars


MODERN_DARK = ThemeColours(
    window="#1c1c1c", surface="#252525", raised="#333333", border="#454545",
    text="#ededed", muted="#a8a8a8", accent="#5ab4e0", accent_text="#08202f",
    link="#86cbec",
)

MODERN_LIGHT = ThemeColours(
    window="#f1f1f1", surface="#ffffff", raised="#e4e4e4", border="#c6c6c6",
    text="#1d1d1d", muted="#5a5a5a", accent="#14689a", accent_text="#ffffff",
    link="#125a86", canvas="#d6d6d6", focus="#9a5800",
)

_TEMPLATE = """
QToolTip {{ color: {text}; background-color: {raised}; border: 1px solid {border};
           padding: 0.25em 0.5em; }}

QMainWindow::separator {{ background: {window}; width: 5px; height: 5px; }}
QMainWindow::separator:hover {{ background: {accent}; }}
QSplitter::handle {{ background: {window}; }}
QSplitter::handle:hover {{ background: {accent}; }}

QDockWidget {{ font-weight: 600; }}
QDockWidget::title {{ background: {window}; padding: 0.55em 0.75em; text-align: left; }}
QDockWidget::close-button, QDockWidget::float-button {{ border-radius: 3px; }}
QDockWidget::close-button:hover, QDockWidget::float-button:hover {{ background: {raised}; }}
QScrollArea#dockPanelScroll, QScrollArea#paintToolPalette {{ background: {window}; border: 0; }}
QScrollArea#paintToolPalette > QWidget, QScrollArea#paintToolPalette > QWidget > QWidget,
QScrollArea#paintOptionsScroll > QWidget, QScrollArea#paintOptionsScroll > QWidget > QWidget {{
    background: {window}; }}
QFrame#toolGroupSeparator {{ color: {border}; }}

QToolBar {{ background: {window}; border: 0; spacing: 4px; padding: 0.25em; }}
QToolBar#paint_toolbar_tools {{ border-right: 1px solid {border}; }}
QToolBar#paint_toolbar_options {{ border-bottom: 1px solid {border}; }}

QMenuBar {{ background: {window}; }}
QMenuBar::item {{ background: transparent; padding: 0.35em 0.7em; border-radius: 4px; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {raised}; }}
QMenu {{ background: {surface}; border: 1px solid {border}; padding: 0.3em; }}
QMenu::item {{ padding: 0.4em 2em 0.4em 2em; border-radius: 4px; }}
QMenu::item:selected {{ background: {accent}; color: {accent_text}; }}
QMenu::item:disabled {{ color: {muted}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 0.3em 0.5em; }}
QMenu::indicator {{ width: 1em; height: 1em; left: 0.5em; }}

QTabWidget::pane {{ border: 0; border-top: 1px solid {border}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; color: {muted}; border: 0;
               padding: 0.45em 0.9em; }}
QTabBar::tab:top {{ border-bottom: 2px solid transparent; }}
QTabBar::tab:bottom {{ border-top: 2px solid transparent; }}
QTabBar::tab:hover {{ color: {text}; background: {raised}; }}
QTabBar::tab:selected {{ color: {text}; }}
QTabBar::tab:top:selected {{ border-bottom-color: {accent}; }}
QTabBar::tab:bottom:selected {{ border-top-color: {accent}; }}
QTabWidget#workspaceTabs > QTabBar::tab {{ padding: 0.5em 1.1em; font-weight: 600; }}
QMainWindow QTabBar::tab:bottom {{ padding: 0.45em 0.65em; }}
QToolButton#commandSearch {{ background: {surface}; border: 1px solid {border};
    color: {muted}; padding: 0.25em 0.8em; margin: 0.25em 0.5em; }}
QToolButton#commandSearch:hover {{ border-color: {accent}; color: {text}; }}
QLabel#currentFilename {{ color: {muted}; padding: 0.2em 0.5em; }}

QPushButton {{ background: {raised}; border: 1px solid {border}; border-radius: 5px;
              padding: 0.4em 1em; }}
QPushButton:hover {{ border-color: {accent}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {accent}; }}
QPushButton:pressed, QPushButton:checked {{ background: {accent}; color: {accent_text};
                                            border-color: {accent}; }}
QPushButton:disabled {{ color: {muted}; border-color: {border}; background: {window}; }}
QPushButton:default {{ border-color: {accent}; }}
QPushButton[primary="true"], QDialogButtonBox QPushButton:default {{
    background: {accent}; color: {accent_text}; border-color: {accent}; }}
QPushButton[primary="true"]:hover, QPushButton[primary="true"]:focus,
QDialogButtonBox QPushButton:default:hover {{ border-color: {text}; }}
QPushButton[primary="true"]:pressed, QDialogButtonBox QPushButton:default:pressed {{
    background: {raised}; color: {text}; }}
QPushButton[primary="true"]:disabled, QDialogButtonBox QPushButton:default:disabled {{
    color: {muted}; border-color: {border}; background: {window}; }}

QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 5px;
              padding: 0.3em 0.5em; }}
QToolButton:hover {{ background: {raised}; border-color: {border}; }}
QToolButton:pressed, QToolButton:checked {{ background: {accent}; color: {accent_text};
                                            border-color: {accent}; }}
QToolButton:disabled {{ color: {muted}; }}
QToolButton[quiet="true"]:checked, QPushButton[quiet="true"]:checked {{
    background: {raised}; color: {text}; border-color: {muted}; }}
QToolButton#treeSortOptions::menu-indicator {{ image: none; }}
QToolButton[paintTool="true"] {{ padding: 0; }}
QToolButton[paintTool="true"]:focus {{ border: 2px solid {text}; }}

QLineEdit, QPlainTextEdit, QTextEdit {{
    background: {surface}; border: 1px solid {border}; border-radius: 5px;
    padding: 0.35em 0.55em; selection-background-color: {accent};
    selection-color: {accent_text};
}}
QLineEdit:hover {{ border-color: {muted}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {accent}; }}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled {{
    color: {muted}; background: {window}; }}

QAbstractItemView {{ background: {surface}; alternate-background-color: {window};
                    border: 1px solid {border}; border-radius: 5px; outline: 0; }}
QAbstractItemView::item {{ padding: 0.2em; }}
QHeaderView::section {{ background: {window}; color: {muted}; border: 0;
                       border-bottom: 1px solid {border}; padding: 0.35em 0.6em; }}

QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {border}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 2em; }}
QScrollBar::handle:horizontal {{ min-width: 2em; }}
QScrollBar::handle:hover {{ background: {muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSlider::groove:horizontal {{ height: 4px; background: {border}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {text}; width: 14px; margin: -5px 0;
                             border-radius: 7px; }}
QSlider::groove:vertical {{ width: 4px; background: {border}; border-radius: 2px; }}
QSlider::add-page:vertical {{ background: {accent}; border-radius: 2px; }}
QSlider::handle:vertical {{ background: {text}; height: 14px; margin: 0 -5px;
                           border-radius: 7px; }}
QSlider::handle:hover {{ background: {accent}; }}
QSlider::handle:disabled {{ background: {muted}; }}
QSlider::sub-page:horizontal:disabled, QSlider::add-page:vertical:disabled {{
    background: {muted}; }}

QProgressBar {{ background: {surface}; border: 1px solid {border}; border-radius: 5px;
               text-align: center; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 4px; }}

QGroupBox {{ border: 0; border-top: 1px solid {border}; margin-top: 1.6em;
            padding-top: 0.5em; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; top: 0.2em; padding: 0 0.6em 0 0;
                   color: {text}; font-weight: 600; }}

QStatusBar {{ background: {window}; border-top: 1px solid {border}; }}
QStatusBar::item {{ border: 0; }}
QWidget#imageFilterBar QLabel {{ color: {muted}; }}
QWidget#imageFilterBar QLabel#filterFeedback {{ color: {link}; }}
QLabel#welcome_subtitle, QLabel#welcome_recent_label {{ color: {muted}; }}
QFrame#browserWelcome {{ background: {surface}; border: 1px solid {border}; border-radius: 8px; }}
QLabel#emptyStateSubtitle {{ color: {muted}; }}
QFrame#videoEditPreview {{ background: {canvas}; }}
QWidget[photoCanvas="true"] {{ background: {canvas}; color: {text}; }}
QFrame#workspaceWelcome {{ background: {surface}; border: 1px solid {border};
    border-radius: 8px; }}
QLabel#workspaceHeading {{ font-weight: 600; color: {text}; }}
QLabel#workspaceDescription {{ color: {muted}; }}
QTabWidget#petSettingsTabs > QTabBar::tab,
QTabWidget#modifyPropertyTabs > QTabBar::tab {{ padding: 0.5em 0.9em; font-weight: 600; }}
QWidget#petWorkspace QGroupBox {{ background: {surface}; }}
QToolBar#puppetWorkspaceToolbar {{ border-bottom: 1px solid {border}; }}
"""


def build_stylesheet(colours: ThemeColours) -> str:
    """The stylesheet that shapes the chrome in *colours*."""
    return _TEMPLATE.format(
        window=colours.window, surface=colours.surface, raised=colours.raised,
        border=colours.border, text=colours.text, muted=colours.muted,
        accent=colours.accent, accent_text=colours.accent_text,
        link=colours.link, canvas=colours.canvas,
    )


def palette_roles(colours: ThemeColours) -> dict[str, str]:
    """``QPalette.ColorRole`` name -> colour for the active and inactive groups."""
    return {
        "Window": colours.window,
        "WindowText": colours.text,
        "Base": colours.surface,
        "AlternateBase": colours.window,
        "ToolTipBase": colours.raised,
        "ToolTipText": colours.text,
        "Text": colours.text,
        "Button": colours.raised,
        "ButtonText": colours.text,
        "BrightText": colours.accent_text,
        "Highlight": colours.accent,
        "HighlightedText": colours.accent_text,
        "Link": colours.link,
        "LinkVisited": colours.link,
        "PlaceholderText": colours.muted,
        "Light": colours.raised,
        "Midlight": colours.raised,
        "Mid": colours.border,
        "Dark": colours.border,
        "Shadow": colours.window,
    }


# Roles that turn to the muted colour on a disabled widget.
DISABLED_TEXT_ROLES = ("WindowText", "Text", "ButtonText", "HighlightedText")


def build_palette(colours: ThemeColours):
    """A ``QPalette`` carrying *colours*, with muted text for disabled widgets."""
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    for role_name, colour in palette_roles(colours).items():
        palette.setColor(getattr(QPalette.ColorRole, role_name), QColor(colour))
    disabled = QPalette.ColorGroup.Disabled
    for role_name in DISABLED_TEXT_ROLES:
        palette.setColor(disabled, getattr(QPalette.ColorRole, role_name), QColor(colours.muted))
    palette.setColor(disabled, QPalette.ColorRole.Highlight, QColor(colours.border))
    return palette
