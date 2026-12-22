"""Browse filter input, session persistence and recovery from invalid dates."""
from datetime import date

import pytest
from PySide6.QtWidgets import QWidget

from Imervue.gui.main_window_filter import MainWindowFilterMixin
from Imervue.multi_language.language_wrapper import language_wrapper


class FilterHost(QWidget, MainWindowFilterMixin):
    def __init__(self):
        super().__init__()
        self.applied = []
        self.saved = []
        self.bar = self._build_filter_row()

    def _apply_image_filter(self, text: str | None = None) -> None:
        self.applied.append(self._current_filter_spec())

    def _save_current_folder_session(self):
        self.saved.append(self._filter_state())

    def _show_missing_batch_menu(self):
        pass


@pytest.fixture
def host(qapp):
    widget = FilterHost()
    yield widget
    widget.bar.deleteLater()
    widget.deleteLater()


def test_typed_tag_overrides_selected_item_and_survives_session_restore(host):
    host.tag_filter.addItem("old", "old")
    host.tag_filter.setCurrentIndex(1)
    host.tag_filter.setEditText("new")
    assert host._current_filter_spec().tag == "new"
    state = host._filter_state()
    assert state["tag"] == "new"
    host._restore_filter_state({})
    host._restore_filter_state(state)
    assert host._current_filter_spec().tag == "new"


def test_tag_refresh_keeps_typed_tag_and_default_stays_semantically_empty(host, monkeypatch):
    monkeypatch.setattr("Imervue.user_settings.tags.get_all_tags", lambda: ["old"])
    host._refresh_tag_filter_options()
    assert host._current_filter_spec().tag == ""
    host.tag_filter.setCurrentIndex(1)
    host.tag_filter.setEditText("new")
    host._refresh_tag_filter_options()
    assert host._current_filter_spec().tag == "new"
    assert host._filter_state()["tag"] == "new"


def test_reset_applies_once_and_clears_all_fields(host):
    host._restore_filter_state({"filename": "cat", "tag": "animal", "rating": ">=3",
                                "date_from": "2026-01-01", "date_to": "2026-02-01"})
    assert host.bar.reset.isEnabled()
    host.bar.reset.click()
    assert len(host.applied) == len(host.saved) == 1
    assert not any(host._filter_state().values())
    assert not host.bar.reset.isEnabled()
    assert host.bar.feedback.isHidden()


@pytest.mark.parametrize("value", ["2026-02-30", "nonsense", "2026-1"])
def test_invalid_date_shows_feedback_and_does_not_filter(host, value):
    host.date_from_filter.setText(value)
    assert host._current_filter_spec().date_from is None
    assert not host.bar.feedback.isHidden()
    assert host.bar.feedback.text() == language_wrapper.language_word_dict["image_filter_invalid_date"]
    host.date_from_filter.setText("2026-02-28")
    assert host.bar.feedback.isHidden()
    assert host._current_filter_spec().date_from == date(2026, 2, 28)


def test_reversed_date_range_is_explained_and_ignored(host):
    host.date_from_filter.setText("2026-10-18")
    host.date_to_filter.setText("2026-01-01")
    spec = host._current_filter_spec()
    assert spec.date_from is spec.date_to is None
    assert host.bar.feedback.text() == language_wrapper.language_word_dict["image_filter_invalid_range"]
    host.date_to_filter.setText("2026-10-18")
    assert host.bar.feedback.isHidden()
    assert host._current_filter_spec().date_from == host._current_filter_spec().date_to


def test_filter_inputs_fit_a_narrow_viewer_and_have_accessible_names(host, qapp):
    host.bar.set_expanded(True)          # every input showing, as More Filters opens them
    host.bar.resize(520, host.bar.sizeHint().height())
    host.bar.show()
    qapp.processEvents()
    for control in (host.image_filter, host.tag_filter, host.rating_filter,
                    host.date_from_filter, host.date_to_filter):
        assert control.accessibleName()
        assert control.width() >= 80
        assert host.bar.rect().contains(control.geometry())
    assert host.bar.width() == 520
    host.bar.hide()


def test_partial_plugin_language_uses_english_for_new_controls(qapp, monkeypatch):
    monkeypatch.setattr(language_wrapper, "language_word_dict", {})
    widget = FilterHost()
    try:
        assert widget.bar.reset.text() == "Clear filters"
        widget.date_from_filter.setText("invalid")
        assert "YYYY-MM-DD" in widget.bar.feedback.text()
    finally:
        widget.bar.deleteLater()
        widget.deleteLater()


