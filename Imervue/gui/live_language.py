"""Switch the UI language while Imervue runs, without rebuilding any window.

Every open window, dock, dialog, menu and action keeps the strings it was
built with, so the switch walks them and swaps each text that is a known UI
string of the old language for its new-language counterpart
(:mod:`Imervue.multi_language.retranslation`). Text built on demand (status
messages, menus rebuilt when opened, generated tooltips) reads the new
dictionary on its own; Qt's own strings follow the reinstalled ``qtbase``
translator.
"""
from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterable, Mapping

import shiboken6
from PySide6.QtGui import QAction, Qt
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox,
    QGroupBox, QLabel, QLineEdit, QListWidget, QPlainTextEdit, QTabBar,
    QTableWidget, QTextEdit, QToolBox, QTreeWidget, QTreeWidgetItem, QWidget,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.retranslation import merge_lookups, text_lookup, translate_text
from Imervue.plugin.plugin_manager import apply_saved_language
from Imervue.system.qt_translations import install_qt_translations
from Imervue.system.ui_font import set_font_families
from Imervue.user_settings.user_setting_dict import user_setting_dict

logger = logging.getLogger("Imervue.live_language")

# Rigora (Puppet / Desktop Pet tabs) keeps its own dictionaries; follow it
# only once the host has imported it, never import it just for a switch.
_RIGORA_LANGUAGE_MODULE = "rigora.i18n.language_wrapper"
_ENGLISH = "English"
_FIRST_CUSTOM_ITEM = "imervueFirstCustomItem"


def preserve_item_names(widget: QComboBox | QListWidget, *, first: int = 0) -> None:
    """Keep user names from row *first* onward intact when switching languages."""
    widget.setProperty(_FIRST_CUSTOM_ITEM, first)


def _translated_rows(widget: QComboBox | QListWidget) -> range:
    first = widget.property(_FIRST_CUSTOM_ITEM)
    return range(widget.count() if first is None else min(first, widget.count()))


def literal_text(text: str) -> str:
    """Keep literal user text intact in messages and tooltips that infer rich text."""
    if Qt.mightBeRichText(text):
        return Qt.convertFromPlainText(text, Qt.WhiteSpaceMode.WhiteSpacePre)
    return text


class UserNameComboBox(QComboBox):
    """Keep user names intact across language switches and expose elided names on hover."""

    def __init__(self, *, first: int = 0) -> None:
        super().__init__()
        preserve_item_names(self, first=first)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(10)
        self.currentIndexChanged.connect(self.refresh_name_tip)

    def name_tip(self) -> str:
        """Return the full user name for the tooltip, or an empty string for a prompt."""
        if self.currentIndex() < self.property(_FIRST_CUSTOM_ITEM):
            return ""
        return literal_text(self.currentText())

    def refresh_name_tip(self) -> None:
        """Update the tooltip to match the current selection."""
        self.setToolTip(self.name_tip())


def _language_wrappers() -> list:
    wrappers = [language_wrapper]
    rigora = sys.modules.get(_RIGORA_LANGUAGE_MODULE)
    if rigora is not None:
        wrappers.append(rigora.language_wrapper)
    return wrappers


def switch_language(language: str) -> bool:
    """Make *language* the UI language now and retranslate every open window.

    Returns ``False`` (and changes nothing) for a language no dictionary or
    plugin provides; ``True`` once it is active, including when it already was.
    """
    if language == language_wrapper.language:
        return True
    wrappers = _language_wrappers()
    # Snapshots: the active dictionary is refilled in place by the switch.
    previous = [(wrapper, dict(wrapper.language_word_dict)) for wrapper in wrappers]
    apply_saved_language(language)
    if language_wrapper.language != language:
        logger.warning("Language %r is not available; keeping %r",
                       language, language_wrapper.language)
        return False
    for wrapper in wrappers[1:]:
        wrapper.reset_language(language)
    user_setting_dict["language"] = language
    app = QApplication.instance()
    if app is None:
        return True
    install_qt_translations(app, language)
    set_font_families(app, language)
    lookup = merge_lookups(*(
        text_lookup(old_words, wrapper.language_word_dict,
                    wrapper.choose_language_dict.get(_ENGLISH, {}))
        for wrapper, old_words in previous
    ))
    changed = retranslate_widgets(app.topLevelWidgets(), lookup)
    from Imervue.menu.menu_mnemonics import refresh_menu_mnemonics
    refresh_menu_mnemonics(app.topLevelWidgets())
    logger.info("Switched language to %s; %d text(s) retranslated", language, changed)
    return True


