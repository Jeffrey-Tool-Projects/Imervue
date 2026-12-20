"""Layer dock."""
from __future__ import annotations


from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDockWidget,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Imervue.multi_language.language_wrapper import language_wrapper

from Imervue.paint.docks._helpers import (
    _array_to_icon,
    _blend_mode_combo,
    _make_glyph_button,
    _slider,
    layer_row_label,
)
from Imervue.paint.docks.layers_edits import LayerEditHandlersMixin
from Imervue.paint.docks.layers_stack import LayerStackActionsMixin
from Imervue.system.ui_scale import scaled_px


def _layer_index_for_row(visible_indices, row: int) -> int:
    """Map a dock row to the true layer index, honouring the search filter.

    The dock draws the stack newest-first (each row is ``insertItem(0, …)``), so
    the visible rows are the filtered layer indices in DESCENDING order. Reduces
    to ``layer_count - 1 - row`` when nothing is filtered; the old arithmetic
    ignored the filter and selected the wrong layer while a search was active.
    Returns ``-1`` for an out-of-range row.
    """
    ordered = sorted(visible_indices, reverse=True)
    return ordered[row] if 0 <= row < len(ordered) else -1


def _with_shortcut(label: str, shortcuts, action_id: str) -> str:
    """``label`` followed by the action's hotkey in brackets, when it has one.

    An empty ``action_id``, an id the registry does not know, or an unbound
    hotkey all return the bare label, so no tooltip ends in ``()``.
    """
    if not action_id:
        return label
    try:
        hotkey = shortcuts.get(action_id)
    except KeyError:
        return label
    return f"{label} ({hotkey})" if hotkey else label


