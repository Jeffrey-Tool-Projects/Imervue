"""Labelled, compact browse filters with date feedback and a single reset action."""
from __future__ import annotations

from collections import ChainMap
from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QCalendarWidget, QComboBox, QGridLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QWidget,
)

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

    All six inputs used to stand in a grid of labels above the wall at all
    times. The bar now shows the name search, the More Filters switch and the
    chips of active filters; the other inputs fold away, and the choice is kept.
    """

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("imageFilterBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._layout = QGridLayout(self)
        gap = scaled_px(6)
        self._layout.setContentsMargins(gap, scaled_px(4), gap, scaled_px(4))
        self._layout.setSpacing(gap)
        self._lang = ChainMap(language_wrapper.language_word_dict, english_word_dict)
        lang = self._lang
        self._advanced: list[QWidget] = []
        self.filename = self._text_field("image_filter_filename_placeholder", 0, 0,
                                         advanced=False)
        self.more = QPushButton(lang.get("image_filter_more", "More Filters"))
        self.more.setObjectName("filterMore")
        self.more.setCheckable(True)
        self.more.toggled.connect(self.set_expanded)
        self._layout.addWidget(self.more, 1, 2)
        self.tag = QComboBox()
        self.tag.setEditable(True)
        self.tag.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.tag.addItem(lang["image_filter_any_tag"], "")
        self.tag.currentTextChanged.connect(self.changed)
        self._field(self.tag, "image_filter_tag", 2, 0)
        self.rating = QComboBox()
        self.rating.addItem(lang["image_filter_any_rating"], "")
        for rating in range(1, 6):
            self.rating.addItem(f"≥ {rating} ★", f">={rating}")
        self.rating.addItem(lang.get("filter_rating_favorited", "Favorited"), "fav")
        self.rating.currentIndexChanged.connect(self.changed)
        self._field(self.rating, "list_col_rating", 2, 1)
        self.date_from = self._text_field("image_filter_date_from", 4, 0, is_date=True)
        self.date_to = self._text_field("image_filter_date_to", 4, 1, is_date=True)
        self.reset = QPushButton(lang["image_filter_reset"])
        self.reset.setEnabled(False)
        self._layout.addWidget(self.reset, 5, 2, 1, 2)
        self._advanced.append(self.reset)
        self.missing = QPushButton(lang.get("missing_batch_menu", "Missing"))
        self._layout.addWidget(self.missing, 1, 3)
        self.missing.hide()      # shown once the list has photos that are gone (show_missing)
        self.feedback = QLabel()
        self.feedback.setObjectName("filterFeedback")
        self.feedback.setWordWrap(True)
        self.feedback.setVisible(False)
        self._layout.addWidget(self.feedback, 6, 0, 1, 4)
        for column in range(3):
            self._layout.setColumnStretch(column, 1)
        self.summary = QLabel()
        self.summary.setObjectName("filterSummary")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self._layout.addWidget(self.summary, 7, 0, 1, 4)
        self.retained = QLabel(lang.get("image_filter_retained",
                                       "The opened image is outside these filters."))
        self.retained.setObjectName("filterRetainedImage")
        self.retained.setWordWrap(True)
        self.retained.hide()
        self._layout.addWidget(self.retained, 8, 0, 1, 4)
        self._conditions = QGridLayout()
        self._layout.addLayout(self._conditions, 9, 0, 1, 4)
        self.condition_buttons: dict[str, QPushButton] = {}
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        self.set_expanded(user_setting_dict.get(EXPANDED_KEY) is True)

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
            button.deleteLater()
        self.condition_buttons.clear()
        for key, value in state.items():
            if not value:
                continue
            label = f"{labels.get(key, key)}: {self._value_text(key, value)}"
            button = QPushButton(f"{label} ×")
            button.setObjectName(f"filterRemove_{key}")
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            button.setToolTip(label)
            remove_label = self._lang.get("image_filter_remove", "Remove {condition}")
            button.setAccessibleName(remove_label.format(condition=label))
            button.clicked.connect(lambda _checked=False, field=key: clear_condition(field))
            position = len(self.condition_buttons)
            self._conditions.addWidget(button, position // 2, position % 2)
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
        """Describe the central image list independently from file-tree search."""
        from pathlib import Path
        name = Path(folder).name or folder
        template = self._lang.get("image_filter_summary",
                                 "Images in {folder}: {matched} / {total} match")
        self.summary.setText(template.format(folder=name, matched=matched, total=total))
        self.summary.setToolTip(folder)
        self.retained.setVisible(retained)

    def _field(self, widget: QWidget, key: str, row: int, column: int, *,
               advanced: bool = True) -> None:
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
        self._layout.addWidget(label, row, column)
        self._layout.addWidget(widget, row + 1, column)
        if advanced:
            self._advanced += [label, widget]

    def _text_field(self, key: str, row: int, column: int, *, is_date=False,
                    advanced: bool = True) -> QLineEdit:
        field = QLineEdit()
        field.setClearButtonEnabled(True)
        placeholder = "YYYY-MM-DD" if is_date else self._lang[key]
        field.setPlaceholderText(placeholder)
        self._field(field, key, row, column, advanced=advanced)
        if is_date:
            self._add_calendar(field)
        field.textChanged.connect(self.changed)
        return field

    def _add_calendar(self, field: QLineEdit) -> None:
        """A calendar button in a date field: dates had to be typed as YYYY-MM-DD."""
        from PySide6.QtWidgets import QStyle
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)
        action = field.addAction(icon, QLineEdit.ActionPosition.TrailingPosition)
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
