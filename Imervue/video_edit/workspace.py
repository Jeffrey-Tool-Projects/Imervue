"""The Video Edit tab: preview a video, cut it into segments, and export the result.

The preview is the viewer's own :class:`VideoPlayerOverlay`, embedded in the
preview area. Under it the timeline shows the kept segments, the In / Out marks
and the playhead. The right column lists the segments and holds the output
settings and the export. ffmpeg reads the source (:class:`ProbeWorker`) and
writes the export (:class:`ExportWorker`) off the GUI thread.

Keys while the tab has focus: Space play / pause, I / O mark In / Out, A add the
In-Out range, S split at the playhead, T trim, D duplicate, P preview the edit, Delete remove,
Left / Right one frame, Shift+Left / Shift+Right five seconds.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QRect, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QListWidget,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from Imervue.gpu_image_view.video_player import VideoPlayerOverlay
from Imervue.gui.control_tooltips import enable_control_tooltips
from Imervue.gui.dialog_rows import save_path_with_suffix
from Imervue.gui.panel_scroll import PanelScrollArea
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
)
from Imervue.video_edit.file_state import FileState, source_file_state, source_matches
from Imervue.video_edit.project import (
    SETTINGS_KEY,
    Segment,
    VideoExportSettings,
    duplicate_segment,
    format_time_ms,
    make_segment,
    move_segment,
    remove_segment,
    segment_index_at,
    split_segments,
    total_duration_ms,
    whole_video,
)
from Imervue.video_edit.segment_history import CutListState, SegmentHistory
from Imervue.video_edit.settings_panel import VideoSettingsPanel, effective_settings
from Imervue.video_edit.snapshot_job import SnapshotJob, save_frame
from Imervue.video_edit.status_label import VideoStatusLabel, announce_output
from Imervue.video_edit.timeline_widget import TimelineWidget
from Imervue.video_edit.workers import (
    CANCELLED, SOURCE_CHANGED, TARGET_CHANGED, TARGET_LOCKED, ExportWorker, ProbeWorker,
    export_destination, is_empty_output,
)

logger = logging.getLogger("Imervue.video_edit")

_RIGHT_COLUMN_WIDTH = 340
_LONG_SEEK_MS = 5000
_DEFAULT_FRAME_MS = 40
_PREVIEW_MIN_HEIGHT = 200
_WELCOME_WIDTH = 420
_MIN_SEGMENT_ROWS = 3
_MAX_SEGMENT_ROWS = 6
_OPEN_VIDEO = ("video_edit_open", "Open Video…")     # the text's key and its English
_SAVED = ("video_edit_saved", "Saved {path}")
_SAVE_FAILED = ("video_edit_save_failed", "Could not save {path}.")
_SHOW_IN_FOLDER = ("video_edit_show_in_folder", "Show in Folder")
_SOURCE_CHANGED = ("video_edit_source_changed",
                   "The source video changed or is unavailable. "
                   "Reopen it before previewing or exporting.")


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def segment_label(index: int, segment: Segment) -> str:
    """List text of a segment: ``1.  0:01.200 – 0:05.000  (3.8 s)``."""
    return (f"{index + 1}.  {format_time_ms(segment.start_ms)} – "
            f"{format_time_ms(segment.end_ms)}  ({segment.duration_ms / 1000:.1f} s)")


def _ask_replace_cut_list(parent, name: str) -> bool:
    """Ask before replacing cuts, including when the file at the same path changed."""
    from Imervue.gui.dialog_rows import confirm
    prompt = _tr("video_edit_replace_text",
                 "Opening this video will replace the current cut list for {name}. Continue?")
    return confirm(parent, _tr("video_edit_replace_title", "Replace the Cut List?"),
                   prompt.format(name=name))


def video_file_filter() -> str:
    """The Open dialog's filter: every video extension the viewer lists."""
    patterns = " ".join(f"*{ext}" for ext in sorted(VIDEO_EXTENSIONS))
    return f"{_tr('video_edit_videos', 'Videos')} ({patterns})"