def retranslate_widgets(roots: Iterable[QWidget], lookup: Mapping[str, str]) -> int:
    """Retranslate *roots*, their child widgets and every action they own or show.

    Each object is visited once, so a text already in the new language is never
    looked up a second time. Returns how many texts changed.
    """
    widgets, actions = _collect(roots)
    changed = sum(_retranslate_widget(widget, lookup) for widget in widgets)
    changed += sum(_retranslate_action(action, lookup) for action in actions)
    for widget in widgets:
        if shiboken6.isValid(widget):
            widget.update()
    return changed


def _collect(roots: Iterable[QWidget]) -> tuple[list[QWidget], list[QAction]]:
    widgets: dict[int, QWidget] = {}
    actions: dict[int, QAction] = {}
    for root in roots:
        if not shiboken6.isValid(root):
            continue
        for widget in (root, *root.findChildren(QWidget)):
            widgets.setdefault(shiboken6.getCppPointer(widget)[0], widget)
        for action in root.findChildren(QAction):
            actions.setdefault(shiboken6.getCppPointer(action)[0], action)
    for widget in widgets.values():
        for action in widget.actions():
            actions.setdefault(shiboken6.getCppPointer(action)[0], action)
    return list(widgets.values()), list(actions.values())


def _swap(getter: Callable[[], str], setter: Callable[[str], None],
          lookup: Mapping[str, str]) -> int:
    translated = translate_text(getter(), lookup)
    if translated is None:
        return 0
    setter(translated)
    return 1


def _retranslate_action(action: QAction, lookup: Mapping[str, str]) -> int:
    if not shiboken6.isValid(action):
        return 0
    try:
        return (_swap(action.text, action.setText, lookup)
                + _swap(action.toolTip, action.setToolTip, lookup)
                + _swap(action.statusTip, action.setStatusTip, lookup)
                + _swap(action.whatsThis, action.setWhatsThis, lookup))
    except RuntimeError:
        logger.debug("action deleted while retranslating", exc_info=True)
        return 0


def _retranslate_widget(widget: QWidget, lookup: Mapping[str, str]) -> int:
    if not shiboken6.isValid(widget):
        return 0
    try:
        changed = (_swap(widget.windowTitle, widget.setWindowTitle, lookup)
                   + _swap(widget.statusTip, widget.setStatusTip, lookup)
                   + _swap(widget.whatsThis, widget.setWhatsThis, lookup)
                   + _swap(widget.accessibleName, widget.setAccessibleName, lookup))
        if not isinstance(widget, UserNameComboBox) or widget.toolTip() != widget.name_tip():
            changed += _swap(widget.toolTip, widget.setToolTip, lookup)
        for kind, handler in _TYPE_HANDLERS:
            if isinstance(widget, kind):
                changed += handler(widget, lookup)
        return changed
    except RuntimeError:
        logger.debug("widget deleted while retranslating", exc_info=True)
        return 0


def _text_widget(widget, lookup) -> int:
    return _swap(widget.text, widget.setText, lookup)


def _placeholder(widget, lookup) -> int:
    return _swap(widget.placeholderText, widget.setPlaceholderText, lookup)


def _group_box(widget: QGroupBox, lookup) -> int:
    return _swap(widget.title, widget.setTitle, lookup)


def _spin_box(widget: QAbstractSpinBox, lookup) -> int:
    changed = _swap(widget.specialValueText, widget.setSpecialValueText, lookup)
    for getter, setter in (("prefix", "setPrefix"), ("suffix", "setSuffix")):
        if hasattr(widget, getter):
            changed += _swap(getattr(widget, getter), getattr(widget, setter), lookup)
    return changed


