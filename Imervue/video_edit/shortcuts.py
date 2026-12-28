"""Keyboard commands local to Video Edit and its output preview."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget

from Imervue.video_edit.time_dialog import time_title

if TYPE_CHECKING:
    from Imervue.video_edit.workspace import VideoEditWorkspace

_LONG_SEEK_MS = 5000
_LOCAL = Qt.ShortcutContext.WidgetWithChildrenShortcut


def install_time_action(owner: QWidget, timeline: QWidget,
                        go_to_time: Callable[[], bool]) -> QAction:
    """Share one local shortcut and enabled state with the timeline's context menu."""
    action = QAction(time_title(), owner)
    action.setShortcut(QKeySequence("Ctrl+G"))
    action.setShortcutContext(_LOCAL)
    action.setShortcutVisibleInContextMenu(True)
    action.setAutoRepeat(False)
    action.triggered.connect(go_to_time)
    owner.addAction(action)
    timeline.addAction(action)
    timeline.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
    return action


def workspace_shortcuts(editor: VideoEditWorkspace) -> list[QShortcut]:
    """Bind the tab's editing commands and repeat only the four stepping keys."""
    frame = editor._frame_ms
    commands = (
        ("Space", editor._player.toggle_play),
        ("I", editor.mark_in),
        ("O", editor.mark_out),
        ("A", editor.add_in_out_segment),
        ("S", editor.split_at_playhead),
        ("T", editor.trim_selected),
        ("D", editor.duplicate_selected),
        ("P", editor.preview_edit),
        ("Delete", editor.remove_selected),
        ("Ctrl+Z", editor.undo),
        ("Ctrl+Y", editor.redo),
        ("Ctrl+Shift+Z", editor.redo),
    )
    steps = {
        "Left": lambda: editor.step(-frame()),
        "Right": lambda: editor.step(frame()),
        "Shift+Left": lambda: editor.step(-_LONG_SEEK_MS),
        "Shift+Right": lambda: editor.step(_LONG_SEEK_MS),
    }
    shortcuts = []
    for keys, slot in (*commands, *steps.items()):
        shortcut = QShortcut(QKeySequence(keys), editor)
        shortcut.setContext(_LOCAL)
        shortcut.setAutoRepeat(keys in steps)
        shortcut.activated.connect(slot)
        shortcuts.append(shortcut)
    return shortcuts
