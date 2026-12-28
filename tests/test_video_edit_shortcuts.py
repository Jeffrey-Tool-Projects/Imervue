"""The same key in neighboring views and the nested preview must have one recipient."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QWidget

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.video_edit.shortcuts import install_time_action


def test_ctrl_g_stays_with_the_focused_view_or_preview(qapp, pump_until, monkeypatch):
    monkeypatch.setitem(language_wrapper.language_word_dict, "video_edit_go_to_time", "Ir al tiempo…")
    calls = []
    host = QWidget()
    layout = QHBoxLayout(host)
    image, editor = QPushButton("Image"), QWidget()
    layout.addWidget(image)
    layout.addWidget(editor)
    image_key = QShortcut(QKeySequence("Ctrl+G"), image, lambda: calls.append("image"))
    image_key.setContext(Qt.ShortcutContext.WidgetShortcut)
    preview = QDialog(editor)

    def bind(owner, name):
        timeline = QWidget(owner)
        action = install_time_action(owner, timeline, lambda: calls.append(name))
        assert action.text() == "Ir al tiempo…"
        return QPushButton(name, owner)

    try:
        source = bind(editor, "source")
        edited = bind(preview, "edited")
        host.show()
        for button in (image, source, edited):
            window = button.window()
            window.show()
            window.activateWindow()
            button.setFocus()
            assert pump_until(button.hasFocus)
            QTest.keyClick(button, Qt.Key.Key_G, Qt.KeyboardModifier.ControlModifier)
        assert calls == ["image", "source", "edited"]
    finally:
        preview.close()
        host.close()
        host.deleteLater()