def _tab_bar(bar: QTabBar, lookup) -> int:
    changed = 0
    for index in range(bar.count()):
        changed += _swap(lambda i=index: bar.tabText(i),
                         lambda text, i=index: bar.setTabText(i, text), lookup)
        changed += _swap(lambda i=index: bar.tabToolTip(i),
                         lambda text, i=index: bar.setTabToolTip(i, text), lookup)
    return changed


def _tool_box(box: QToolBox, lookup) -> int:
    changed = 0
    for index in range(box.count()):
        changed += _swap(lambda i=index: box.itemText(i),
                         lambda text, i=index: box.setItemText(i, text), lookup)
        changed += _swap(lambda i=index: box.itemToolTip(i),
                         lambda text, i=index: box.setItemToolTip(i, text), lookup)
    return changed


def _combo_box(combo: QComboBox, lookup) -> int:
    changed = 0
    for index in _translated_rows(combo):
        changed += _swap(lambda i=index: combo.itemText(i),
                         lambda text, i=index: combo.setItemText(i, text), lookup)
    return changed


def _item(item, lookup) -> int:
    """Retranslate the text and tooltip of a list or table item."""
    if item is None:
        return 0
    return (_swap(item.text, item.setText, lookup)
            + _swap(item.toolTip, item.setToolTip, lookup))


def _tree_item(item: QTreeWidgetItem | None, lookup, columns: int) -> int:
    """Retranslate the text and tooltip of every column of a tree item."""
    if item is None:
        return 0
    changed = 0
    for column in range(columns):
        changed += _swap(lambda c=column: item.text(c),
                         lambda text, c=column: item.setText(c, text), lookup)
        changed += _swap(lambda c=column: item.toolTip(c),
                         lambda text, c=column: item.setToolTip(c, text), lookup)
    return changed


def _list_widget(view: QListWidget, lookup) -> int:
    return sum(_item(view.item(row), lookup) for row in _translated_rows(view))


def _tree_widget(view: QTreeWidget, lookup) -> int:
    columns = view.columnCount()
    changed = _tree_item(view.headerItem(), lookup, columns)
    pending = [view.topLevelItem(i) for i in range(view.topLevelItemCount())]
    while pending:
        item = pending.pop()
        changed += _tree_item(item, lookup, columns)
        pending.extend(item.child(i) for i in range(item.childCount()))
    return changed


def _table_widget(view: QTableWidget, lookup) -> int:
    changed = sum(_item(view.horizontalHeaderItem(c), lookup)
                  for c in range(view.columnCount()))
    changed += sum(_item(view.verticalHeaderItem(r), lookup)
                   for r in range(view.rowCount()))
    for row in range(view.rowCount()):
        changed += sum(_item(view.item(row, c), lookup) for c in range(view.columnCount()))
    return changed


def _item_view(view: QAbstractItemView, lookup) -> int:
    # Models compute their header and cell text on request; repaint the
    # headers so they ask again in the new language.
    for header in (getattr(view, "header", None), getattr(view, "horizontalHeader", None),
                   getattr(view, "verticalHeader", None)):
        if callable(header) and header() is not None:
            header().viewport().update()
    return 0


_TYPE_HANDLERS: tuple[tuple[type, Callable[[QWidget, Mapping[str, str]], int]], ...] = (
    (QAbstractButton, _text_widget),
    (QLabel, _text_widget),
    (QLineEdit, _placeholder),
    (QTextEdit, _placeholder),
    (QPlainTextEdit, _placeholder),
    (QGroupBox, _group_box),
    (QAbstractSpinBox, _spin_box),
    (QTabBar, _tab_bar),
    (QToolBox, _tool_box),
    (QComboBox, _combo_box),
    (QListWidget, _list_widget),
    (QTreeWidget, _tree_widget),
    (QTableWidget, _table_widget),
    (QAbstractItemView, _item_view),
)
