"""The Video Edit tab: preview a video, cut it into segments, and export the result.

The preview is the viewer's own :class:`VideoPlayerOverlay`, embedded in the
preview area. Under it the timeline shows the kept segments, the In / Out marks
and the playhead. The right column lists the segments and holds the output
settings and the export. ffmpeg reads the source (:class:`ProbeWorker`) and
writes the export (:class:`ExportWorker`) off the GUI thread.

Keys while the tab has focus: Space play / pause, I / O mark In / Out, A add the
In-Out range, S split at the playhead, Delete remove the selected segment,
Left / Right one frame, Shift+Left / Shift+Right five seconds.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from Imervue.gpu_image_view.video_player import VideoPlayerOverlay
from Imervue.gui.control_tooltips import enable_control_tooltips
from Imervue.gui.dialog_rows import save_path_with_suffix
from Imervue.image.video_frames import VIDEO_EXTENSIONS, is_video_path
from Imervue.gui.workspace_widgets import WorkspaceWelcome
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.system.free_names import free_names
from Imervue.system.ui_scale import scaled_px
from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
from Imervue.video_edit.ffmpeg_command import (
    ProbeResult,
    VideoEditError,
    check_exportable,
    same_file,
    snapshot_name,
)
from Imervue.video_edit.segment_history import SegmentHistory
from Imervue.video_edit.project import (
    SETTINGS_KEY,
    Segment,
    VideoExportSettings,
    format_time_ms,
    make_segment,
    move_segment,
    remove_segment,
    split_segments,
    total_duration_ms,
    whole_video,
)
from Imervue.video_edit.settings_panel import VideoSettingsPanel
from Imervue.video_edit.timeline_widget import TimelineWidget
from Imervue.video_edit.workers import CANCELLED, TARGET_LOCKED, ExportWorker, ProbeWorker

logger = logging.getLogger("Imervue.video_edit")

_RIGHT_COLUMN_WIDTH = 340
_LONG_SEEK_MS = 5000
_DEFAULT_FRAME_MS = 40
_JOIN_TIMEOUT_MS = 5000
_PREVIEW_MIN_HEIGHT = 200
_WELCOME_WIDTH = 420
_STATUS_LINES = 4
_OPEN_VIDEO = ("video_edit_open", "Open Video…")     # the text's key and its English


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def segment_label(index: int, segment: Segment) -> str:
    """List text of a segment: ``1.  0:01.200 – 0:05.000  (3.8 s)``."""
    return (f"{index + 1}.  {format_time_ms(segment.start_ms)} – "
            f"{format_time_ms(segment.end_ms)}  ({segment.duration_ms / 1000:.1f} s)")


def _ask_replace_cut_list(parent, name: str) -> bool:
    """Ask before another video replaces the cut list built for *name* (No is the default)."""
    from Imervue.gui.dialog_rows import confirm
    return confirm(parent, _tr("video_edit_replace_title", "Replace the Cut List?"),
                   _tr("video_edit_replace_text",
                       "Opening another video discards the segments you made for {name}.").format(
                           name=name))


def video_file_filter() -> str:
    """The Open dialog's filter: every video extension the viewer lists."""
    patterns = " ".join(f"*{ext}" for ext in sorted(VIDEO_EXTENSIONS))
    return f"{_tr('video_edit_videos', 'Videos')} ({patterns})"


