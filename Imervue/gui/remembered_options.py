"""A tool dialog opens with the settings it was last run with.

Every one-shot tool (Velvia, Emboss, Kaleidoscope, the plugins' AI tools …)
opened on its built-in defaults, so a look tuned on one photo had to be
dialled in again for the next. When a tool runs, the values of its sliders,
spin boxes, choices and check boxes are kept under
``user_setting_dict["tool_options"][<dialog>]`` and put back the next time
it opens. Values are matched by kind and order, checked against each
control's range and choices, and anything that no longer fits is skipped.
"""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QAbstractSlider, QAbstractSpinBox, QCheckBox, QComboBox, QDoubleSpinBox, QSlider, QSpinBox,
    QWidget,
)

OPTIONS_KEY = "tool_options"
# QSlider, not QAbstractSlider: a combo box's list hides scroll bars that are sliders too.
_KINDS = (("slider", QSlider), ("spin", QSpinBox), ("dspin", QDoubleSpinBox),
          ("combo", QComboBox), ("check", QCheckBox))


def _controls(dialog: QWidget) -> list[tuple[str, QWidget]]:
    """``(name, control)`` for every input, named by kind and order (``slider:0`` …).

    A control whose ``remember`` property is False (which photos to run on)
    belongs to one run and is left out.
    """
    found: list[tuple[str, QWidget]] = []
    for kind, cls in _KINDS:
        controls = [w for w in dialog.findChildren(cls)
                    if not (kind == "spin" and isinstance(w, QDoubleSpinBox))
                    and w.property("remember") is not False]
        found += [(f"{kind}:{index}", control) for index, control in enumerate(controls)]
    return found


def capture(dialog: QWidget) -> dict[str, Any]:
    """The current value of each input of *dialog*."""
    values: dict[str, Any] = {}
    for name, control in _controls(dialog):
        if isinstance(control, (QAbstractSlider, QAbstractSpinBox)):
            values[name] = control.value()
        elif isinstance(control, QComboBox):
            values[name] = {"index": control.currentIndex(), "text": control.currentText()}
        elif isinstance(control, QCheckBox):
            values[name] = control.isChecked()
    return values


def _apply_number(control: QAbstractSlider | QSpinBox | QDoubleSpinBox, value: Any) -> bool:
    fractions = isinstance(control, QDoubleSpinBox)
    if isinstance(value, bool) or not isinstance(value, (int, float) if fractions else int):
        return False
    if not control.minimum() <= value <= control.maximum():
        return False
    control.setValue(float(value) if fractions else value)
    return True


def _apply_choice(combo: QComboBox, value: Any) -> bool:
    """Choose the remembered entry by its text, else by its place."""
    if not isinstance(value, dict):
        return False
    index = combo.findText(str(value.get("text", "")))
    place = value.get("index")
    if index < 0 and isinstance(place, int) and place < combo.count():
        index = place
    if index < 0:
        return False
    combo.setCurrentIndex(index)
    return True


def _apply_one(control: QWidget, value: Any) -> bool:
    if isinstance(control, (QAbstractSlider, QSpinBox, QDoubleSpinBox)):
        return _apply_number(control, value)
    if isinstance(control, QComboBox):
        return _apply_choice(control, value)
    if isinstance(control, QCheckBox) and isinstance(value, bool):
        control.setChecked(value)
        return True
    return False


def apply(dialog: QWidget, values: dict[str, Any]) -> int:
    """Set each input of *dialog* that *values* names and still fits; return how many."""
    return sum(_apply_one(control, values[name])
               for name, control in _controls(dialog) if name in values)


def remember_options(dialog: QWidget, key: str) -> None:
    """Keep *dialog*'s current settings under *key* for the next time it opens."""
    from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
    stored = user_setting_dict.get(OPTIONS_KEY)
    stored = dict(stored) if isinstance(stored, dict) else {}
    stored[key] = capture(dialog)
    user_setting_dict[OPTIONS_KEY] = stored
    schedule_save()


def restore_options(dialog: QWidget, key: str) -> int:
    """Put back the settings *dialog* was last run with; return how many applied."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    stored = user_setting_dict.get(OPTIONS_KEY)
    values = stored.get(key) if isinstance(stored, dict) else None
    return apply(dialog, values) if isinstance(values, dict) else 0