class LayerDock(LayerStackActionsMixin, LayerEditHandlersMixin, QDockWidget):
    """Layer list bound to a :class:`Imervue.paint.document.PaintDocument`.

    Reflects the document's stack, lets the user reorder / add / remove
    / toggle visibility, and edits the active layer's opacity and blend
    mode. The dock subscribes to the document's listener channel so
    external changes (e.g. a tool that adds a layer) refresh the
    visible state automatically.
    """

    edit_committed = Signal()

    def __init__(self, document=None, parent=None):
        from Imervue.paint.layer_thumbnail import ThumbnailCache
        lang = language_wrapper.language_word_dict
        super().__init__(lang.get("paint_dock_layers", "Layers"), parent)
        self._document = document
        self._suspend = False
        self._search_query = ""
        self._thumbnail_cache = ThumbnailCache()
        self._thumbnail_size = scaled_px(44)

        body = QWidget()
        layout = QVBoxLayout(body)
        self._search = self._build_search_edit(lang)
        layout.addWidget(self._search)
        self._list = self._build_layer_list()
        layout.addWidget(self._list, stretch=1)
        layout.addLayout(self._build_action_row(lang))
        layout.addLayout(self._build_lock_row(lang))

        opacity_label = QLabel()
        layout.addWidget(opacity_label)
        self._opacity = _slider(0, 100, 100)
        opacity_label.setBuddy(self._opacity)
        opacity_title = lang.get("paint_layers_opacity", "Opacity:")
        self._opacity.setAccessibleName(opacity_title)
        opacity_label.setText(f"{opacity_title} 100%")
        self._opacity.valueChanged.connect(
            lambda value: opacity_label.setText(f"{opacity_title} {value}%"))
        self._opacity.valueChanged.connect(self._on_opacity_changed)
        layout.addWidget(self._opacity)

        layout.addWidget(QLabel(lang.get("paint_layers_blend", "Blend:")))
        self._blend = _blend_mode_combo(lang)
        self._blend.currentIndexChanged.connect(self._on_blend_changed)
        layout.addWidget(self._blend)

        self.setWidget(body)

        if self._document is not None:
            self._unsubscribe = self._document.listen(self.refresh)
            self.destroyed.connect(lambda *_: self._unsubscribe())
            self.refresh()

    def _build_search_edit(self, lang) -> QLineEdit:
        """Clearable name filter for the layer list."""
        search = QLineEdit()
        search.setPlaceholderText(
            lang.get("paint_layers_search", "Search layers…"),
        )
        search.setClearButtonEnabled(True)
        search.setToolTip(
            lang.get(
                "paint_layers_search_tooltip",
                "Filter the layer list by name — case-insensitive substring match",
            ),
        )
        search.textChanged.connect(self._on_search_changed)
        return search

    def _build_layer_list(self) -> QListWidget:
        """Thumbnail list of the stack, renamed inline with F2 or a second click."""
        from PySide6.QtWidgets import QAbstractItemView
        layer_list = QListWidget()
        layer_list.setIconSize(
            QPixmap(self._thumbnail_size, self._thumbnail_size).size(),
        )
        layer_list.currentRowChanged.connect(self._on_row_changed)
        layer_list.itemChanged.connect(self._on_item_changed)
        # F2 enters inline rename on the active layer — the page dock
        # uses the same trigger pair so the muscle memory transfers.
        # Double-click stays free for layer-mask edit so we don't add
        # DoubleClicked here.
        layer_list.setEditTriggers(
            QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.SelectedClicked,
        )
        # Drag a row to restack the layers.
        layer_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        layer_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        layer_list.model().rowsMoved.connect(self._on_rows_moved)
        return layer_list

    def _build_action_row(self, lang) -> QHBoxLayout:
        """Add / remove / move / duplicate buttons and the adjustment-layer popup."""
        row = QHBoxLayout()
        # Tooltip text appends the keybind from the shortcut registry so
        # the affordance is discoverable: hovering "+" reveals
        # ``Add layer (Ctrl+Shift+N)`` rather than just the glyph.
        from Imervue.paint.shortcut_registry import load_shortcuts
        shortcuts = load_shortcuts()
        self._shortcut_buttons: list[tuple[QToolButton, str, str]] = []
        for key, fallback, slot, tooltip_key, tooltip_fallback, action_id in (
            ("paint_layers_add", "+", self._on_add,
             "paint_layers_add_tooltip", "Add layer", "paint.layer.add"),
            ("paint_layers_remove", "−", self._on_remove,
             "paint_layers_remove_tooltip", "Delete layer", ""),
            ("paint_layers_up", "↑", lambda: self._on_move(up=True),
             "paint_layers_up_tooltip", "Move layer up", "paint.layer.move_up"),
            ("paint_layers_down", "↓", lambda: self._on_move(up=False),
             "paint_layers_down_tooltip", "Move layer down", "paint.layer.move_down"),
            ("paint_layers_duplicate", "⧉", self._on_duplicate,
             "paint_layers_duplicate_tooltip", "Duplicate layer",
             "paint.layer.duplicate"),
        ):
            icon = "duplicate_layer" if key == "paint_layers_duplicate" else None
            btn = _make_glyph_button(icon=icon)
            btn.setText(lang.get(key, fallback))
            label = lang.get(tooltip_key, tooltip_fallback)
            btn.setAccessibleName(label)
            btn.setToolTip(_with_shortcut(label, shortcuts, action_id))
            self._shortcut_buttons.append((btn, label, action_id))
            btn.clicked.connect(slot)
            row.addWidget(btn)
        # Dedicated "add adjustment layer" entry — raster paint apps' Layer
        # palette has the same affordance under a separate icon. The
        # ``+◐`` glyph (plus + half-tone disc) marks it as an
        # adjustment-only insert vs the plain ``+`` raster add.
        adj_btn = _make_glyph_button(icon="adjustment_layer")
        adj_btn.setText(
            lang.get("paint_layers_add_adjustment", "+◐"),
        )
        adj_btn.setToolTip(
            lang.get(
                "paint_layers_add_adjustment_tooltip",
                "Add adjustment layer…",
            ),
        )
        adj_btn.setAccessibleName(adj_btn.toolTip())
        adj_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        adj_btn.setMenu(self._build_adjustment_menu())
        row.addWidget(adj_btn)
        row.addStretch(1)
        return row

    def _build_lock_row(self, lang) -> QHBoxLayout:
        """Per-layer locks.

        Alpha lock is the most-requested affordance (Photoshop's
        "Transparency" lock) so it sits on the active layer alongside
        opacity / blend rather than buried in a context menu.
        """
        lock_row = QHBoxLayout()
        self._lock_alpha_btn = _make_glyph_button(icon="lock_alpha")
        self._lock_alpha_btn.setText(
            lang.get("paint_layers_lock_alpha", "🔒α"),
        )
        self._lock_alpha_btn.setCheckable(True)
        self._lock_alpha_btn.setToolTip(
            lang.get(
                "paint_layers_lock_alpha_tooltip",
                "Lock transparency — paint only where the active layer "
                "already has pixels (Photoshop ⊠ Transparency)",
            ),
        )
        self._lock_alpha_btn.setAccessibleName(self._lock_alpha_btn.toolTip())
        self._lock_alpha_btn.toggled.connect(self._on_lock_alpha_toggled)
        lock_row.addWidget(self._lock_alpha_btn)
        lock_row.addStretch(1)
        return lock_row

    def set_document(self, document) -> None:
        if self._document is document:
            return
        # Drop the previous document's listener before rebinding — otherwise
        # every background document keeps this dock's refresh callback, and a
        # mutation there (autosave, an undo on another tab) spuriously fires
        # refresh() and resets the selected row.
        old_unsubscribe = getattr(self, "_unsubscribe", None)
        if callable(old_unsubscribe):
            old_unsubscribe()
        self._unsubscribe = None
        self._document = document
        if document is None:
            self._list.clear()
            return
        self._unsubscribe = document.listen(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        if self._document is None:
            return
        self._suspend = True
        try:
            self._list.clear()
            visible_indices = self._filtered_indices()
            active_idx = self._document.active_layer_index()
            active_item = None
            for idx, layer in enumerate(self._document.layers()):
                if idx not in visible_indices:
                    continue
                # Stack drawn top-down — most-recently-added layer at the
                # top of the visual list, matching raster paint apps / Photoshop.
                # The displayed row index ignores filtered-out rows so
                # the search produces a tight list rather than gappy.
                group = self._document.group(layer.group) if layer.group else None
                item = QListWidgetItem(layer_row_label(layer, group is None or group.visible))
                item.setFlags(
                    item.flags()
                    | Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsEditable,
                )
                item.setCheckState(
                    Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked,
                )
                item.setData(Qt.ItemDataRole.UserRole, idx)
                # Thumbnail — cached by content so a no-op refresh is
                # cheap. Falls back to a blank pixmap for an empty image.
                thumb_arr = self._thumbnail_cache.get(
                    layer.image, size=self._thumbnail_size,
                )
                item.setIcon(_array_to_icon(thumb_arr))
                # Insertion order = newest-first; we walk the stack
                # top-down by appending in reverse-active order. Use
                # insertItem(0, ...) so each new entry stacks on top.
                self._list.insertItem(0, item)
                if idx == active_idx:
                    active_item = item
            selected = active_item is not None
            if selected:
                self._list.setCurrentItem(active_item)
            for button, _, action in self._shortcut_buttons:
                button.setEnabled(selected or action == "paint.layer.add")
            self._blend.setEnabled(selected)
            self._opacity.setEnabled(selected)
            active = self._document.active_layer()
            if active is not None:
                self._opacity.setValue(int(round(active.opacity * 100)))
                self._blend.setCurrentIndex(self._blend.findData(active.blend_mode))
                self._lock_alpha_btn.setChecked(bool(active.lock_alpha))
                self._lock_alpha_btn.setEnabled(selected)
            else:
                self._lock_alpha_btn.setChecked(False)
                self._lock_alpha_btn.setEnabled(False)
        finally:
            self._suspend = False

    def _filtered_indices(self) -> set[int]:
        """Return the set of layer indices that survive the search filter."""
        if not self._search_query.strip():
            return set(range(self._document.layer_count))
        return set(self._document.find_layers(self._search_query))

    def show_shortcuts(self, shortcuts) -> None:
        """Re-label the button tooltips with ``shortcuts`` (a ``ShortcutRegistry``)."""
        for button, label, action_id in self._shortcut_buttons:
            button.setToolTip(_with_shortcut(label, shortcuts, action_id))

    def _row_to_layer_index(self, row: int) -> int:
        if self._document is None:
            return -1
        return _layer_index_for_row(self._filtered_indices(), row)


# ---------------------------------------------------------------------------
# Navigator dock — minimap of the canvas
# ---------------------------------------------------------------------------
