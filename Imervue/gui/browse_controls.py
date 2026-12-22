"""The browse page's location row: thumbnail size, grid / list switch, and where the page is.

The thumbnail size and the grid / list switch could only be reached through the
View menu or a key. :class:`BrowseControls` puts both at the right of the path;
:func:`show_folder_location` is the one way to say the page shows a folder.
"""
from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QSlider, QToolButton, QWidget

from Imervue.gpu_image_view.tile_layout import DEFAULT_THUMBNAIL_SIZE, VALID_THUMBNAIL_SIZES
from Imervue.gui.tool_icons import tool_icon
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.ui_scale import scaled_px

# The slider's stops, small to large; ``None`` shows the photos at full resolution.
SIZE_STOPS: tuple[int | None, ...] = (*VALID_THUMBNAIL_SIZES, None)
_SLIDER_WIDTH_PX = 110
_ICON_PX = 16
# Mode -> (glyph, language key, English)
_MODES = {"grid": ("grid", "view_mode_grid", "Grid"),
          "list": ("list", "view_mode_list", "List")}


def show_folder_location(window, folder: str) -> None:
    """Say that *window*'s browse page shows *folder*: the path bar names it.

    The caption beside the path is for an opened photo, so it is cleared.
    """
    window.filename_label.setText("")
    breadcrumb = getattr(window, "breadcrumb", None)
    if breadcrumb is not None:
        breadcrumb.set_path(folder)


def size_text(size: int | None) -> str:
    """How a thumbnail size reads in the slider's tooltip and to a screen reader."""
    lang = language_wrapper.language_word_dict
    name = (lang.get("thumbnail_size_original", "Original size") if size is None
            else f"{size} x {size}")
    return lang.get("browse_thumbnail_size", "Thumbnail size: {size}").format(size=name)


class BrowseControls(QWidget):
    """A thumbnail-size slider and the grid / list switch.

    Nothing here takes keyboard focus on a click, so the arrow keys keep moving
    through the photos afterwards; Tab still reaches every control.
    """

    size_chosen = Signal(object)    # a size in pixels, or None for the original size
    mode_chosen = Signal(str)       # "grid" or "list"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(scaled_px(4))
        self.size_slider = self._build_slider()
        row.addWidget(self.size_slider)
        row.addSpacing(scaled_px(4))
        self._modes = QButtonGroup(self)
        self.mode_buttons = {mode: self._build_mode_button(mode) for mode in _MODES}
        for button in self.mode_buttons.values():
            self._modes.addButton(button)
            row.addWidget(button)
        self.show_size(DEFAULT_THUMBNAIL_SIZE)
        self.show_mode("grid")

    def _build_slider(self) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName("thumbnailSizeSlider")
        slider.setRange(0, len(SIZE_STOPS) - 1)
        slider.setPageStep(1)
        slider.setFixedWidth(scaled_px(_SLIDER_WIDTH_PX))
        slider.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        # Every new size loads the folder's thumbnails again: a drag applies where it ends.
        slider.setTracking(False)
        slider.sliderMoved.connect(self._describe_size)
        slider.valueChanged.connect(self._on_size_changed)
        return slider

    def _build_mode_button(self, mode: str) -> QToolButton:
        glyph, key, english = _MODES[mode]
        button = QToolButton()
        button.setObjectName(f"browseMode_{mode}")
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setProperty("quiet", True)      # beside the photos: no accent-coloured block
        button.setIcon(tool_icon(glyph, quiet=True))
        side = scaled_px(_ICON_PX)
        button.setIconSize(QSize(side, side))
        text = language_wrapper.language_word_dict.get(key, english)
        button.setToolTip(text)
        button.setAccessibleName(text)
        button.clicked.connect(lambda _checked=False: self.mode_chosen.emit(mode))
        return button

    def _describe_size(self, stop: int) -> None:
        text = size_text(SIZE_STOPS[stop])
        self.size_slider.setToolTip(text)
        self.size_slider.setAccessibleName(text)

    def _on_size_changed(self, stop: int) -> None:
        self._describe_size(stop)
        self.size_chosen.emit(SIZE_STOPS[stop])

    def show_size(self, size: int | None) -> None:
        """Move the slider to *size* (from the View menu or Ctrl+wheel) without re-applying it."""
        if size not in SIZE_STOPS:
            size = DEFAULT_THUMBNAIL_SIZE
        stop = SIZE_STOPS.index(size)
        with QSignalBlocker(self.size_slider):
            self.size_slider.setValue(stop)
        self._describe_size(stop)

    def show_mode(self, mode: str) -> None:
        """Mark *mode* as the current one; the list has no thumbnails to size."""
        self.mode_buttons[mode].setChecked(True)
        self.size_slider.setVisible(mode == "grid")
