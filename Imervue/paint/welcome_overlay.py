"""Centered welcome hint shown over a fresh, untouched canvas.

Industry convention (Photoshop start screen, Procreate gallery,
 welcome screen) is to drop a "what can I do here?" affordance
in front of the user the very first time they see a blank canvas.
This module is the Paint workspace's take on that pattern:

* a translucent rounded panel positioned at the canvas centre,
* drag-drop hint as the headline,
* "New tab" / "Open file…" buttons that route to the existing file
  menu bridge so we don't duplicate logic,
* optionally a short list of recent files for one-click resume.

Visibility is fully driven by :class:`PaintWorkspace` — show on a
fresh / untouched seed canvas, hide on the first real edit or when
an image is loaded. The widget itself never auto-shows.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from Imervue.paint.shortcut_registry import NEW_TAB_SHORTCUT
from Imervue.paint.tool_icons import tool_icon
from Imervue.system.ui_scale import scaled_px

# Maximum number of recent-file rows surfaced in the panel. Beyond
# that the panel grows tall enough to hide what's underneath.
_MAX_RECENT_ROWS = 3


class WelcomeHint(QFrame):
    """Translucent centred panel inviting the user to start work.

    Emits :attr:`new_requested` / :attr:`open_requested` /
    :attr:`recent_requested` so the workspace stays the single
    authority on what each action means (route to file menu bridge,
    invoke the right dialog, etc.). The widget knows about layout
    and paint, nothing about the underlying file ops.
    """

    new_requested = Signal()
    open_requested = Signal()
    recent_requested = Signal(str)   # absolute path of the chosen recent

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setObjectName("paintWelcome")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            """
            QFrame#paintWelcome {
                background: palette(base);
                border: 1px solid palette(mid);
                border-radius: 16px;
            }
            QLabel {
                color: palette(text);
                background: transparent;
            }
            QPushButton#welcome_create {
                background: palette(highlight);
                color: palette(highlighted-text);
                border: 1px solid palette(highlight);
                border-radius: 6px;
                padding: 0.5em 1em;
            }
            QPushButton#welcome_recent_row {
                text-align: left;
                padding: 0.4em 0.8em;
            }
            """,
        )

        self._title = QLabel(self)
        self._title.setObjectName("welcome_title")
        self._title.setText("Drag an image or PSD here")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        title_font = QFont(self.font())
        if title_font.pixelSize() > 0:
            title_font.setPixelSize(title_font.pixelSize() + scaled_px(4))
        else:
            title_font.setPointSizeF(title_font.pointSizeF() + 3)
        title_font.setWeight(QFont.Weight.DemiBold)
        self._title.setFont(title_font)

        self._subtitle = QLabel(self)
        self._subtitle.setObjectName("welcome_subtitle")
        self._subtitle.setText("or pick a starting point")
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setWordWrap(True)

        self._new_btn = QPushButton("New tab", self)
        self._new_btn.setObjectName("welcome_create")
        self._new_btn.setToolTip(f"Open an empty canvas in a new tab ({NEW_TAB_SHORTCUT})")
        self._open_btn = QPushButton("Open file…", self)
        self._open_btn.setToolTip(
            "Pick an image or .psd from disk to open in this workspace",
        )
        self._new_btn.clicked.connect(self.new_requested)
        self._open_btn.clicked.connect(self.open_requested)

        self._recent_label = QLabel(self)
        self._recent_label.setObjectName("welcome_recent_label")
        self._recent_label.setText("Recent")
        self._recent_label.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self._recent_buttons: list[QPushButton] = []

        self._build_layout()
        self.setVisible(False)
        self.adjustSize()

    # ---- public API ---------------------------------------------------------

    def set_translations(
        self,
        *,
        title: str | None = None,
        subtitle: str | None = None,
        new_label: str | None = None,
        open_label: str | None = None,
        recent_label: str | None = None,
        new_tooltip: str | None = None,
        open_tooltip: str | None = None,
    ) -> None:
        """Allow the workspace to push localised strings in.

        Each parameter is optional; ``None`` keeps the current text.
        Splitting the localisation out of the constructor keeps the
        widget importable from tests that don't want to drag in the
        language wrapper.
        """
        if title is not None:
            self._title.setText(title)
        if subtitle is not None:
            self._subtitle.setText(subtitle)
        if new_label is not None:
            self._new_btn.setText(new_label)
        if open_label is not None:
            self._open_btn.setText(open_label)
        if recent_label is not None:
            self._recent_label.setText(recent_label)
        if new_tooltip is not None:
            self._new_btn.setToolTip(new_tooltip)
        if open_tooltip is not None:
            self._open_btn.setToolTip(open_tooltip)

    def set_recent_paths(self, paths: list[str]) -> None:
        """Re-populate the "Recent" section with up to N paths.

        Each row is a left-aligned button labelled with the file's
        basename; clicking emits :attr:`recent_requested` with the
        absolute path the workspace can then route through its file
        menu bridge. Passing an empty list hides the recent section
        entirely so the panel stays compact for first-time users.
        """
        from pathlib import Path

        for btn in self._recent_buttons:
            self._recent_layout.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
        self._recent_buttons.clear()
        trimmed = list(paths)[:_MAX_RECENT_ROWS]
        self._recent_label.setVisible(bool(trimmed))
        self._recent_scroll.setVisible(bool(trimmed))
        for path in trimmed:
            label = Path(path).name or path
            btn = QPushButton(label, self)
            btn.setObjectName("welcome_recent_row")
            btn.setAccessibleName(label)
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            btn.setToolTip(path)
            btn.clicked.connect(
                lambda _checked=False, p=path: self.recent_requested.emit(p),
            )
            self._recent_layout.addWidget(btn)
            self._recent_buttons.append(btn)
        if self.parentWidget() is not None:
            self.position_centred(self.parentWidget().width(), self.parentWidget().height())

    def position_centred(self, parent_w: int, parent_h: int) -> None:
        """Reposition self at the centre of the parent given its size.

        Pulled out of ``resizeEvent`` so the workspace can call it
        on document changes / window resizes without spawning Qt
        events that ricochet through the canvas's GL paint path.
        """
        if parent_w <= 0 or parent_h <= 0:
            self.move(0, 0)
            return
        width = min(scaled_px(420), max(1, parent_w - scaled_px(12)))
        height = max(1, parent_h - scaled_px(12))
        compact = width < scaled_px(340) or height < scaled_px(360)
        margin = scaled_px(10 if compact else 22)
        self.layout().setContentsMargins(margin, margin, margin, margin)
        inner = max(1, width - 2 * margin)
        buttons = self._new_btn.sizeHint().width() + self._open_btn.sizeHint().width()
        stacked = buttons + self._button_row.spacing() > inner
        self._button_row.setDirection(QBoxLayout.Direction.TopToBottom if stacked
                                      else QBoxLayout.Direction.LeftToRight)
        self._mark.setVisible(not compact)
        self._subtitle.setVisible(not compact)
        self._title.setVisible(height > scaled_px(170) and inner >= scaled_px(130))
        self._recent_label.setVisible(bool(self._recent_buttons))
        self._recent_scroll.hide()
        if self._recent_buttons:
            available = height - self._panel_height(width) - self.layout().spacing()
            row_height = self._recent_buttons[0].sizeHint().height()
            if available >= row_height:
                self._recent_scroll.setFixedHeight(
                    min(available, self._recent_layout.sizeHint().height()),
                )
                self._recent_scroll.show()
                for btn in self._recent_buttons:
                    text = btn.fontMetrics().elidedText(
                        btn.accessibleName(), Qt.TextElideMode.ElideMiddle,
                        max(1, inner - scaled_px(52)),
                    )
                    btn.setText(text.replace("&", "&&"))
            else:
                self._recent_label.hide()
        if self._panel_height(width) > height:
            self._title.hide()
        panel_h = min(height, self._panel_height(width))
        self.setGeometry((parent_w - width) // 2, (parent_h - panel_h) // 2, width, panel_h)

    def _panel_height(self, width: int) -> int:
        return max(self.layout().totalHeightForWidth(width), self.minimumSizeHint().height())

    # ---- internals ---------------------------------------------------------

    def _build_layout(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(scaled_px(28), scaled_px(24), scaled_px(28), scaled_px(24))
        outer.setSpacing(scaled_px(8))
        self._mark = QLabel(self)
        self._mark.setPixmap(tool_icon("brush").pixmap(scaled_px(32), scaled_px(32)))
        self._mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self._mark)
        outer.addWidget(self._title)
        outer.addWidget(self._subtitle)

        button_row = QHBoxLayout()
        self._button_row = button_row
        button_row.setSpacing(scaled_px(8))
        button_row.addWidget(self._new_btn)
        button_row.addWidget(self._open_btn)
        outer.addLayout(button_row)

        outer.addWidget(self._recent_label)
        self._recent_scroll = QScrollArea(self)
        self._recent_scroll.setWidgetResizable(True)
        self._recent_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._recent_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rows = QWidget()
        self._recent_layout = QVBoxLayout(rows)
        self._recent_layout.setContentsMargins(0, 0, 0, 0)
        self._recent_layout.setSpacing(2)
        self._recent_scroll.setWidget(rows)
        outer.addWidget(self._recent_scroll)
        self._recent_scroll.hide()
        self._recent_label.hide()
