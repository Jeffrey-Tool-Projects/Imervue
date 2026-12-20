"""Shared parts of the batch dialogs (Batch Convert, Batch Export).

The batch dialogs each took their photos differently — Batch Convert the whole
folder, Batch Export only the selection, and nothing at all with no selection
— blocked the window while they ran, closed on their own before a failure
could be read, and forgot their settings. This module gives them one shape:

* :class:`BatchSourceCombo` — **Photos: Selected (n) / All in view (n) /
  A folder…**, defaulting to the selection when there is one.
* :class:`BatchResultRow` — after a run, **Open Output Folder** and, when some
  photos failed, **Show Failures (n)**, which opens Background Jobs where each
  failed file is listed with its reason and can be retried.
* :func:`run_in_background_button` — hides the dialog while its job keeps
  running in Background Jobs; the dialog closes itself when the job ends.
* :func:`open_batch_dialog` — opens a batch dialog beside the window, so the
  wall stays usable while it runs.
"""
from __future__ import annotations

import os
from collections.abc import Callable

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QPushButton, QWidget

from Imervue.multi_language.language_wrapper import language_wrapper

FOLDER = "folder"
SELECTION = "selection"
VIEW = "view"

# remembered_options skips a control carrying this property set to False: which
# photos to process belongs to this run, not to the next one.
NOT_REMEMBERED = "remember"


def _lang():
    return language_wrapper.language_word_dict


def source_choices(viewer, preset: list[str] | None = None) -> list[tuple[str, str, list[str]]]:
    """``(key, label, paths)`` for the selection and the photos in view, when there are any.

    *preset* — photos the caller already picked (Photo Workflow's targets) —
    takes the selection's place, in the caller's order.
    """
    lang = _lang()
    choices: list[tuple[str, str, list[str]]] = []
    if preset:
        selected = [str(p) for p in preset]
    else:
        selected = sorted(str(p) for p in (getattr(viewer, "selected_tiles", None) or ()))
    if selected:
        choices.append((SELECTION, lang.get("batch_source_selection", "Selected photos ({count})")
                        .format(count=len(selected)), selected))
    images = getattr(getattr(viewer, "model", None), "images", None) or ()
    in_view = [str(p) for p in images]
    if in_view:
        choices.append((VIEW, lang.get("batch_source_view", "All photos in view ({count})")
                        .format(count=len(in_view)), in_view))
    return choices


def common_folder(paths: list[str]) -> str:
    """The folder holding all of *paths* (their common parent), or ``""`` for none."""
    folders = [os.path.dirname(os.path.abspath(p)) for p in paths]
    if not folders:
        return ""
    try:
        return os.path.commonpath(folders)
    except ValueError:              # different drives: no common folder
        return ""


class BatchSourceCombo(QComboBox):
    """Which photos a batch runs on: the selection, the photos in view, or a folder."""

    chosen = Signal(str, list)          # key, paths ([] for a folder: the dialog scans it)

    def __init__(self, viewer, *, preset: list[str] | None = None, allow_folder: bool = True,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty(NOT_REMEMBERED, False)
        self._paths: dict[str, list[str]] = {}
        for key, label, paths in source_choices(viewer, preset):
            self.addItem(label, key)
            self._paths[key] = paths
        if allow_folder:
            self.addItem(_lang().get("batch_source_folder", "A folder…"), FOLDER)
        self.setAccessibleName(_lang().get("batch_source_label", "Photos:"))
        self.currentIndexChanged.connect(self._emit)

    @property
    def key(self) -> str:
        return str(self.currentData() or "")

    def paths(self) -> list[str]:
        """The photos of the current choice (``[]`` for a folder)."""
        return list(self._paths.get(self.key, []))

    def choose(self, key: str) -> bool:
        """Switch to *key* when it is offered; return whether it was."""
        index = self.findData(key)
        if index < 0:
            return False
        self.setCurrentIndex(index)
        self._emit()
        return True

    def _emit(self, *_args) -> None:
        self.chosen.emit(self.key, self.paths())


def open_folder(folder: str) -> bool:
    """Show *folder* in the file manager; False when there is no such folder."""
    if not folder or not os.path.isdir(folder):
        return False
    return QDesktopServices.openUrl(QUrl.fromLocalFile(folder))


class BatchResultRow(QWidget):
    """After a run: Open Output Folder, and Show Failures (n) when some photos failed."""

    def __init__(self, show_jobs: Callable[[], object], parent: QWidget | None = None):
        super().__init__(parent)
        lang = _lang()
        self._folder = ""
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.open_button = QPushButton(lang.get("batch_open_output", "Open Output Folder"))
        self.open_button.clicked.connect(lambda: open_folder(self._folder))
        self.failures_button = QPushButton()
        self.failures_button.clicked.connect(lambda: show_jobs())
        row.addWidget(self.open_button)
        row.addWidget(self.failures_button)
        row.addStretch(1)
        self.setVisible(False)

    def show_result(self, folder: str, failed: int) -> None:
        """Offer the output folder, and the failure list when *failed* photos failed."""
        self._folder = folder
        self.open_button.setVisible(bool(folder))
        self.failures_button.setText(_lang().get("batch_show_failures", "Show Failures ({count})")
                                     .format(count=failed))
        self.failures_button.setVisible(failed > 0)
        self.setVisible(bool(folder) or failed > 0)


def run_in_background_button(dialog: QDialog, worker_attr: str = "_worker") -> QPushButton:
    """**Run in Background**: hide *dialog* while its job goes on in Background Jobs.

    The dialog stays alive (hidden) so its result handling still runs, and
    closes itself when the job's thread finishes; opening the tool again while
    it runs brings it back with its progress.
    """
    button = QPushButton(_lang().get("batch_run_in_background", "Run in Background"))
    button.setEnabled(False)

    def hide() -> None:
        worker = getattr(dialog, worker_attr, None)
        if worker is None:
            return
        worker.finished.connect(lambda: _close_if_hidden(dialog))
        dialog.hide()

    button.clicked.connect(hide)
    return button


def _close_if_hidden(dialog: QDialog) -> None:
    """Finish a dialog that was sent to the background (``done`` also ends a hidden one)."""
    if not dialog.isVisible():
        dialog.done(QDialog.DialogCode.Accepted)
        dialog.close()


def open_batch_dialog(viewer, key: str, factory: Callable[[], QDialog]) -> QDialog:
    """Open a batch dialog beside the window (one per *key*), not blocking the wall."""
    from Imervue.gui.modeless import show_modeless
    owner = getattr(viewer, "main_window", None)
    if not isinstance(owner, QObject):
        owner = viewer
    return show_modeless(owner, key, factory)


def show_background_jobs(viewer) -> None:
    """Open Background Jobs, where each failed file is listed with its reason."""
    from Imervue.gui.background_jobs import open_background_jobs
    open_background_jobs(getattr(viewer, "main_window", viewer))
