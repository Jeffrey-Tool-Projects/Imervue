"""Labelled, compact browse filters with date feedback and a single reset action."""
from __future__ import annotations

from collections import ChainMap
from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QCalendarWidget, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from Imervue.gui.main_window_status import ElidedLabel
from Imervue.gui.tool_icons import tool_icon
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.multi_language.english import english_word_dict
from Imervue.system.ui_scale import scaled_px


def filter_date(value: str) -> date | None:
    """Parse the optional ISO date used by browse filters."""
    try:
        return date.fromisoformat(value.strip()) if value.strip() else None
    except ValueError:
        return None


EXPANDED_KEY = "image_filter_expanded"
_SEARCH_MAX_WIDTH_PX = 320
_CHIP_MAX_WIDTH_PX = 160
_CHIPS_PER_ROW = 3
# Above this many photos the files are not checked one by one; Missing then stays offered.
MISSING_CHECK_LIMIT = 3000


def missing_count(paths: list[str], *, limit: int = MISSING_CHECK_LIMIT) -> int | None:
    """How many of *paths* no longer exist on disk, or ``None`` when there are too many to check."""
    import os
    if len(paths) > limit:
        return None
    return sum(1 for path in paths if not os.path.exists(path))


class ImageFilterBar(QWidget):
    """A name search with More Filters for tag, rating and dates; active filters show as chips.

    One line at rest: the name search, the More Filters switch and the number of
    images. More Filters opens the other inputs as a second row, and the choice
    is kept; active filters stand below as removable chips either way.
    """

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("imageFilterBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._lang = ChainMap(language_wrapper.language_word_dict, english_word_dict)
        self._advanced: list[QWidget] = []
        layout = QVBoxLayout(self)
        gap = scaled_px(6)
        layout.setContentsMargins(gap, scaled_px(2), gap, scaled_px(6))
        layout.setSpacing(gap)
        layout.addLayout(self._build_search_row())
        layout.addLayout(self._build_fields())
        self.feedback = self._notice("filterFeedback")
        layout.addWidget(self.feedback)
        self.retained = self._notice("filterRetainedImage", self._lang["image_filter_retained"])
        layout.addWidget(self.retained)
        self._conditions = QGridLayout()
        self._conditions.setSpacing(gap)
        self._conditions.setColumnStretch(_CHIPS_PER_ROW, 1)     # chips stay at the left
        layout.addLayout(self._conditions)
        self.condition_buttons: dict[str, QPushButton] = {}
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        self.set_expanded(user_setting_dict.get(EXPANDED_KEY) is True)

    def _build_search_row(self) -> QHBoxLayout:
        """Name search, More Filters, Clear filters, Missing and the image count, on one line."""
        lang = self._lang
        row = QHBoxLayout()
        row.setSpacing(scaled_px(6))
        self.filename = self._line_edit("image_filter_filename_placeholder")
        self.filename.addAction(tool_icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.filename.setMaximumWidth(scaled_px(_SEARCH_MAX_WIDTH_PX))
        row.addWidget(self.filename, 2)
        self.more = QPushButton(lang["image_filter_more"])
        self.more.setObjectName("filterMore")
        self.more.setCheckable(True)
        self.more.setProperty("quiet", True)
        self.more.toggled.connect(self.set_expanded)
        row.addWidget(self.more)
        self.reset = QPushButton(lang["image_filter_reset"])
        self.reset.setEnabled(False)
        self._advanced.append(self.reset)
        row.addWidget(self.reset)
        self.missing = QPushButton(lang["missing_batch_menu"])
        self.missing.hide()      # shown once the list has photos that are gone (show_missing)
        row.addWidget(self.missing)
        self.summary = ElidedLabel()
        self.summary.setObjectName("filterSummary")
        self.summary.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.summary.setMinimumWidth(scaled_px(40))
        row.addWidget(self.summary, 3)
        return row

    def _build_fields(self) -> QGridLayout:
        """Tag, rating and dates side by side under their labels: what More Filters opens."""
        lang = self._lang
        fields = QGridLayout()
        fields.setHorizontalSpacing(scaled_px(6))
        fields.setVerticalSpacing(scaled_px(2))
        self.tag = QComboBox()
        self.tag.setEditable(True)
        self.tag.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.tag.addItem(lang["image_filter_any_tag"], "")
        self.tag.currentTextChanged.connect(self.changed)
        self._add_field(fields, self.tag, "image_filter_tag")
        self.rating = QComboBox()
        self.rating.addItem(lang["image_filter_any_rating"], "")
        for rating in range(1, 6):
            self.rating.addItem(f"≥ {rating} ★", f">={rating}")
        self.rating.addItem(lang["filter_rating_favorited"], "fav")
        self.rating.currentIndexChanged.connect(self.changed)
        self._add_field(fields, self.rating, "list_col_rating")
        self.date_from = self._line_edit("image_filter_date_from", is_date=True)
        self._add_field(fields, self.date_from, "image_filter_date_from")
        self.date_to = self._line_edit("image_filter_date_to", is_date=True)
        self._add_field(fields, self.date_to, "image_filter_date_to")
        return fields

    @staticmethod
    def _notice(name: str, text: str = "") -> QLabel:
        """A wrapped line that is shown only when it has something to say."""
        label = QLabel(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        label.hide()
        return label

    def set_expanded(self, expanded: bool) -> None:
        """Show or fold away the tag, rating and date inputs (remembered for next time)."""
        for widget in self._advanced:
            widget.setVisible(expanded)
        if self.more.isChecked() != expanded:
            self.more.setChecked(expanded)
        from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
        if user_setting_dict.get(EXPANDED_KEY) != expanded:
            user_setting_dict[EXPANDED_KEY] = expanded
            schedule_save()

    @property
    def expanded(self) -> bool:
        """Whether the tag, rating and date inputs are showing."""
        return self.more.isChecked()

    def update_conditions(self, state: dict[str, str], clear_condition) -> None:
        """Show each active input as a removable condition without losing others."""
        labels = {"filename": self.filename.accessibleName(), "tag": self.tag.accessibleName(),
                  "rating": self.rating.accessibleName(),
                  "date_from": self.date_from.accessibleName(),
                  "date_to": self.date_to.accessibleName(),
                  "color": self._lang.get("filter_by_color", "Color Label"),
                  "kind": self._lang.get("filter_by_extension", "File Type"),
                  "cull": self._lang.get("filter_by_cull", "Cull")}
        for button in self.condition_buttons.values():
            self._conditions.removeWidget(button)
            button.hide()       # out of the layout it would lie over the whole row until deleted
            button.deleteLater()
        self.condition_buttons.clear()
        for key, value in state.items():
            if not value:
                continue
            label = f"{labels.get(key, key)}: {self._value_text(key, value)}"
            shown = self.fontMetrics().elidedText(
                label, Qt.TextElideMode.ElideMiddle, scaled_px(_CHIP_MAX_WIDTH_PX))
            button = QPushButton(f"{shown} ×")
            button.setObjectName(f"filterRemove_{key}")
            button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            button.setMinimumWidth(scaled_px(40))
            button.setToolTip(label)
            remove_label = self._lang.get("image_filter_remove", "Remove {condition}")
            button.setAccessibleName(remove_label.format(condition=label))
            button.clicked.connect(lambda _checked=False, field=key: clear_condition(field))
            position = len(self.condition_buttons)
            self._conditions.addWidget(
                button, position // _CHIPS_PER_ROW, position % _CHIPS_PER_ROW)
            self.condition_buttons[key] = button

    def _value_text(self, key: str, value: str) -> str:
        """How a condition's value reads on its chip: the rating as its list entry."""
        if key == "rating":
            index = self.rating.findData(value)
            if index > 0:
                return self.rating.itemText(index)
        return value

    def show_missing(self, count: int | None) -> None:
        """Offer Missing only when files are gone (or when there were too many to check)."""
        base = self._lang.get("missing_batch_menu", "Missing")
        self.missing.setText(base if count is None else f"{base} ({count})")
        self.missing.setVisible(count is None or count > 0)

    def update_results(self, folder: str, matched: int, total: int, *, retained: bool) -> None:
        """Count the images shown: all of the folder's, or how many of them match."""
        if matched == total:
            text = self._lang["image_filter_total"].format(total=total) if total else ""
        else:
            text = self._lang["image_filter_matched"].format(matched=matched, total=total)
        self.summary.setText(text)
        self.summary.setToolTip(folder)
        self.retained.setVisible(retained)

    def _add_field(self, grid: QGridLayout, widget: QWidget, key: str) -> None:
        """Put *widget* under its label in the next column of *grid*."""
        title = self._lang[key]
        label = QLabel(title)
        label.setBuddy(widget)
        widget.setAccessibleName(title)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # Avoid the combo's longest tag inflating the minimum window width.
        if isinstance(widget, QComboBox):
            widget.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            widget.setMinimumContentsLength(6)
        widget.setMinimumWidth(scaled_px(80))
        column = grid.count() // 2
        grid.addWidget(label, 0, column)
        grid.addWidget(widget, 1, column)
        grid.setColumnStretch(column, 1)
        self._advanced += [label, widget]

    def _line_edit(self, key: str, *, is_date: bool = False) -> QLineEdit:
        """A text filter named by *key*; a date field also gets a calendar button."""
        field = QLineEdit()
        field.setClearButtonEnabled(True)
        field.setAccessibleName(self._lang[key])
        field.setPlaceholderText("YYYY-MM-DD" if is_date else self._lang[key])
        field.setMinimumWidth(scaled_px(80))
        if is_date:
            self._add_calendar(field)
        field.textChanged.connect(self.changed)
        return field

    def _add_calendar(self, field: QLineEdit) -> None:
        """A calendar button in a date field: dates had to be typed as YYYY-MM-DD."""
        from Imervue.gui.tool_icons import tool_icon
        action = field.addAction(tool_icon("calendar"), QLineEdit.ActionPosition.TrailingPosition)
        action.setToolTip(self._lang.get("image_filter_pick_date", "Pick a date"))
        action.triggered.connect(lambda: self.pick_date(field))

    def pick_date(self, field: QLineEdit) -> QCalendarWidget:
        """Pop a calendar under *field*; a chosen day is written into it as YYYY-MM-DD."""
        from PySide6.QtWidgets import QMenu, QWidgetAction
        menu = QMenu(field)
        calendar = QCalendarWidget(menu)
        current = filter_date(field.text())
        if current is not None:
            calendar.setSelectedDate(QDate(current.year, current.month, current.day))
        holder = QWidgetAction(menu)
        holder.setDefaultWidget(calendar)
        menu.addAction(holder)

        def chosen(day: QDate) -> None:
            field.setText(day.toString("yyyy-MM-dd"))
            menu.close()

        calendar.clicked.connect(chosen)
        menu.popup(field.mapToGlobal(field.rect().bottomLeft()))
        return calendar

    def update_feedback(self, *, active: bool) -> None:
        """Explain ignored input without modal dialogs or stealing keyboard focus."""
        lang = self._lang
        start, end = filter_date(self.date_from.text()), filter_date(self.date_to.text())
        invalid = any(field.text().strip() and filter_date(field.text()) is None
                      for field in (self.date_from, self.date_to))
        message = ""
        if invalid:
            message = lang["image_filter_invalid_date"]
        elif start and end and start > end:
            message = lang["image_filter_invalid_range"]
        self.feedback.setText(message)
        self.feedback.setVisible(bool(message))
        self.reset.setEnabled(active)