class VideoEditWorkspace(QWidget):
    """The Video Edit tab body; see the module docstring."""

    # Export progress 0-100 while one runs, -1 once it ends (the main window shows it on the tab).
    export_progress = Signal(int)

    def __init__(self, parent: QWidget | None = None, *,
                 current_video: Callable[[], str | None] | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._current_video = current_video or (lambda: None)
        self._source: str | None = None
        self._probe: ProbeResult | None = None
        self._segments: tuple[Segment, ...] = ()
        self._kept_segments: tuple[Segment, ...] = ()   # what cut_lists holds for the source
        self._history = SegmentHistory()
        # True while the list is still the whole-video default: the first
        # added In-Out range then replaces it instead of joining it.
        self._pristine = True
        self._in_ms: int | None = None
        self._out_ms: int | None = None
        self._last_output: str | None = None
        self._probe_worker: ProbeWorker | None = None
        self._export_worker: ExportWorker | None = None
        self._settings = VideoExportSettings.from_dict(user_setting_dict.get(SETTINGS_KEY))
        layout = QHBoxLayout(self)
        layout.addLayout(self._build_left_column(), 1)
        layout.addWidget(self._build_right_column())
        self._build_shortcuts()
        self._refresh()
        enable_control_tooltips(self)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _button(self, key: str, fallback: str, slot: Callable[[], None], *,
                tip: str = "") -> QPushButton:
        button = QPushButton(_tr(key, fallback))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(slot)
        if tip:
            button.setToolTip(tip)
        return button

    def _build_left_column(self) -> QVBoxLayout:
        column = QVBoxLayout()
        self._preview = QFrame()
        self._preview.setObjectName("videoEditPreview")
        self._preview.setMinimumHeight(_PREVIEW_MIN_HEIGHT)
        self._preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        placeholder_layout = QVBoxLayout(self._preview)
        self._placeholder = self._build_welcome()
        placeholder_layout.addWidget(self._placeholder, 0, Qt.AlignmentFlag.AlignCenter)
        self._player = VideoPlayerOverlay(self._preview)
        self._player.position_changed.connect(self._on_position)
        self._player.duration_changed.connect(self._on_player_duration)
        self._timeline = TimelineWidget()
        self._timeline.seek_requested.connect(self._player.seek)
        column.addWidget(self._preview, 1)
        column.addWidget(self._timeline)
        column.addLayout(self._build_transport_rows())
        return column

    def _build_welcome(self) -> WorkspaceWelcome:
        """The card shown while no video is open, with the two ways to open one."""
        card = WorkspaceWelcome(_tr("video_edit_tab_title", "Video Edit"), _tr(
            "video_edit_empty", "Open a video, or show one in the Imervue tab, to edit it here."))
        card.setMaximumWidth(scaled_px(_WELCOME_WIDTH))
        for text, slot, primary in (
                (_tr(*_OPEN_VIDEO), self.choose_source, True),
                (_tr("video_edit_use_viewer", "Use Viewer's Video"), self.load_viewer_video,
                 False)):
            button = card.add_action(text, slot, primary=primary)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)     # a click keeps the editing keys
        return card

    def _build_transport_rows(self) -> QVBoxLayout:
        """File actions on one row, cutting actions and the marks on the next."""
        rows = QVBoxLayout()
        self._open_button = self._button(*_OPEN_VIDEO, self.choose_source)
        self._use_viewer_button = self._button(
            "video_edit_use_viewer", "Use Viewer's Video", self.load_viewer_video)
        self._in_button = self._button("video_edit_mark_in", "Mark In", self.mark_in, tip="I")
        self._out_button = self._button("video_edit_mark_out", "Mark Out", self.mark_out, tip="O")
        self._add_button = self._button(
            "video_edit_add_segment", "Add In–Out", self.add_in_out_segment, tip="A")
        self._split_button = self._button(
            "video_edit_split", "Split at Playhead", self.split_at_playhead, tip="S")
        self._snapshot_button = self._button(
            "video_edit_snapshot", "Save Frame…", self.save_snapshot)
        self._marks_label = QLabel()
        for widgets in ((self._open_button, self._use_viewer_button, self._snapshot_button),
                        (self._in_button, self._out_button, self._add_button,
                         self._split_button, self._marks_label)):
            row = QHBoxLayout()
            for widget in widgets:
                row.addWidget(widget)
            row.addStretch(1)
            rows.addLayout(row)
        return rows

    def _build_right_column(self) -> QWidget:
        panel = QWidget()
        panel.setFixedWidth(scaled_px(_RIGHT_COLUMN_WIDTH))
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        column = QVBoxLayout(body)
        column.addWidget(self._build_segment_group())
        output = QGroupBox(_tr("video_edit_output", "Output"))
        output_layout = QVBoxLayout(output)
        self._settings_panel = VideoSettingsPanel(self._settings)
        self._settings_panel.changed.connect(self._on_settings_changed)
        output_layout.addWidget(self._settings_panel)
        self._length_label = QLabel()
        output_layout.addWidget(self._length_label)
        column.addWidget(output)
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        layout.addWidget(self._build_export_box())
        return panel

    def _build_segment_group(self) -> QGroupBox:
        group = QGroupBox(_tr("video_edit_segments", "Segments"))
        layout = QVBoxLayout(group)
        self._segment_list = QListWidget()
        self._segment_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._segment_list.currentRowChanged.connect(self._on_segment_selected)
        layout.addWidget(self._segment_list)
        grid = QGridLayout()
        self._remove_button = self._button(
            "video_edit_remove", "Remove", self.remove_selected, tip="Delete")
        self._up_button = self._button("video_edit_move_up", "Up", lambda: self.move_selected(-1))
        self._down_button = self._button(
            "video_edit_move_down", "Down", lambda: self.move_selected(1))
        self._reset_button = self._button(
            "video_edit_reset", "Whole Video", self.reset_segments)
        for index, button in enumerate((self._up_button, self._down_button,
                                        self._remove_button, self._reset_button)):
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)
        return group

    def _build_export_box(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)               # its default margins match the groups above
        self._export_button = self._button("video_edit_export", "Export…", self.choose_export)
        self._export_button.setProperty("primary", True)
        self._cancel_button = self._button("video_edit_cancel", "Cancel", self.cancel_export)
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._status = QLabel()
        self._status.setTextFormat(Qt.TextFormat.PlainText)
        self._status.setWordWrap(True)
        self._status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._reveal_button = self._button(
            "video_edit_show_in_folder", "Show in Folder", self._reveal_output)
        for widget in (self._export_button, self._progress, self._cancel_button,
                       self._status, self._reveal_button):
            layout.addWidget(widget)
        return box

    def _build_shortcuts(self) -> None:
        context = Qt.ShortcutContext.WidgetWithChildrenShortcut
        frame = self._frame_ms
        bindings = (
            ("Space", self._player.toggle_play),
            ("I", self.mark_in),
            ("O", self.mark_out),
            ("A", self.add_in_out_segment),
            ("S", self.split_at_playhead),
            ("Delete", self.remove_selected),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Y", self.redo),
            ("Ctrl+Shift+Z", self.redo),
            ("Left", lambda: self.step(-frame())),
            ("Right", lambda: self.step(frame())),
            ("Shift+Left", lambda: self.step(-_LONG_SEEK_MS)),
            ("Shift+Right", lambda: self.step(_LONG_SEEK_MS)),
        )
        self._shortcuts = []
        for keys, slot in bindings:
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(context)
            shortcut.activated.connect(slot)
            self._shortcuts.append(shortcut)

    # ------------------------------------------------------------------
    # Public state
    # ------------------------------------------------------------------
    @property
    def source(self) -> str | None:
        """The video being edited, or None."""
        return self._source

    @property
    def segments(self) -> tuple[Segment, ...]:
        """The kept segments, in output order."""
        return self._segments

    @property
    def marks(self) -> tuple[int | None, int | None]:
        """The In and Out marks in ms (None when unset)."""
        return self._in_ms, self._out_ms

    @property
    def probe(self) -> ProbeResult | None:
        """What ffmpeg read from the source, once it has."""
        return self._probe

    @property
    def export_running(self) -> bool:
        """Whether an export is in progress."""
        return self._export_worker is not None

    def _duration_ms(self) -> int:
        if self._probe is not None and self._probe.duration_ms > 0:
            return self._probe.duration_ms
        return self._player.duration_ms()

    def _frame_ms(self) -> int:
        fps = self._probe.fps if self._probe is not None else 0.0
        return round(1000 / fps) if fps > 0 else _DEFAULT_FRAME_MS

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def choose_source(self) -> None:
        """Ask for a video file and load it."""
        start = str(Path(self._source).parent) if self._source else ""
        path, _ = QFileDialog.getOpenFileName(
            self, _tr(*_OPEN_VIDEO), start, video_file_filter())
        if path:
            self.load(path)

    def load_viewer_video(self) -> bool:
        """Load the video the viewer shows; return whether there was one."""
        path = self._current_video()
        if not path or not is_video_path(path):
            self._set_status(_tr("video_edit_no_viewer_video",
                                 "The Imervue tab is not showing a video."))
            return False
        self.load(path)
        return True

    def load(self, path: str) -> None:
        """Start editing ``path``: preview it, and read its streams with ffmpeg.

        A cut list the user built is replaced only after a Yes; it used to be
        wiped by Open, "Use Viewer's Video" or the tab's auto-load.
        """
        if self.export_running:
            self._set_status(_tr("video_edit_busy", "Wait for the export to finish."))
            return
        if self._source and not self._pristine and str(path) != self._source \
                and not _ask_replace_cut_list(self, Path(self._source).name):
            return
        self._history.clear()
        self._source = str(path)
        self._probe = None
        self._segments = ()
        self._kept_segments = ()
        self._pristine = True
        self._in_ms = self._out_ms = None
        self._last_output = None
        self._progress.setValue(0)
        self._player.open(self._source, autoplay=False)
        self._set_status(_tr("video_edit_reading", "Reading the video…"))
        self._start_probe(self._source)
        self._refresh()
        self.setFocus()

    def _start_probe(self, path: str) -> None:
        old = self._probe_worker
        if old is not None:
            old.done.disconnect()
            old.wait()
        worker = ProbeWorker(path)
        worker.done.connect(self._on_probed)
        self._probe_worker = worker
        worker.start()

    def _on_probed(self, path: str, probe: ProbeResult | None, error: str) -> None:
        worker = self._probe_worker
        if path != self._source or (worker is not None and self.sender() is not worker):
            return
        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self._probe_worker = None
        if probe is None:
            self._set_status(_tr("video_edit_read_failed", "Can't read this video: {error}")
                             .format(error=error or "?"))
            self._refresh()
            return
        self._probe = probe
        status = ""
        if self._pristine:
            from Imervue.video_edit.cut_lists import remembered_cut_list
            kept = remembered_cut_list(path, self._duration_ms())
            if kept:
                self._segments, self._pristine = kept, False
                status = _tr("video_edit_cut_list_restored",
                             "Restored this video's cut list from last time; "
                             "Whole Video starts over.")
            else:
                self._segments = whole_video(self._duration_ms())
        self._set_status(status)
        self._refresh()

    def _on_player_duration(self, duration_ms: int) -> None:
        """Before ffmpeg answers (or if it cannot), the player's length draws the timeline."""
        if self._probe is None:
            self._refresh()
        elif self._probe.duration_ms <= 0:
            if self._pristine and not self.export_running:
                self._segments = whole_video(duration_ms)
            self._refresh()

    def _on_position(self, position_ms: int) -> None:
        self._timeline.set_position(position_ms)

    # ------------------------------------------------------------------
    # Editing
    # ------------------------------------------------------------------
    def _can_edit(self) -> bool:
        return self._probe is not None and self._duration_ms() > 0 and not self.export_running

    def mark_in(self) -> None:
        """Set the In mark at the playhead."""
        if self._can_edit():
            self._in_ms = self._player.position_ms()
            self._refresh()

    def mark_out(self) -> None:
        """Set the Out mark at the playhead."""
        if self._can_edit():
            self._out_ms = self._player.position_ms()
            self._refresh()

    def add_in_out_segment(self) -> bool:
        """Keep the In-Out range as a segment; the first one replaces the whole-video default."""
        if not self._can_edit():
            return False
        if self._in_ms is None or self._out_ms is None:
            self._set_status(_tr("video_edit_need_marks", "Mark In and Out first."))
            return False
        segment = make_segment(self._in_ms, self._out_ms, self._duration_ms())
        if segment is None:
            self._set_status(_tr("video_edit_too_short", "That range is too short."))
            return False
        self._remember()
        self._segments = (segment,) if self._pristine else self._segments + (segment,)
        self._pristine = False
        self._in_ms = self._out_ms = None
        self._set_status("")
        self._refresh(select=len(self._segments) - 1)
        return True

    def split_at_playhead(self) -> bool:
        """Split the segment under the playhead in two; return whether one was split."""
        if not self._can_edit():
            return False
        before = self._segments
        after = split_segments(before, self._player.position_ms())
        if after == before:
            return False
        self._remember()
        self._segments = after
        self._pristine = False
        self._refresh()
        return True

    def remove_selected(self) -> None:
        """Drop the selected segment."""
        row = self._segment_list.currentRow()
        if row < 0 or not self._can_edit():
            return
        self._remember()
        self._segments = remove_segment(self._segments, row)
        self._pristine = False
        self._refresh(select=min(row, len(self._segments) - 1))

    def move_selected(self, delta: int) -> None:
        """Move the selected segment ``delta`` places in the output order."""
        row = self._segment_list.currentRow()
        if row < 0 or not self._can_edit():
            return
        self._remember()
        self._segments, row = move_segment(self._segments, row, delta)
        self._pristine = False
        self._refresh(select=row)

    def reset_segments(self) -> None:
        """Go back to one segment holding the whole video."""
        if not self._can_edit():
            return
        if not self._pristine:
            self._remember()
        self._segments = whole_video(self._duration_ms())
        self._pristine = True
        self._in_ms = self._out_ms = None
        self._refresh()

    def _remember(self) -> None:
        """Record the cut list before an edit, so Ctrl+Z can bring it back."""
        self._history.record((self._segments, self._pristine))

    def undo(self) -> bool:
        """Ctrl+Z: bring back the cut list before the last edit."""
        if not self._can_edit():
            return False
        state = self._history.undo((self._segments, self._pristine))
        return self._apply_history_state(state)

    def redo(self) -> bool:
        """Ctrl+Y / Ctrl+Shift+Z: re-apply the edit undone last."""
        if not self._can_edit():
            return False
        state = self._history.redo((self._segments, self._pristine))
        return self._apply_history_state(state)

    def _apply_history_state(self, state) -> bool:
        if state is None:
            return False
        self._segments, self._pristine = state
        self._refresh()
        return True

    def step(self, delta_ms: int) -> None:
        """Move the playhead ``delta_ms`` (negative goes back)."""
        if self._source:
            self._player.pause()
            self._player.seek(self._player.position_ms() + int(delta_ms))

    def _on_segment_selected(self, row: int) -> None:
        if 0 <= row < len(self._segments):
            self._player.seek(self._segments[row].start_ms)
        self._refresh_timeline()

    def _on_settings_changed(self, settings: VideoExportSettings) -> None:
        self._settings = settings
        user_setting_dict[SETTINGS_KEY] = settings.to_dict()
        schedule_save()
        self._refresh_lengths()

    # ------------------------------------------------------------------
    # Snapshot and export
    # ------------------------------------------------------------------
    def save_snapshot(self) -> str | None:
        """Save the frame on screen as a PNG beside the source; return its path."""
        frame = self._player.current_frame()
        if not self._source or frame is None:
            self._set_status(_tr("video_edit_no_frame", "Play or seek the video first."))
            return None
        source = Path(self._source)
        name = Path(snapshot_name(source.stem, self._player.position_ms()))
        target = free_names(source.parent, [name.stem], name.suffix)[0]
        if not frame.save(str(target), "PNG"):
            self._set_status(_tr("video_edit_save_failed", "Could not save {path}.")
                             .format(path=target))
            return None
        self._last_output = str(target)
        self._set_status(_tr("video_edit_saved", "Saved {path}").format(path=target))
        self._refresh()
        return str(target)

    def suggested_output(self) -> str:
        """A free ``<name>_edit.<ext>`` beside the source."""
        source = Path(self._source or "video")
        return str(free_names(source.parent, [f"{source.stem}_edit"],
                              self._settings.extension)[0])

    def choose_export(self) -> None:
        """Ask where to save, then export there."""
        if self._check_exportable() is None:
            return
        ext = self._settings.extension
        path, _ = QFileDialog.getSaveFileName(
            self, _tr("video_edit_export", "Export…"), self.suggested_output(), f"*{ext}")
        path = save_path_with_suffix(self, path, ext)
        if path:
            self.export_to(path)

    def _check_exportable(self) -> ProbeResult | None:
        if self._source is None or self._probe is None:
            self._set_status(_tr("video_edit_not_ready", "Open a video first."))
            return None
        try:
            check_exportable(self._segments, self._settings, self._probe)
        except VideoEditError as exc:
            self._set_status(_tr("video_edit_cannot_export", "Can't export: {error}")
                             .format(error=exc))
            return None
        return self._probe

    def export_to(self, output: str) -> bool:
        """Start exporting to ``output`` in the background; return whether it started."""
        probe = self._check_exportable()
        if probe is None or self.export_running:
            return False
        if same_file(output, self._source):
            # The original is never replaced: it is also open in the preview.
            self._set_status(_tr(
                "video_edit_same_as_source",
                "Choose another file: the export can't replace the video being edited."))
            return False
        self._player.pause()
        worker = ExportWorker(self._source, output, self._segments, self._settings, probe)
        worker.progress.connect(self._progress.setValue)
        worker.progress.connect(self.export_progress)
        worker.done.connect(self._on_exported)
        self._export_worker = worker
        from Imervue.gui.background_jobs import job_registry
        job_registry().add(worker, _tr("video_edit_job_title", "Export video: {name}")
                           .format(name=Path(output).name))
        self._last_output = None
        self._progress.setValue(0)
        self._set_status(_tr("video_edit_exporting", "Exporting…"))
        self._refresh()
        worker.start()
        return True

    def cancel_export(self) -> None:
        """Stop the running export; nothing is written."""
        if self._export_worker is not None:
            self._export_worker.abort()

    def _on_exported(self, ok: bool, message: str) -> None:
        worker = self._export_worker
        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self._export_worker = None
        self._progress.setValue(100 if ok else 0)
        self.export_progress.emit(-1)
        if ok:
            self._last_output = message
            self._set_status(_tr("video_edit_saved", "Saved {path}").format(path=message))
            self._announce_export(message)
        elif message == CANCELLED:
            self._set_status(_tr("video_edit_cancelled", "Export cancelled."))
        elif message == TARGET_LOCKED:
            self._set_status(_tr(
                "video_edit_target_locked",
                "Can't replace the target: it is open in another program. "
                "Close it there, or export under another name."))
        else:
            self._set_status(_tr("video_edit_export_failed", "Export failed: {error}")
                             .format(error=message))
        self._refresh()

    def _announce_export(self, path: str) -> None:
        """Tell the user an export finished, even from another tab, with a way to the file.

        The result was only written into this tab's status line, so an export
        that ended while the user browsed elsewhere went unnoticed.
        """
        toast = getattr(self.window(), "toast", None)
        if toast is None:
            return
        from Imervue.system.file_manager import reveal_or_warn
        toast.success(_tr("video_edit_export_done", "Video exported: {name}").format(
                          name=Path(path).name),
                      action=(_tr("video_edit_show_in_folder", "Show in Folder"),
                              lambda: reveal_or_warn(path)))

    def _reveal_output(self) -> None:
        if self._last_output:
            from Imervue.system.file_manager import reveal_or_warn
            reveal_or_warn(self._last_output)

    # ------------------------------------------------------------------
    # Lifetime
    # ------------------------------------------------------------------
    def pause(self) -> None:
        """Pause the preview, e.g. when another tab is shown."""
        self._player.pause()

    def shutdown(self) -> None:
        """Stop the export and the preview and join the workers; the window is closing."""
        for worker in (self._export_worker, self._probe_worker):
            if worker is None:
                continue
            # A late result must reach nothing: the widgets are going away.
            QObject.disconnect(worker, None, None, None)
            if isinstance(worker, ExportWorker):
                worker.abort()
            worker.wait(_JOIN_TIMEOUT_MS)
        self._export_worker = self._probe_worker = None
        self._player.shutdown()

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def _set_status(self, text: str) -> None:
        # A multiline ffmpeg diagnostic must leave room for the settings above.
        self._status.setMaximumHeight(_STATUS_LINES * self._status.fontMetrics().lineSpacing())
        self._status.setToolTip(text)
        self._status.setText(text)

    def _keep_cut_list(self) -> None:
        """Save the cut list for this video, or forget it once back to the whole video."""
        if self._source is None or self._probe is None or self.export_running:
            return
        segments = () if self._pristine else self._segments
        if segments == self._kept_segments:
            return
        from Imervue.video_edit.cut_lists import remember_cut_list
        remember_cut_list(self._source, segments)
        self._kept_segments = segments

    def _refresh(self, *, select: int | None = None) -> None:
        self._keep_cut_list()
        loaded = self._source is not None
        editable = self._can_edit()
        if self._placeholder.isHidden() != loaded:
            self._placeholder.setVisible(not loaded)
            # Black around a video, the theme's canvas behind the card.
            self._preview.setStyleSheet(
                "QFrame#videoEditPreview { background: black; }" if loaded else "")
        for widget in (self._in_button, self._out_button, self._add_button, self._split_button,
                       self._remove_button, self._up_button, self._down_button,
                       self._reset_button):
            widget.setEnabled(editable)
        self._snapshot_button.setEnabled(loaded and not self.export_running)
        self._open_button.setEnabled(not self.export_running)
        self._use_viewer_button.setEnabled(not self.export_running)
        self._export_button.setEnabled(editable and bool(self._segments))
        self._settings_panel.setEnabled(not self.export_running)
        self._cancel_button.setVisible(self.export_running)
        self._progress.setVisible(self.export_running or self._progress.value() > 0)
        self._reveal_button.setVisible(self._last_output is not None and not self.export_running)
        self._refresh_segment_list(select)
        self._refresh_marks()
        self._refresh_lengths()
        self._refresh_timeline()

    def _refresh_segment_list(self, select: int | None) -> None:
        current = self._segment_list.currentRow() if select is None else select
        self._segment_list.blockSignals(True)
        try:
            self._segment_list.clear()
            for index, segment in enumerate(self._segments):
                self._segment_list.addItem(segment_label(index, segment))
            if self._segments:
                self._segment_list.setCurrentRow(max(0, min(current, len(self._segments) - 1)))
        finally:
            self._segment_list.blockSignals(False)

    def _refresh_marks(self) -> None:
        def text(ms: int | None) -> str:
            return "–" if ms is None else format_time_ms(ms)
        self._marks_label.setText(
            _tr("video_edit_marks", "In {in_mark}   Out {out_mark}").format(
                in_mark=text(self._in_ms), out_mark=text(self._out_ms)))

    def _refresh_lengths(self) -> None:
        total = total_duration_ms(self._segments)
        self._length_label.setText(_tr("video_edit_length", "Output length: {length}").format(
            length=format_time_ms(round(total / self._settings.speed))))

    def _refresh_timeline(self) -> None:
        row = self._segment_list.currentRow()
        self._timeline.set_state(
            duration_ms=self._duration_ms(), segments=self._segments,
            selected=row if row >= 0 else None, in_ms=self._in_ms, out_ms=self._out_ms)