def test_conditions_remove_one_field_and_preserve_the_rest(host):
    host._restore_filter_state({"filename": "cat", "tag": "animal", "rating": ">=3"})
    assert set(host.bar.condition_buttons) == {"filename", "tag", "rating"}
    host.bar.condition_buttons["tag"].click()
    assert host._filter_state()["tag"] == ""
    assert host._filter_state()["filename"] == "cat"
    assert host._filter_state()["rating"] == ">=3"
    assert len(host.applied) == 1


def test_summary_counts_matches_separately_from_retained_image(host):
    base = ["/photos/cat.png", "/photos/dog.png"]
    host._update_filter_results(base, [base[0]], current=base[1])
    assert "1 / 2" in host.bar.summary.text()
    assert "photos" in host.bar.summary.toolTip()
    assert not host.bar.retained.isHidden()
    host._update_filter_results(base, base, current=base[1])
    assert host.bar.retained.isHidden()


@pytest.mark.parametrize("percent", [100, 150])
@pytest.mark.parametrize("locale", ["English", "Traditional_Chinese", "Chinese", "Japanese", "Korean"])
def test_scaled_translated_filters_fit_with_long_tags(qapp, monkeypatch, percent, locale):
    from Imervue.system.ui_scale import apply_ui_scale
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    monkeypatch.setitem(user_setting_dict, "ui_scale_percent", percent)
    monkeypatch.setattr(language_wrapper, "language_word_dict",
                        language_wrapper.choose_language_dict[locale])
    apply_ui_scale(qapp, percent)
    widget = FilterHost()
    try:
        width = round(520 * percent / 100)
        widget.tag_filter.setEditText("long-tag-" * 50)
        widget.bar.set_expanded(True)
        widget.bar.resize(width, widget.bar.sizeHint().height())
        widget.bar.show()
        qapp.processEvents()
        assert widget.bar.width() == width
        for control in (widget.image_filter, widget.tag_filter, widget.rating_filter,
                        widget.date_from_filter, widget.date_to_filter, widget.bar.reset):
            assert widget.bar.rect().contains(control.geometry())
    finally:
        widget.bar.deleteLater()
        widget.deleteLater()



def test_more_filters_folds_the_extra_inputs_and_is_remembered(host):
    """All six inputs stood above the wall at all times; the name search is enough by default."""
    from Imervue.gui.image_filter_bar import EXPANDED_KEY
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    bar = host.bar
    assert not bar.expanded
    assert bar.filename.isHidden() is False
    assert all(widget.isHidden() for widget in (bar.tag, bar.rating, bar.date_from,
                                                 bar.date_to, bar.reset))
    bar.more.click()
    assert bar.expanded and not bar.tag.isHidden() and not bar.reset.isHidden()
    assert user_setting_dict[EXPANDED_KEY] is True
    other = FilterHost()
    try:
        assert other.bar.expanded                     # the choice carries to the next bar
    finally:
        other.bar.deleteLater()
        other.deleteLater()
    bar.set_expanded(False)
    assert bar.tag.isHidden() and user_setting_dict[EXPANDED_KEY] is False


def test_folded_filters_still_show_as_chips(host):
    host.rating_filter.setCurrentIndex(3)
    host.bar.update_conditions({"filename": "", "tag": "", "rating": ">=3",
                                "date_from": "", "date_to": ""}, lambda field: None)
    assert not host.bar.expanded and list(host.bar.condition_buttons) == ["rating"]


def test_a_date_can_be_picked_from_a_calendar(host):
    """Dates had to be typed as YYYY-MM-DD; the field now carries a calendar button."""
    from PySide6.QtCore import QDate
    field = host.date_from_filter
    assert len(field.actions()) >= 1
    calendar = host.bar.pick_date(field)
    calendar.clicked.emit(QDate(2024, 5, 17))
    assert field.text() == "2024-05-17"
    again = host.bar.pick_date(field)                 # opens on the date already set
    assert again.selectedDate() == QDate(2024, 5, 17)
    again.parent().close()


def test_missing_is_offered_only_when_files_are_gone(host, tmp_path):
    """The Missing button stood in the bar for every folder, which seldom has missing files."""
    from Imervue.gui.image_filter_bar import missing_count
    here = tmp_path / "a.png"
    here.write_bytes(b"x")
    gone = str(tmp_path / "gone.png")
    assert missing_count([str(here)]) == 0
    assert missing_count([str(here), gone]) == 1
    assert missing_count([gone] * 5, limit=3) is None
    bar = host.bar
    assert bar.missing.isHidden()
    bar.show_missing(0)
    assert bar.missing.isHidden()
    bar.show_missing(2)
    assert not bar.missing.isHidden() and bar.missing.text().endswith("(2)")
    bar.show_missing(None)                  # too many to check: offered without a count
    assert not bar.missing.isHidden() and "(" not in bar.missing.text()


