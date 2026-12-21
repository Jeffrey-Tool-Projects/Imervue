"""A one-shot tool opens with the settings it was last run with."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QSlider, QSpinBox, QVBoxLayout,
)

from Imervue.gui import remembered_options as ro
from Imervue.user_settings.user_setting_dict import user_setting_dict


class _Tool(QDialog):
    def __init__(self, choices=("Soft", "Hard")):
        super().__init__(None)
        layout = QVBoxLayout(self)
        self.slider = QSlider()
        self.slider.setRange(0, 100)
        self.spin = QSpinBox()
        self.spin.setRange(1, 10)
        self.dspin = QDoubleSpinBox()
        self.dspin.setRange(0.0, 2.0)
        self.combo = QComboBox()
        self.combo.addItems(list(choices))
        self.check = QCheckBox("Keep")
        for widget in (self.slider, self.spin, self.dspin, self.combo, self.check):
            layout.addWidget(widget)


def test_settings_round_trip(qapp):
    first = _Tool()
    first.slider.setValue(70)
    first.spin.setValue(4)
    first.dspin.setValue(1.25)
    first.combo.setCurrentIndex(1)
    first.check.setChecked(True)
    ro.remember_options(first, "tool")
    second = _Tool()
    try:
        assert ro.restore_options(second, "tool") == 5
        assert (second.slider.value(), second.spin.value(), second.dspin.value(),
                second.combo.currentText(), second.check.isChecked()) == (70, 4, 1.25, "Hard", True)
    finally:
        first.deleteLater()
        second.deleteLater()


def test_values_that_no_longer_fit_are_skipped(qapp):
    user_setting_dict[ro.OPTIONS_KEY] = {"tool": {
        "slider:0": 500, "spin:0": "x", "dspin:0": True, "check:0": 1,
        "combo:0": {"index": 7, "text": "Gone"}, "slider:9": 3}}
    tool = _Tool()
    try:
        assert ro.restore_options(tool, "tool") == 0
        assert tool.slider.value() == 0 and tool.combo.currentIndex() == 0
    finally:
        tool.deleteLater()


def test_a_choice_is_found_by_its_text_when_the_list_changed(qapp):
    user_setting_dict[ro.OPTIONS_KEY] = {"tool": {"combo:0": {"index": 0, "text": "Hard"}}}
    tool = _Tool(choices=("New", "Soft", "Hard"))
    try:
        ro.restore_options(tool, "tool")
        assert tool.combo.currentText() == "Hard"
    finally:
        tool.deleteLater()


def test_nothing_stored_or_a_malformed_store_restores_nothing(qapp):
    tool = _Tool()
    try:
        assert ro.restore_options(tool, "tool") == 0
        user_setting_dict[ro.OPTIONS_KEY] = "junk"
        assert ro.restore_options(tool, "tool") == 0
    finally:
        tool.deleteLater()


def test_apply_and_save_remembers_and_the_next_dialog_restores(qapp):
    from PySide6.QtWidgets import QPushButton

    from Imervue.gui._apply_save import apply_save_buttons
    ran: list = []
    first = _Tool()
    first.slider.setValue(42)
    row = apply_save_buttons(first.reject, lambda: ran.append("run"), remember=first)
    first.layout().addLayout(row)
    apply_button = [b for b in first.findChildren(QPushButton)][-1]
    apply_button.click()
    assert ran == ["run"]
    second = _Tool()
    second.layout().addLayout(apply_save_buttons(second.reject, lambda: None, remember=second))
    try:
        assert second.slider.value() == 42
    finally:
        first.deleteLater()
        second.deleteLater()
