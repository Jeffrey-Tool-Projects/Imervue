"""File > Time-lapse: record the painting of one canvas and export it as a video.

The controller belongs to the Paint workspace. It starts and stops the
recorder, shows the recording in the status bar, keeps the finished recording
until it is exported, replaced or dropped, and asks before one is lost. It
also says when a disk runs short of room for the recording or the video.

A recording follows the canvas it was started on: painting on another tab is
not part of it, and closing its tab ends it.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QFileDialog, QMenu, QMessageBox, QToolButton

from Imervue.gui.dialog_rows import save_path_with_suffix
from Imervue.gui.tool_icons import tool_icon
from Imervue.image.video_frames import find_ffmpeg
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.paint.document_status import document_status
from Imervue.paint.paint_menu_bar import menu_for
from Imervue.paint.timelapse_dialog import TimelapseDialog, clock_text
from Imervue.paint.timelapse_export import DISK_FULL, TimelapseExportWorker
from Imervue.paint.timelapse_recorder import TimelapseRecorder
from Imervue.paint.timelapse_store import (
    DISK_ALMOST_FULL,
    MIN_FREE_BYTES,
    BrushMark,
    TimelapseStore,
    remove_stale_recordings,
)
from Imervue.paint.timelapse_video import EXTENSIONS, TimelapseSettings, estimated_bytes
from Imervue.system.disk_space import free_bytes, size_text
from Imervue.system.free_names import free_names
from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
from Imervue.video_edit.workers import (
    CANCELLED, NO_FFMPEG, TARGET_CHANGED, TARGET_LOCKED, export_destination,
)

if TYPE_CHECKING:
    from Imervue.paint.paint_workspace import PaintWorkspace

logger = logging.getLogger("Imervue.paint.timelapse")

SETTING_KEY = "paint_timelapse"
# What is left between the recorder's own steps is captured this soon.
_CAPTURE_DELAY_MS = 100
# The size of a video is a guess: ask when the disk has less room than this many of it.
_ROOM_WANTED = 1.5
_DOT_PX = 10
_DOT_GAP_PX = 4
_DOT_COLOR = "#e5484d"
_SIZED_TOOLS = frozenset(
    {"brush", "eraser", "blur", "smudge", "clone_stamp", "dodge", "burn", "sponge"})


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def _export_text() -> str:
    """The name of the export, in the menu, the notice and the question alike."""
    return _tr("paint_timelapse_export", "Export Time-lapse…")


def _record_icon() -> QIcon:
    """The red dot of a running recording."""
    pixmap = QPixmap(_DOT_PX + _DOT_GAP_PX, _DOT_PX)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(_DOT_COLOR))
    painter.drawEllipse(0, 0, _DOT_PX, _DOT_PX)
    painter.end()
    return QIcon(pixmap)


class TimelapseController(QObject):
    """One recording at a time, from its start to its video."""

    def __init__(self, workspace: PaintWorkspace) -> None:
        super().__init__(workspace)
        self._workspace = workspace
        self._recorder: TimelapseRecorder | None = None
        self._canvas = None
        self._document = None
        self._folder, self._stem = "", ""
        # The stopped recording, and whether a video was made of it.
        self._store: TimelapseStore | None = None
        self._exported = False
        self._worker: TimelapseExportWorker | None = None
        self._percent = 0
        self._warned_low = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_CAPTURE_DELAY_MS)
        self._timer.timeout.connect(self._capture_rest)
        self._build_chip()
        self._build_menu()
        workspace._tabs.currentChanged.connect(self.refresh)   # noqa: SLF001
        self.refresh()

    # ---- state -----------------------------------------------------------

    @property
    def recording(self) -> bool:
        """Whether a canvas is being recorded right now."""
        return self._recorder is not None

    @property
    def paused(self) -> bool:
        """Whether recording is suspended on its original tab."""
        return self._recorder is not None and self._recorder.paused

    @property
    def store(self) -> TimelapseStore | None:
        """The stopped recording that can be exported, if there is one."""
        return self._store

    @property
    def exporting(self) -> bool:
        """Whether a video is being written."""
        return self._worker is not None

    @property
    def unsaved(self) -> bool:
        """Whether closing would lose a recording no video was made of."""
        return self.recording or (self._store is not None and not self._exported)

    # ---- widgets ---------------------------------------------------------

    def _build_chip(self) -> None:
        self._chip = QToolButton(self._workspace)
        self._chip.setAutoRaise(True)
        self._chip.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._record_icon = _record_icon()
        self._pause_icon = tool_icon("pause")
        self._chip.setIconSize(self._record_icon.availableSizes()[0])
        self._chip.clicked.connect(self._on_chip)
        self._chip.hide()
        self._workspace.statusBar().addPermanentWidget(self._chip)

    def _build_menu(self) -> None:
        menu = QMenu(_tr("paint_timelapse_menu", "Time-lapse"), self._workspace)
        menu.setToolTipsVisible(True)
        self._record = menu.addAction(_tr("paint_timelapse_record", "Record Time-lapse"))
        self._record.setCheckable(True)
        self._record.setToolTip(_tr(
            "paint_timelapse_record_tip",
            "Record how this canvas is painted, to export it as a video. "
            "Pauses are left out."))
        self._record.triggered.connect(self.toggle)
        self._pause = menu.addAction("")
        self._pause.triggered.connect(self._toggle_pause)
        self._pause.setToolTip(_tr(
            "paint_timelapse_pause_tip",
            "Resume with the current canvas. Edits made during the pause appear all at once."))
        self._export = menu.addAction(_export_text())
        self._export.triggered.connect(lambda: self.export())
        self._discard = menu.addAction(_tr("paint_timelapse_discard", "Discard Recording"))
        self._discard.triggered.connect(lambda: self.discard())
        file_menu = menu_for(self._workspace, "file")
        recent = self._workspace._file_menu_bridge._recent_menu   # noqa: SLF001
        file_menu.insertMenu(recent.menuAction(), menu)
        self._menu = menu

    def refresh(self, *_args) -> None:
        """Bring the menu and the status-bar button up to date."""
        self._record.setChecked(self.recording)
        self._pause.setEnabled(self.recording)
        self._pause.setText(_tr("paint_timelapse_resume", "Resume Recording") if self.paused
                            else _tr("paint_timelapse_pause", "Pause Recording"))
        self._chip.setIcon(self._pause_icon if self.paused else self._record_icon)
        self._export.setEnabled(self._store is not None and not self.exporting)
        self._discard.setEnabled(self.recording or self._store is not None)
        self._chip.setVisible(self.recording or self.exporting)
        if self.recording:
            self._show_recording()
        elif self.exporting:
            self._chip.setText(_tr("paint_timelapse_chip_exporting",
                                   "Time-lapse {percent} %").format(percent=self._percent))
            self._chip.setToolTip(_tr("paint_timelapse_chip_exporting_tip",
                                      "The video is being written. Click to see or cancel it."))

    def _show_recording(self) -> None:
        elapsed = clock_text(self._recorder.seconds)
        if self.paused:
            self._chip.setText(_tr("paint_timelapse_paused", "Paused · {tab} · {time}")
                               .format(tab=self._tab_name(), time=elapsed))
            self._chip.setToolTip(_tr(
                "paint_timelapse_paused_tip",
                "Click to stop and export up to the pause. Resume from File > Time-lapse."))
            return
        if self._workspace.canvas() is self._canvas:
            self._chip.setText(_tr("paint_timelapse_chip", "Recording {time}")
                               .format(time=elapsed))
            self._chip.setToolTip(_tr(
                "paint_timelapse_chip_tip",
                "This canvas is being recorded; pauses are left out. "
                "Click to stop and export the video."))
            return
        self._chip.setText(_tr("paint_timelapse_chip_other", "Recording {tab}")
                           .format(tab=self._tab_name()))
        self._chip.setToolTip(_tr(
            "paint_timelapse_chip_other_tip",
            "Only the tab the recording was started on is recorded, not this one. "
            "Click to stop and export the video."))

    def _tab_name(self) -> str:
        tabs = self._workspace._tabs   # noqa: SLF001
        return tabs.tabText(tabs.indexOf(self._canvas)).rstrip(" *")

    def _on_chip(self) -> None:
        if self.recording:
            self.stop()
        else:
            from Imervue.gui.background_jobs import open_background_jobs
            open_background_jobs(self._workspace.window())

    # ---- recording -------------------------------------------------------

    def toggle(self, on: bool) -> None:
        """The menu entry: start a recording, or stop the running one."""
        if on:
            self.start()
        else:
            self.stop()
        self.refresh()

    def _toggle_pause(self) -> None:
        if self._recorder is not None:
            self._recorder.set_paused(not self.paused)
            self._schedule_capture()
            self.refresh()

    def start(self) -> bool:
        """Start recording the active canvas; False when it did not start."""
        if self.recording:
            return False
        if self.unsaved and not self._may_lose(_tr(
                "paint_timelapse_replace",
                "The last recording has not been exported. A new one replaces it.")):
            return False
        try:
            remove_stale_recordings()
            store = TimelapseStore()
        except OSError as exc:
            logger.warning("Could not start a time-lapse recording: %s", exc)
            self._toast("error", self._stopped_text(str(exc)))
            return False
        self._drop_store()
        self._warned_low = False
        dispatcher = self._workspace._dispatcher   # noqa: SLF001
        self._canvas = self._workspace.canvas()
        self._canvas.image_loaded.connect(self._follow_document)
        self._recorder = TimelapseRecorder(
            store, travel=lambda: dispatcher.pointer_travel, brush=self._brush_mark,
            on_change=self._schedule_capture)
        self._follow_document()
        self.refresh()
        return True

    def _follow_document(self, *_args) -> None:
        """Record the canvas's document, also after it opened another picture."""
        document = self._canvas.document()
        if self._recorder is not None and document is not self._document:
            self._document = document
            self._recorder.watch(document)
            self._schedule_capture()

    def _brush_mark(self) -> BrushMark | None:
        at = self._workspace._dispatcher.pointer_at   # noqa: SLF001
        if at is None:
            return None
        state = self._workspace.state()
        radius = state.brush.size / 2 if state.tool in _SIZED_TOOLS else 0.0
        return BrushMark(at[0], at[1], radius)

    def _schedule_capture(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def _capture_rest(self) -> None:
        """What the pen left behind when it stopped, and everything that is no stroke."""
        recorder = self._recorder
        if recorder is None:
            return
        recorder.capture()
        if recorder.pending or recorder.writing:
            self._timer.start()
        if recorder.error:
            self.stop(ask=False)
            return
        if recorder.store.low_on_space and not self._warned_low:
            self._warned_low = True
            self._warn_low_disk(recorder.store)
        self._show_recording()

    def _warn_low_disk(self, store: TimelapseStore) -> None:
        """The recording goes on, but the disk it is kept on is filling up."""
        free = free_bytes(store.folder)
        if free is not None:
            self._toast("warning", _tr(
                "paint_timelapse_low_disk",
                "Only {free} is left on the disk that keeps the recording. It stops at {limit}, "
                "and what was recorded until then is kept.").format(
                    free=size_text(free), limit=size_text(MIN_FREE_BYTES)))

    def canvas_closing(self, canvas) -> None:
        """*canvas*'s tab is about to go: keep what was recorded of it."""
        if self.recording and canvas is self._canvas:
            self.stop(ask=False)

    def stop(self, *, ask: bool = True) -> bool:
        """End the recording, optionally offer export and return whether an export started."""
        if not self.recording:
            return False
        recorder, canvas = self._recorder, self._canvas
        self._timer.stop()
        self._remember_place(canvas)
        canvas.image_loaded.disconnect(self._follow_document)
        recorder.stop()
        self._recorder = self._canvas = self._document = None
        painted = len(recorder.store.changes) > 1
        if painted:
            self._store, self._exported = recorder.store, False
        else:
            recorder.store.retire()
        self.refresh()
        if recorder.error:
            self._toast("error", self._stopped_text(recorder.error))
        elif not painted:
            self._toast("info", _tr("paint_timelapse_empty",
                                    "Nothing was painted, so there is no time-lapse."))
        elif ask:
            return self.export()
        else:
            self._offer_later()
        return False

    def _remember_place(self, canvas) -> None:
        """Where the video is suggested to go: beside the picture, under its name."""
        status = document_status(canvas)
        known = status.saved_path or status.source
        self._folder = str(Path(known).parent) if known else ""
        self._stem = Path(known).stem if known else self._tab_name()

    @staticmethod
    def _stopped_text(error: str) -> str:
        if error == DISK_ALMOST_FULL:
            error = _tr("paint_timelapse_disk_almost_full", DISK_ALMOST_FULL)
        return _tr("paint_timelapse_stopped",
                   "The time-lapse recording stopped: {error}").format(error=error)

    def _offer_later(self) -> None:
        self._toast("info", _tr(
            "paint_timelapse_kept",
            "The recording is kept until you start another or close Imervue."),
            action=(_export_text(), self.export))

    # ---- exporting -------------------------------------------------------

    def export(self) -> bool:
        """Ask for the video's settings and place, then write it in the background."""
        if self._store is None or self.exporting:
            return False
        if find_ffmpeg() is None:
            self._toast("error", NO_FFMPEG)
            return False
        settings = self._ask_settings()
        output = self._ask_output(settings) if settings is not None else ""
        if not output:
            self._offer_later()
            return False
        return self.export_to(output, settings, check_space=True)

    def _ask_settings(self) -> TimelapseSettings | None:
        dialog = TimelapseDialog(
            self._store, TimelapseSettings.from_dict(user_setting_dict.get(SETTING_KEY)),
            self._workspace)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        settings = dialog.settings()
        dialog.deleteLater()
        if not accepted:
            return None
        user_setting_dict[SETTING_KEY] = settings.to_dict()
        schedule_save()
        return settings

    def _ask_output(self, settings: TimelapseSettings) -> str:
        ext = EXTENSIONS[settings.fmt]
        folder = Path(self._folder) if self._folder else Path.home()
        suggested = free_names(folder, [f"{self._stem}_timelapse"], ext)[0]
        path, _ = QFileDialog.getSaveFileName(
            self._workspace, _tr("paint_timelapse_title", "Export Time-lapse"),
            str(suggested), f"*{ext}")
        return save_path_with_suffix(self._workspace, path, ext)

    def _has_room(self, output: str, settings: TimelapseSettings) -> bool:
        """Whether the disk of *output* can take the video, or the user wants to try."""
        needed, free = estimated_bytes(self._store, settings), free_bytes(Path(output).parent)
        return free is None or free >= needed * _ROOM_WANTED or self._try_anyway(needed, free)

    def _try_anyway(self, needed: int, free: int) -> bool:
        box = QMessageBox(
            QMessageBox.Icon.Warning, _tr("paint_timelapse_room_title", "Low Disk Space"),
            _tr("paint_timelapse_room_text",
                "The video may need about {needed}, and the disk it is saved on has {free} "
                "left.").format(needed=size_text(needed), free=size_text(free)),
            QMessageBox.StandardButton.Cancel, self._workspace)
        anyway = box.addButton(_tr("paint_timelapse_room_anyway", "Export Anyway"),
                               QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        return clicked is anyway

    def export_to(self, output: str, settings: TimelapseSettings, *,
                  check_space: bool = False) -> bool:
        """Write the kept recording to *output*, optionally asking about low disk space."""
        store = self._store
        if store is None or self.exporting:
            return False
        expected, error = export_destination(output)
        if error:
            self._on_exported(False, error)
            return False
        if check_space and not self._has_room(output, settings):
            self._offer_later()
            return False
        # The low-space question runs a nested event loop.
        if self._store is not store or self.exporting:
            return False
        from Imervue.gui.background_jobs import job_registry
        worker = TimelapseExportWorker(store, output, settings, expected=expected)
        worker.progress.connect(self._on_progress)
        worker.done.connect(self._on_exported)
        worker.low_space.connect(self._on_low_space)
        self._worker, self._percent = worker, 0
        job_registry().add(worker, _tr("paint_timelapse_job", "Export time-lapse: {name}")
                           .format(name=Path(output).name), owned=True)
        worker.start()
        self.refresh()
        return True

    def _on_progress(self, percent: int) -> None:
        self._percent = percent
        self.refresh()

    def _on_low_space(self, needed: int, free: int) -> None:
        self._toast("warning", _tr(
            "paint_timelapse_low_export",
            "The disk may fill up before the video is done: about {needed} more is needed, and "
            "{free} is left. Free some space while the export goes on.").format(
                needed=size_text(needed), free=size_text(free)))

    def _on_exported(self, ok: bool, message: str) -> None:
        exported = self._worker
        self._worker = None
        if ok:
            # A recording started meanwhile has replaced the exported one.
            self._exported = self._exported or exported.reads(self._store)
            self._announce(message)
        elif message == CANCELLED:
            self._toast("info", _tr("video_edit_cancelled", "Export cancelled."))
        elif message == DISK_FULL:
            self._toast("error", _tr(
                "paint_timelapse_export_full",
                "The export stopped because the disk is full. Free some space, make the video "
                "shorter or smaller, or save it to another disk."),
                action=(_export_text(), self.export))
        elif message == TARGET_CHANGED:
            self._toast("error", _tr(
                "video_edit_target_changed",
                "The destination changed during export. Choose another name or try again."))
        elif message == TARGET_LOCKED:
            self._toast("error", _tr(
                "video_edit_target_locked",
                "Can't replace the target: it is open in another program. "
                "Close it there, or export under another name."))
        else:
            self._toast("error", _tr("video_edit_export_failed", "Export failed: {error}")
                        .format(error=message))
        self.refresh()

    def _announce(self, path: str) -> None:
        from Imervue.system.file_manager import reveal_or_warn
        self._toast("success", _tr("video_edit_export_done", "Video exported: {name}").format(
            name=Path(path).name),
            action=(_tr("video_edit_show_in_folder", "Show in Folder"),
                    lambda: reveal_or_warn(path)))

    def _toast(self, level: str, text: str, action=None) -> None:
        getattr(self._workspace.toast, level)(text, action=action)

    # ---- letting go ------------------------------------------------------

    def discard(self) -> bool:
        """Drop the running or kept recording, after asking when no video was made of it."""
        if self.unsaved and not self._may_lose(_tr(
                "paint_timelapse_discard_text", "The recording has not been exported.")):
            return False
        self.drop()
        return True

    def drop(self) -> None:
        """Drop the running and the kept recording without asking."""
        if self.recording:
            self._timer.stop()
            self._canvas.image_loaded.disconnect(self._follow_document)
            self._recorder.stop()
            self._recorder.store.retire()
            self._recorder = self._canvas = self._document = None
        self._drop_store()
        self.refresh()

    def _drop_store(self) -> None:
        if self._store is not None:
            self._store.retire()
            self._store = None

    def confirm_close(self) -> bool:
        """The workspace is closing: whether it may, asking about an unexported recording."""
        return not self.unsaved or self._may_lose(_tr(
            "paint_timelapse_close_text",
            "The time-lapse recording has not been exported. Closing deletes it."))

    def _may_lose(self, text: str) -> bool:
        """Ask before an unexported recording goes; Export… is offered and means no."""
        box = QMessageBox(QMessageBox.Icon.Warning,
                          _tr("paint_timelapse_lose_title", "Unexported Time-lapse"), text,
                          QMessageBox.StandardButton.NoButton, self._workspace)
        export = box.addButton(_export_text(),
                               QMessageBox.ButtonRole.AcceptRole)
        drop = box.addButton(_tr("paint_timelapse_discard", "Discard Recording"),
                             QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(export)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        if clicked is export:
            if self.recording:
                self.stop()
            else:
                self.export()
        return clicked is drop
