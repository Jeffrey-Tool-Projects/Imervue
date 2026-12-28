"""Play a temporary, low-resolution render on the timeline of the finished edit."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from Imervue.gpu_image_view.video_player import VideoPlayerOverlay
from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.system.best_effort import best_effort
from Imervue.system.ui_scale import scaled_px
from Imervue.video_edit.ffmpeg_command import ProbeResult
from Imervue.video_edit.preview_plan import PreviewPlan, output_timeline, preview_plan
from Imervue.video_edit.project import Segment, VideoExportSettings, format_time_ms
from Imervue.video_edit.shortcuts import install_time_action
from Imervue.video_edit.time_dialog import ask_time
from Imervue.video_edit.timeline_widget import TimelineWidget
from Imervue.video_edit.workers import SOURCE_CHANGED, ExportWorker, is_empty_output

_CUT_LEAD_MS = 2000
_END_LEAD_MS = 5000
_SCRUB_DELAY_MS = 150
_JOINS_PER_MENU = 10


def _tr(key: str, fallback: str) -> str:
    return language_wrapper.language_word_dict.get(key, fallback)


def _jump_rows(menu: QMenu, height: int) -> int:
    """Count single-column rows using the styled Start action and the screen's work area."""
    menu.ensurePolished()
    first = menu.actionGeometry(menu.actions()[0])
    frame = menu.style().pixelMetric(QStyle.PixelMetric.PM_MenuDesktopFrameWidth, None, menu)
    room = height - 2 * (first.top() + frame)
    # Keep Start, at least one range and End reachable even on a very short screen.
    return max(3, min(_JOINS_PER_MENU + 2, room // max(1, first.height())))


@dataclass(frozen=True)
class _Request:
    plan: PreviewPlan
    position_ms: int
    autoplay: bool


class _PreviewWorker(ExportWorker):
    """Keep the temporary file alive until the encoder has released it."""

    def __init__(self, source: str, folder: TemporaryDirectory, plan: PreviewPlan,
                 probe: ProbeResult) -> None:
        path = Path(folder.name) / ("preview" + plan.settings.extension)
        super().__init__(source, str(path), plan.segments, plan.settings, probe, preview=True)
        self._folder = folder

    def stop(self) -> None:
        """Clean up on the retirement thread. Final app exit may skip dialog.finished."""
        self.abort()
        self.wait()
        with best_effort("remove the cancelled edit preview"):
            self._folder.cleanup()


class EditPreviewDialog(WorkerHostMixin, QDialog):
    """Preview the edit in output order without changing the source player or saved settings."""

    def __init__(self, source: str, segments: tuple[Segment, ...], settings: VideoExportSettings,
                 probe: ProbeResult, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._source, self._segments = source, segments
        self._settings, self._probe = settings, probe
        self._request = _Request(preview_plan(segments, settings, at_ms=0), 0, True)
        self._intervals = output_timeline(segments, settings.speed)
        self._starts = tuple(part.start_ms for part in self._intervals)
        self._folder: TemporaryDirectory | None = None
        self._worker: _PreviewWorker | None = None
        self._pending: _Request | None = None
        self._scrub = QTimer(self)
        self._scrub.setSingleShot(True)
        self._scrub.setInterval(_SCRUB_DELAY_MS)
        self._scrub.timeout.connect(self._seek_outside)
        self._scrub_to = 0
        self.setWindowTitle(_tr("video_edit_preview_title", "Edit Preview"))
        self.resize(scaled_px(800), scaled_px(540))
        self._build()
        self.finished.connect(self._cleanup)
        self._start()

    @property
    def _plan(self) -> PreviewPlan:
        return self._request.plan

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        stage = QFrame()
        stage.setMinimumSize(scaled_px(420), scaled_px(200))
        stage_layout = QVBoxLayout(stage)
        stage_layout.addStretch()
        self._message = QLabel()
        self._message.setTextFormat(Qt.TextFormat.PlainText)
        self._message.setWordWrap(True)
        self._message.setMaximumHeight(6 * self._message.fontMetrics().lineSpacing())
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        stage_layout.addWidget(self._message)
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        stage_layout.addWidget(self._progress)
        stage_layout.addStretch()
        layout.addWidget(stage, 1)
        self._player = VideoPlayerOverlay(stage, remember_preferences=False, show_time=False)
        self._player.position_changed.connect(self._position)
        self._timeline = TimelineWidget()
        self._timeline.seek_requested.connect(self._seek)
        self._time_action = install_time_action(self, self._timeline, self.go_to_time)
        self._time_action.setEnabled(bool(self._source) and self._plan.total_ms > 0)
        self._timeline.setToolTip(_tr("video_edit_preview_seek", "Seek in the edited video"))
        layout.addWidget(self._timeline)
        self._time = QLabel()
        self._range = QLabel()
        times = QHBoxLayout()
        times.addWidget(self._time)
        times.addStretch()
        times.addWidget(self._range)
        layout.addLayout(times)
        layout.addLayout(self._build_footer())
        play = QShortcut(QKeySequence(Qt.Key.Key_Space), self, self._player.toggle_play)
        play.setAutoRepeat(False)

    def _build_footer(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._jump = QPushButton(_tr("video_edit_preview_jump", "Jump to"), self)
        menu = QMenu(self._jump)
        menu.addAction(_tr("video_edit_trim_start", "Start"), partial(self._navigate, 0))
        self._jump.setMenu(menu)
        self._jump_rows = 0
        self._refresh_jump_menu()
        menu.aboutToShow.connect(self._refresh_jump_menu)
        row.addWidget(self._jump)
        self._full = QPushButton(_tr("video_edit_preview_full", "Preview Full Edit"))
        self._full.clicked.connect(lambda: self._navigate(None))
        row.addWidget(self._full)
        row.addStretch()
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText(_tr("common_close", "Close"))
        close.rejected.connect(self.reject)
        row.addWidget(close)
        return row

    def _refresh_jump_menu(self) -> None:
        """Recheck the work area if the dialog moved screens or the font changed."""
        menu = self._jump.menu()
        rows = _jump_rows(menu, self._jump.screen().availableGeometry().height())
        if rows == self._jump_rows:
            return
        self._jump_rows = rows
        for action in menu.actions()[1:]:
            menu.removeAction(action)
            (action.menu() or action).deleteLater()
        self._add_joins(menu, 1, len(self._starts), rows - 2)
        menu.addAction(_tr("video_edit_trim_end", "End"),
                       partial(self._navigate, self._plan.total_ms, _END_LEAD_MS))

    def _add_joins(self, menu: QMenu, first: int, stop: int, limit: int) -> None:
        """Use decimal ranges when they fit, smaller groups on short screens."""
        nested = min(_JOINS_PER_MENU, self._jump_rows)
        base = _JOINS_PER_MENU if nested == _JOINS_PER_MENU else min(5, nested)
        stride = 1
        while stop - first > stride * limit:
            stride *= base
        for index in range(first, stop, stride):
            end = min(index + stride, stop)
            if end == index + 1:
                start = self._starts[index]
                title = f"{index} → {index + 1}    {format_time_ms(start)}"
                menu.addAction(title, partial(self._navigate, start, _CUT_LEAD_MS))
            else:
                group = menu.addMenu(f"{index}–{end - 1}")
                group.aboutToShow.connect(partial(self._add_joins, group, index, end, nested),
                                          Qt.ConnectionType.SingleShotConnection)

    def _start(self) -> None:
        self._player.stop()
        self._message.setText(_tr("video_edit_preview_loading", "Preparing preview…"))
        self._message.setToolTip("")
        self._progress.setValue(0)
        self._progress.show()
        self._show_range()
        self._show_time(self._request.position_ms)
        try:
            if self._folder is None:
                self._folder = TemporaryDirectory(prefix="imervue_preview_")
        except OSError as exc:
            self._fail(str(exc))
            return
        worker = _PreviewWorker(self._source, self._folder, self._plan, self._probe)
        worker.progress.connect(self._on_progress)
        worker.done.connect(self._rendered)
        self._worker = worker
        worker.start()

    def _on_progress(self, percent: int) -> None:
        if self._worker is not None and self.sender() is self._worker:
            self._progress.setValue(percent)

    def _rendered(self, ok: bool, message: str) -> None:
        worker = self._worker
        if worker is None or self.sender() is not worker:
            return
        if self._scrub.isActive():
            self._seek_outside()
        self._worker = None
        worker.release(self, cancel=False)
        if self._pending is not None:
            self._request, self._pending = self._pending, None
            self._start()
            return
        if not ok:
            self._fail(message)
            return
        self._progress.hide()
        self._message.setText("" if self._settings.has_video else
                              _tr("video_edit_format_m4a", "Audio only (M4A)"))
        self._player.open(message, autoplay=self._request.autoplay)
        if self._request.position_ms > self._plan.start_ms:
            self._player.seek(self._request.position_ms - self._plan.start_ms)

    def _fail(self, error: str) -> None:
        self._progress.hide()
        if error == SOURCE_CHANGED:
            message = _tr(
                "video_edit_source_changed",
                "The source video changed or is unavailable. "
                "Reopen it before previewing or exporting.")
            self._message.setText(message)
            self._message.setToolTip(message)
            return
        text = _tr("video_edit_preview_error", "Can't preview this edit. {error}")
        detail = error.strip()[-400:]
        if is_empty_output(error):
            detail = _tr(
                "video_edit_empty_output",
                "Part of the selection has no media. Extend the segment or change its start.")
        self._message.setText(text.format(error=detail))
        self._message.setToolTip(error)

    def _position(self, ms: int) -> None:
        if not self._scrub.isActive():
            self._show_time(min(self._plan.end_ms, self._plan.start_ms + ms))

    def _show_range(self) -> None:
        plan = self._plan
        self._full.setVisible(plan.is_partial)
        if plan.is_partial:
            text = _tr("video_edit_preview_range", "Preview {start} – {end}")
            self._range.setText(text.format(start=format_time_ms(plan.start_ms),
                                            end=format_time_ms(plan.end_ms)))
        else:
            self._range.setText(_tr("video_edit_preview_draft", "Draft quality")
                                if self._settings.has_video else "")

    def _show_time(self, ms: int) -> None:
        plan = self._plan
        self._time.setText(f"{format_time_ms(ms)} / {format_time_ms(plan.total_ms)}")
        self._timeline.set_state(duration_ms=plan.total_ms, segments=self._intervals,
                                 selected=bisect_right(self._starts, ms) - 1,
                                 in_ms=plan.start_ms if plan.is_partial else None,
                                 out_ms=plan.end_ms if plan.is_partial else None)
        self._timeline.set_position(ms)

    def go_to_time(self) -> bool:
        """Seek on the finished edit's clock, including positions outside this preview."""
        if not self._time_action.isEnabled():
            return False
        source, duration = self._source, self._plan.total_ms
        target = ask_time(self, self._timeline.position_ms(), duration)
        if (target is None or not self._time_action.isEnabled()
                or source != self._source or duration != self._plan.total_ms):
            return False
        self._seek(target)
        return True

    def _seek(self, ms: int) -> None:
        self._scrub.stop()
        ms = min(ms, self._plan.total_ms - 1)
        self._show_time(ms)
        if self._player.is_active and self._plan.start_ms <= ms < self._plan.end_ms:
            self._player.seek(ms - self._plan.start_ms)
            return
        self._scrub_to = ms
        self._scrub.start()

    def _seek_outside(self) -> None:
        playing = self._player.is_playing if self._player.is_active else self._request.autoplay
        self._navigate(self._scrub_to, autoplay=playing)

    def _navigate(self, at_ms: int | None, lead_ms: int = 0, *, autoplay: bool = True) -> None:
        self._scrub.stop()
        target = max(0, (at_ms or 0) - lead_ms)
        current = self._plan
        if self._player.is_active and at_ms is not None and target >= current.start_ms \
                and min(at_ms + _CUT_LEAD_MS, current.total_ms) <= current.end_ms:
            self._show_time(target)
            self._player.seek(target - current.start_ms)
            if autoplay and not self._player.is_playing:
                self._player.toggle_play()
            return
        plan = preview_plan(self._segments, self._settings, at_ms=at_ms)
        request = _Request(plan, target, autoplay)
        if self._worker is not None:
            if plan == current and self._pending is None:
                self._request = request
            else:
                self._pending = request
                self._worker.requestInterruption()
            return
        self._request = request
        self._start()

    def done(self, result: int) -> None:
        """Discard queued seeks before the worker host begins to close."""
        self._time_action.setEnabled(False)
        self._scrub.stop()
        self._pending = None
        super().done(result)

    def _cleanup(self) -> None:
        self._player.shutdown()
        if self._folder is not None:
            with best_effort("remove the edit preview"):
                self._folder.cleanup()
            self._folder = None
