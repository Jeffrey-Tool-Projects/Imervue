"""Tell the user when something fails unexpectedly, instead of only writing the log.

A windowed build has no console: an exception in a menu action or a plugin's
slot used to leave nothing on screen, so the action just seemed to do
nothing. :class:`ErrorNotifier` listens for unhandled exceptions
(:func:`~Imervue.system.log_setup.add_exception_listener`), carries them to the
GUI thread through a queued signal and shows one error toast with an
"Open Log Folder" button, at most once every few seconds so a repeating
failure does not flood the window.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, Signal

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.log_setup import (
    add_exception_listener,
    current_log_file,
    remove_exception_listener,
)

# Seconds between two error toasts; the log keeps every one of them.
QUIET_SECONDS = 5.0


def error_summary(exc_type: type, exc_value: BaseException | None) -> str:
    """One line naming the error: its type and the start of its message."""
    message = str(exc_value or "").strip().splitlines()
    first = message[0] if message else ""
    name = getattr(exc_type, "__name__", "Error")
    text = f"{name}: {first}" if first else name
    return text if len(text) <= 160 else text[:157] + "…"


class ErrorNotifier(QObject):
    """Shows unhandled exceptions on one window's toast stack."""

    _raised = Signal(str)

    def __init__(self, window, *, clock=time.monotonic) -> None:
        super().__init__(window)
        self._window = window
        self._clock = clock
        self._last_shown = float("-inf")
        self._raised.connect(self._show)
        add_exception_listener(self._on_exception)
        self.destroyed.connect(lambda *_: remove_exception_listener(self._on_exception))

    def detach(self) -> None:
        """Stop listening (the window is closing)."""
        remove_exception_listener(self._on_exception)

    def _on_exception(self, exc_type, exc_value) -> None:
        # Any thread: the queued signal brings the text to the GUI thread.
        self._raised.emit(error_summary(exc_type, exc_value))

    def _show(self, summary: str) -> None:
        now = self._clock()
        if now - self._last_shown < QUIET_SECONDS:
            return
        self._last_shown = now
        toast = getattr(self._window, "toast", None)
        if toast is None:
            return
        lang = language_wrapper.language_word_dict
        text = lang.get("error_toast_unexpected",
                        "Something went wrong: {error}").format(error=summary)
        toast.error(text, action=(lang.get("error_toast_open_log", "Open Log Folder"),
                                  open_log_folder))


def open_log_folder() -> bool:
    """Show the folder holding ``imervue.log`` in the file manager."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    log_file = current_log_file()
    if log_file is None:
        return False
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_file.parent)))