class _ActionRow(QHBoxLayout):
    """Wrap actions by their actual size and leave keyboard order unchanged."""

    def minimumSize(self) -> QSize:  # noqa: N802 - Qt override
        size = QSize(0, 0)
        for index in range(self.count()):
            size = size.expandedTo(self.itemAt(index).minimumSize())
        return size

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt override
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt override
        return self._place(width)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 - Qt override
        QLayout.setGeometry(self, rect)
        self._place(rect.width(), rect)

    def _place(self, width: int, rect: QRect | None = None) -> int:
        x = y = 0
        height = self.sizeHint().height()
        gap = self.spacing()
        for index in range(self.count()):
            item = self.itemAt(index)
            size = item.sizeHint()
            if x and x + size.width() > width:
                x = 0
                y += height + gap
            if rect is not None:
                item.setGeometry(QRect(rect.x() + x, rect.y() + y, size.width(), height))
            x += size.width() + gap
        return y + height


class _VideoEditScrollArea(PanelScrollArea):
    """Leave room for both columns of segment actions even with long translations."""

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        hint = super().minimumSizeHint()
        content = self.widget().minimumSizeHint().width()
        bar = self.verticalScrollBar().sizeHint().width()
        hint.setWidth(max(scaled_px(_RIGHT_COLUMN_WIDTH), content + bar))
        return hint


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
        self._opening_state: FileState | None = None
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
        self._snapshot_job: SnapshotJob | None = None
        self._probe_worker: ProbeWorker | None = None
        self._export_worker: ExportWorker | None = None
        self._preview_dialog: QDialog | None = None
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
            "video_edit_snapshot", "Save Frame…", lambda: self._save_frame(background=True))
        self._marks_label = QLabel()
        for widgets in ((self._open_button, self._use_viewer_button, self._snapshot_button),
                        (self._in_button, self._out_button, self._add_button,
                         self._split_button, self._marks_label)):
            row = _ActionRow()
            for widget in widgets:
                row.addWidget(widget)
            rows.addLayout(row)
        return rows

    def _build_right_column(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        column = QVBoxLayout(body)
        column.addWidget(self._build_segment_group())
        output = QGroupBox(_tr("video_edit_output", "Output"))
        output_layout = QVBoxLayout(output)
        preferences = VideoExportSettings.from_dict(user_setting_dict.get(SETTINGS_KEY))
        self._settings = effective_settings(preferences)
        self._settings_panel = VideoSettingsPanel(preferences)
        self._settings_panel.changed.connect(self._on_settings_changed)
        output_layout.addWidget(self._settings_panel)
        self._length_label = QLabel()
        self._length_label.setWordWrap(True)
        output_layout.addWidget(self._length_label)
        column.addWidget(output)
        column.addStretch(1)
        scroll = _VideoEditScrollArea(body)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(scroll, 1)
        layout.addWidget(self._build_export_box())
        return panel

    def _build_segment_group(self) -> QGroupBox:
        group = QGroupBox(_tr("video_edit_segments", "Segments"))
        layout = QVBoxLayout(group)
        self._segment_list = QListWidget()
        self._segment_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._segment_list.itemSelectionChanged.connect(self._on_segment_selected)
        self._segment_list.itemDoubleClicked.connect(self.trim_selected)
        layout.addWidget(self._segment_list)
        grid = QGridLayout()
        self._trim_button = self._button(
            "video_edit_trim", "Trim…", self.trim_selected, tip="T")
        self._duplicate_button = self._button(
            "video_edit_duplicate", "Duplicate", self.duplicate_selected, tip="D")
        self._remove_button = self._button(
            "video_edit_remove", "Remove", self.remove_selected, tip="Delete")
        self._up_button = self._button("video_edit_move_up", "Up", lambda: self.move_selected(-1))
        self._down_button = self._button(
            "video_edit_move_down", "Down", lambda: self.move_selected(1))
        self._reset_button = self._button(
            "video_edit_reset", "Whole Video", self.reset_segments)
        for index, button in enumerate((self._trim_button, self._duplicate_button,
                                        self._up_button, self._down_button,
                                        self._remove_button, self._reset_button)):
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)
        return group

    def _build_export_box(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)               # its default margins match the groups above
        self._preview_button = self._button(
            "video_edit_preview", "Preview Edit…", self.preview_edit, tip="P")
        self._export_button = self._button("video_edit_export", "Export…", self.choose_export)
        self._export_button.setProperty("primary", True)
        actions = QHBoxLayout()
        actions.addWidget(self._preview_button)
        actions.addWidget(self._export_button, 1)
        layout.addLayout(actions)
        self._cancel_button = self._button("video_edit_cancel", "Cancel", self.cancel_export)
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._status = VideoStatusLabel()
        self._reveal_button = self._button(*_SHOW_IN_FOLDER, self._reveal_output)
        for widget in (self._progress, self._cancel_button, self._status, self._reveal_button):
            layout.addWidget(widget)
        return box

    def _build_shortcuts(self) -> None:
        context = Qt.ShortcutContext.WidgetWithChildrenShortcut
        frame = self._frame_ms
        commands = (
            ("Space", self._player.toggle_play),
            ("I", self.mark_in),
            ("O", self.mark_out),
            ("A", self.add_in_out_segment),
            ("S", self.split_at_playhead),
            ("T", self.trim_selected),
            ("D", self.duplicate_selected),
            ("P", self.preview_edit),
            ("Delete", self.remove_selected),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Y", self.redo),
            ("Ctrl+Shift+Z", self.redo),
        )
        steps = {
            "Left": lambda: self.step(-frame()),
            "Right": lambda: self.step(frame()),
            "Shift+Left": lambda: self.step(-_LONG_SEEK_MS),
            "Shift+Right": lambda: self.step(_LONG_SEEK_MS),
        }
        self._shortcuts = []
        for keys, slot in (*commands, *steps.items()):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(context)
            shortcut.setAutoRepeat(keys in steps)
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

    def load(self, path: str, *, reuse_current: bool = False) -> None:
        """Open a video. Viewer requests can reuse a pending probe or an unchanged file."""
        path = str(path)
        same_path = path == self._source
        if reuse_current and same_path and (self._probe_worker is not None or self.export_running):
            return
        if self.export_running:
            self._set_status(_tr("video_edit_busy", "Wait for the export to finish."))
            return
        unsaved = self.save_pending_cuts()
        state = source_file_state(path)
        current = (same_path and self._probe is not None
                   and self._probe.source_state in (None, state))
        if reuse_current and current:
            return
        if self._source and (unsaved is not None or (not self._pristine and not current)) \
                and not _ask_replace_cut_list(self, Path(self._source).name):
            return
        if same_path:
            # QMediaPlayer keeps the old handle when handed the same URL again.
            self._player.stop()
        self._history.clear()
        self._source = path
        self._opening_state = state
        self._probe = None
        self._segments = ()
        self._kept_segments = ()
        self._pristine = True
        self._in_ms = self._out_ms = None
        self._reset_output()
        self._player.open(self._source, autoplay=False)
        self._set_status(_tr("video_edit_reading", "Reading the video…"))
        self._start_probe(self._source)
        self._refresh()
        self.setFocus()

    def _start_probe(self, path: str) -> None:
        old = self._probe_worker
        if old is not None:
            self._probe_worker = None
            old.release(self, cancel=True)
        worker = ProbeWorker(path)
        worker.done.connect(self._probe_finished)
        self._probe_worker = worker
        worker.start()

    def _probe_finished(self, path: str, probe: ProbeResult | None, error: str) -> None:
        # A queued result can outlive its connection, even when reopening the same path.
        worker = self._probe_worker
        if worker is None or self.sender() is not worker:
            return
        self._probe_worker = None
        worker.release(self, cancel=False)
        self._on_probed(path, probe, error)

    def _on_probed(self, path: str, probe: ProbeResult | None, error: str) -> None:
        if path != self._source:
            return
        # The player may have opened a different file, or the result sat in Qt's queue.
        if probe is not None and probe.source_state is not None and (
                probe.source_state != self._opening_state
                or not source_matches(path, probe.source_state)):
            probe, error = None, SOURCE_CHANGED
        self._opening_state = None
        if probe is None:
            if error == SOURCE_CHANGED:
                self._show_source_changed()
            else:
                self._set_status(_tr("video_edit_read_failed", "Can't read this video: {error}")
                                 .format(error=error or "?"))
            self._refresh()
            return
        self._probe = probe
        status = ""
        if self._pristine:
            from Imervue.video_edit.cut_lists import remembered_cut_list
            kept = remembered_cut_list(path, self._duration_ms(), state=probe.source_state)
            if kept:
                self._kept_segments = kept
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
            self._refresh_marks()
            self._refresh_timeline()

    def mark_out(self) -> None:
        """Set the Out mark at the playhead."""
        if self._can_edit():
            self._out_ms = self._player.position_ms()
            self._refresh_marks()
            self._refresh_timeline()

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
        segments = (segment,) if self._pristine else self._segments + (segment,)
        self._in_ms = self._out_ms = None
        self._set_status("")
        self._edit(segments, select=len(segments) - 1)
        return True

    def split_at_playhead(self) -> bool:
        """Split under the playhead, preferring the selected row for overlapping cuts."""
        if not self._can_edit():
            return False
        position = self._player.position_ms()
        row = segment_index_at(self._segments, position, selected=self._selected_row())
        if row is None:
            return False
        after = split_segments(self._segments, position, index=row)
        if after == self._segments:
            return False
        self._edit(after, select=row)
        return True

    def trim_selected(self) -> bool:
        """Adjust the selected segment's source times without changing its place in the list."""
        row = self._selected_row()
        if row < 0 or not self._can_edit():
            return False
        from Imervue.video_edit.trim_dialog import TrimDialog
        self._player.pause()
        before = self._segments
        dialog = TrimDialog(before[row], self._duration_ms(), self.marks, self)
        try:
            if dialog.exec() != TrimDialog.DialogCode.Accepted:
                return False
            segment = dialog.segment()
        finally:
            dialog.deleteLater()
        if segment is None or segment == before[row] or self._segments is not before:
            return False
        self._edit((*before[:row], segment, *before[row + 1:]), select=row)
        self._player.seek(segment.start_ms)
        return True

    def duplicate_selected(self) -> bool:
        """Insert and select a copy after the selected row."""
        row = self._selected_row()
        if row < 0 or not self._can_edit():
            return False
        self._edit(duplicate_segment(self._segments, row), select=row + 1)
        return True

    def remove_selected(self) -> None:
        """Drop the selected segment."""
        row = self._selected_row()
        if row < 0 or not self._can_edit():
            return
        segments = remove_segment(self._segments, row)
        self._edit(segments, select=min(row, len(segments) - 1))

    def move_selected(self, delta: int) -> None:
        """Move the selected segment ``delta`` places in the output order."""
        row = self._selected_row()
        if row < 0 or not self._can_edit():
            return
        segments, target = move_segment(self._segments, row, delta)
        if target != row:
            self._edit(segments, select=target)

    def reset_segments(self) -> None:
        """Go back to one segment holding the whole video."""
        if not self._can_edit():
            return
        self._in_ms = self._out_ms = None
        self._edit(whole_video(self._duration_ms()), select=0, pristine=True)

    def _cut_state(self) -> CutListState:
        return CutListState(self._segments, self._pristine, self._selected_row())

    def _edit(self, segments: tuple[Segment, ...], *, select: int, pristine: bool = False) -> None:
        if segments != self._segments or pristine != self._pristine:
            self._history.record(self._cut_state())
        self._apply_cut_state(CutListState(segments, pristine, select))

    def undo(self) -> bool:
        """Ctrl+Z: bring back the cut list before the last edit."""
        if not self._can_edit():
            return False
        state = self._history.undo(self._cut_state())
        return self._apply_cut_state(state)

    def redo(self) -> bool:
        """Ctrl+Y / Ctrl+Shift+Z: re-apply the edit undone last."""
        if not self._can_edit():
            return False
        state = self._history.redo(self._cut_state())
        return self._apply_cut_state(state)

    def _apply_cut_state(self, state: CutListState | None) -> bool:
        if state is None:
            return False
        self._segments, self._pristine = state.segments, state.pristine
        if self.save_pending_cuts() is not None:
            self._show_source_changed()
        self._refresh(select=state.selected)
        return True

    def step(self, delta_ms: int) -> None:
        """Move the playhead ``delta_ms`` (negative goes back)."""
        if self._source:
            self._player.pause()
            self._player.seek(self._player.position_ms() + int(delta_ms))

    def _selected_row(self) -> int:
        selected = self._segment_list.selectedIndexes()
        return selected[0].row() if selected else -1

    def _on_segment_selected(self) -> None:
        row = self._selected_row()
        if 0 <= row < len(self._segments):
            self._player.seek(self._segments[row].start_ms)
        self._refresh_segment_buttons()
        self._refresh_timeline()

    def _on_settings_changed(self, settings: VideoExportSettings) -> None:
        self._settings = settings
        user_setting_dict[SETTINGS_KEY] = self._settings_panel.preferences().to_dict()
        schedule_save()
        self._refresh_lengths()

    # ------------------------------------------------------------------
    # Snapshot and export
    # ------------------------------------------------------------------
    def save_snapshot(self) -> str | None:
        """Synchronously save the frame on screen as a PNG beside the source and return its path."""
        return self._save_frame(background=False)

    def _save_frame(self, *, background: bool) -> str | None:
        if background and (self._snapshot_job is not None or self.export_running):
            return None
        frame = self._player.current_frame()
        if not self._source or frame is None:
            self._set_status(_tr("video_edit_no_frame", "Play or seek the video first."))
            return None
        source, position = Path(self._source), self._player.position_ms()
        if background:
            self._snapshot_job = SnapshotJob(frame, source, position)
            self._snapshot_button.setEnabled(False)
            self._status.begin_frame_save(_tr("video_edit_saving_frame", "Saving frame…"))
            self._snapshot_job.start_for(self, self._snapshot_finished)
            return None
        return self._report_snapshot(*save_frame(frame, source, position))

    def _snapshot_finished(self, job: SnapshotJob) -> None:
        if job is not self._snapshot_job:
            return
        self._snapshot_job = None
        saved, target = job.result
        current = self._status.saving_frame
        if current:
            self._report_snapshot(saved, target)
        else:
            self._refresh_output_buttons()
        if not current or not self._status.isVisible():
            template = _tr(*(_SAVED if saved else _SAVE_FAILED))
            announce_output(self.window(), target, template,
                            reveal_label=_tr(*_SHOW_IN_FOLDER) if saved else None)

    def _report_snapshot(self, saved: bool, target: str) -> str | None:
        if saved:
            self._show_saved(target)
        else:
            self._status.set_path(_tr(*_SAVE_FAILED), target)
        self._refresh_output_buttons()
        return target if saved else None

    def _reset_output(self) -> None:
        self._last_output = None
        self._progress.setValue(0)

    def _show_saved(self, path: str) -> None:
        self._last_output = path
        self._status.set_path(_tr(*_SAVED), path)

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

    def preview_edit(self) -> bool:
        """Play the current cuts and effects without changing the source playhead or exporting."""
        if not self._can_edit() or not self._segments or self._preview_dialog is not None:
            return False
        probe = self._check_exportable(preview=True)
        if probe is None:
            return False
        from Imervue.video_edit.preview_dialog import EditPreviewDialog
        self._player.pause()
        dialog = EditPreviewDialog(self._source, self._segments, self._settings, probe, self)
        self._preview_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._preview_dialog = None
            if isValid(dialog):
                dialog.deleteLater()
        return True

    def _check_exportable(self, *, preview: bool = False) -> ProbeResult | None:
        if self._source is None or self._probe is None:
            self._set_status(_tr("video_edit_not_ready", "Open a video first."))
            return None
        if not source_matches(self._source, self._probe.source_state):
            self._show_source_changed()
            return None
        try:
            check_exportable(self._segments, self._settings, self._probe)
        except VideoEditError as exc:
            text = (_tr("video_edit_preview_error", "Can't preview this edit. {error}") if preview
                    else _tr("video_edit_cannot_export", "Can't export: {error}"))
            self._set_status(text.format(error=exc))
            return None
        return self._probe

    def export_to(self, output: str) -> bool:
        """Start exporting to ``output`` in the background; return whether it started."""
        expected, error = export_destination(output)
        if error:
            self._show_export_error(error)
            return False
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
        worker = ExportWorker(self._source, output, self._segments, self._settings, probe,
                              expected=expected)
        worker.progress.connect(self._on_export_progress)
        worker.done.connect(self._export_finished)
        self._export_worker = worker
        from Imervue.gui.background_jobs import job_registry
        job_registry().add(worker, _tr("video_edit_job_title", "Export video: {name}")
                           .format(name=Path(output).name))
        self._reset_output()
        self._set_status(_tr("video_edit_exporting", "Exporting…"))
        self._refresh()
        worker.start()
        return True

    def cancel_export(self) -> None:
        """Stop the running export; nothing is written."""
        if self._export_worker is not None:
            self._export_worker.abort()

    def _on_export_progress(self, percent: int) -> None:
        if self._export_worker is not None and self.sender() is self._export_worker:
            self._progress.setValue(percent)
            self.export_progress.emit(percent)

    def _export_finished(self, ok: bool, message: str) -> None:
        worker = self._export_worker
        if worker is None or self.sender() is not worker:
            return
        self._export_worker = None
        worker.release(self, cancel=False)
        self._on_exported(ok, message)

    def _on_exported(self, ok: bool, message: str) -> None:
        self._progress.setValue(100 if ok else 0)
        self.export_progress.emit(-1)
        if ok:
            self._show_saved(message)
            announce_output(self.window(), message,
                            _tr("video_edit_export_done", "Video exported: {name}"),
                            reveal_label=_tr(*_SHOW_IN_FOLDER))
        else:
            self._show_export_error(message)
        self._refresh()

    def _show_source_changed(self) -> None:
        self._set_status(_tr(*_SOURCE_CHANGED))

    def _show_export_error(self, message: str) -> None:
        if message == CANCELLED:
            self._set_status(_tr("video_edit_cancelled", "Export cancelled."))
        elif message == SOURCE_CHANGED:
            self._show_source_changed()
        elif message == TARGET_CHANGED:
            self._set_status(_tr(
                "video_edit_target_changed",
                "The destination changed during export. Choose another name or try again."))
        elif message == TARGET_LOCKED:
            self._set_status(_tr(
                "video_edit_target_locked",
                "Can't replace the target: it is open in another program. "
                "Close it there, or export under another name."))
        elif is_empty_output(message):
            self._set_status(_tr(
                "video_edit_empty_output",
                "Part of the selection has no media. Extend the segment or change its start."))
            self._status.setToolTip(message)
        else:
            self._set_status(_tr("video_edit_export_failed", "Export failed: {error}")
                             .format(error=message))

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
        """Stop playback and detach from a pending frame save without a GUI wait."""
        self._snapshot_job = None
        if self._preview_dialog is not None and isValid(self._preview_dialog):
            self._preview_dialog.reject()
        workers = self._export_worker, self._probe_worker
        self._export_worker = self._probe_worker = None
        for worker in workers:
            if worker is not None:
                worker.release(self, cancel=True)
        self.save_pending_cuts()
        self._player.shutdown()

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def _set_status(self, text: str) -> None:
        self._status.setText(text)

    def save_pending_cuts(self) -> str | None:
        """Retry a pending edit or reset and return the video path if it remains unsaved."""
        segments = () if self._pristine else self._segments
        if segments == self._kept_segments or self._source is None or self._probe is None:
            return None
        from Imervue.video_edit.cut_lists import remember_cut_list
        if not remember_cut_list(self._source, segments, expected=self._probe.source_state):
            return self._source
        self._kept_segments = segments
        if self._status.text() == _tr(*_SOURCE_CHANGED):
            self._set_status("")
        return None

    def _refresh(self, *, select: int | None = None) -> None:
        loaded = self._source is not None
        editable = self._can_edit()
        if self._placeholder.isHidden() != loaded:
            self._placeholder.setVisible(not loaded)
            # Black around a video, the theme's canvas behind the card.
            self._preview.setStyleSheet(
                "QFrame#videoEditPreview { background: black; }" if loaded else "")
        for widget in (self._in_button, self._out_button, self._add_button, self._reset_button):
            widget.setEnabled(editable)
        self._split_button.setEnabled(editable and bool(self._segments))
        self._refresh_output_buttons()
        self._open_button.setEnabled(not self.export_running)
        self._use_viewer_button.setEnabled(not self.export_running)
        self._export_button.setEnabled(editable and bool(self._segments))
        self._preview_button.setEnabled(editable and bool(self._segments))
        self._settings_panel.setEnabled(not self.export_running)
        self._cancel_button.setVisible(self.export_running)
        self._progress.setVisible(self.export_running or self._progress.value() > 0)
        self._refresh_segment_list(select)
        self._refresh_segment_buttons()
        self._refresh_marks()
        self._refresh_lengths()
        self._refresh_timeline()

    def _refresh_output_buttons(self) -> None:
        self._snapshot_button.setEnabled(
            self._source is not None and not self.export_running and self._snapshot_job is None)
        self._reveal_button.setVisible(self._last_output is not None and not self.export_running)

    def _refresh_segment_buttons(self) -> None:
        row = self._selected_row()
        active = self._can_edit() and 0 <= row < len(self._segments)
        for button in (self._trim_button, self._duplicate_button, self._remove_button):
            button.setEnabled(active)
        self._up_button.setEnabled(active and row > 0)
        self._down_button.setEnabled(active and row < len(self._segments) - 1)

    def _refresh_segment_list(self, select: int | None) -> None:
        listing = self._segment_list
        if select is None:
            select = self._selected_row() if listing.count() else 0
        with QSignalBlocker(listing):
            listing.clear()
            for index, segment in enumerate(self._segments):
                listing.addItem(segment_label(index, segment))
            rows = max(_MIN_SEGMENT_ROWS, min(_MAX_SEGMENT_ROWS, len(self._segments)))
            row_height = max(listing.sizeHintForRow(0), listing.fontMetrics().height())
            listing.setFixedHeight(rows * row_height + 2 * listing.frameWidth())
            if self._segments and select >= 0:
                listing.setCurrentRow(min(select, len(self._segments) - 1))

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
        row = self._selected_row()
        self._timeline.set_state(
            duration_ms=self._duration_ms(), segments=self._segments,
            selected=row if row >= 0 else None, in_ms=self._in_ms, out_ms=self._out_ms)