# ---------------------------------------------------------------------------
# The Filter menu's conditions share the filter row's state
# ---------------------------------------------------------------------------

def test_menu_conditions_combine_with_the_row_and_show_as_chips(host):
    host.image_filter.setText("cat")
    host.set_filter_condition("color", "red")
    host.set_filter_condition("kind", "raw")
    host.set_filter_condition("cull", "pick")
    spec = host.applied[-1]
    assert (spec.filename, spec.color, spec.kind, spec.cull) == ("cat", "red", "raw", "pick")
    assert {"filename", "color", "kind", "cull"} <= set(host.bar.condition_buttons)
    assert host.bar.condition_buttons["kind"].text().endswith("raw \u00d7")


def test_a_menu_chip_removes_only_its_condition(host):
    host.set_filter_condition("color", "red")
    host.set_filter_condition("cull", "reject")
    host.bar.condition_buttons["color"].click()
    spec = host.applied[-1]
    assert spec.color == "" and spec.cull == "reject"


def test_menu_conditions_survive_a_session_and_reset_clears_them(host):
    host.set_filter_condition("kind", "png")
    state = host._filter_state()
    assert state["kind"] == "png"
    host._restore_filter_state({})
    assert host._current_filter_spec().kind == ""
    host._restore_filter_state(state)
    assert host._current_filter_spec().kind == "png"
    host._reset_image_filters()
    assert host._filter_state()["kind"] == ""


def test_the_rating_chip_reads_as_its_list_entry(host):
    host.set_filter_condition("rating", "fav")
    assert host.rating_filter.currentData() == "fav"
    assert "Favorited" in host.bar.condition_buttons["rating"].text()
    host.set_filter_condition("rating", ">=3")
    assert "\u2265 3" in host.bar.condition_buttons["rating"].text()


# ---------------------------------------------------------------------------
# One line at rest
# ---------------------------------------------------------------------------

def test_the_folded_bar_is_one_line(host, qapp):
    """The search, its label and the count stood in three lines above the photos."""
    bar = host.bar
    bar.set_expanded(False)
    bar.resize(700, bar.sizeHint().height())
    bar.show()
    qapp.processEvents()
    middle = bar.filename.geometry().center().y()
    for widget in (bar.filename, bar.more, bar.summary):
        assert widget.geometry().top() <= middle <= widget.geometry().bottom()
    assert bar.height() < 2 * bar.filename.height()
    bar.hide()


def test_the_count_is_plain_until_a_filter_leaves_something_out(host):
    host.bar.update_results("/photos", 20, 20, retained=False)
    assert "20" in host.bar.summary.text() and "/" not in host.bar.summary.text()
    host.bar.update_results("/photos", 4, 20, retained=False)
    assert "4 / 20" in host.bar.summary.text()
    host.bar.update_results("/photos", 0, 0, retained=False)
    assert host.bar.summary.text() == ""


def test_a_long_condition_becomes_a_short_chip_with_the_whole_text_on_hover(host):
    value = "long-tag-" * 20
    host.bar.update_conditions({"tag": value}, lambda field: None)
    chip = host.bar.condition_buttons["tag"]
    assert value in chip.toolTip() and value not in chip.text()
    assert chip.text().endswith("\u00d7")
    assert chip.sizeHint().width() < 300


def test_the_shortened_label_keeps_its_text(qapp):
    from Imervue.gui.main_window_status import ElidedLabel
    label = ElidedLabel()
    label.resize(60, 20)
    label.setText("a very long file name that cannot fit.jpg")
    assert label.text() == label.toolTip() == "a very long file name that cannot fit.jpg"
    assert label.minimumSizeHint().width() <= label.minimumWidth()
    label.deleteLater()


def test_a_replaced_condition_is_gone_at_once(host, qapp):
    """Until its deletion ran, an old chip lay 640 px wide over the search field."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QPushButton
    host.bar.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    host.bar.show()
    for value in (">=4", ">=5"):
        host.bar.update_conditions({"rating": value}, lambda field: None)
        qapp.processEvents()
    shown = [button for button in host.bar.findChildren(QPushButton, "filterRemove_rating")
             if button.isVisible()]
    assert shown == [host.bar.condition_buttons["rating"]]
