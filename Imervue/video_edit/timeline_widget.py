"""The Video Edit timeline: the whole source, its kept segments, In / Out marks, the playhead.

Clicking or dragging on it moves the playhead (``seek_requested``). The pixel
arithmetic is :func:`Imervue.video_edit.project.ms_to_x` / ``x_to_ms``.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from Imervue.video_edit.project import Segment, ms_to_x, x_to_ms

_HEIGHT = 56
_TRACK_MARGIN = 10
_SEGMENT_COLOURS = (QColor(64, 150, 255, 200), QColor(48, 190, 160, 200))
_IN_OUT_COLOUR = QColor(255, 200, 40, 90)
_IN_COLOUR = QColor(80, 220, 120)
_OUT_COLOUR = QColor(240, 90, 80)


class TimelineWidget(QWidget):
    """Paints the timeline and turns clicks and drags into ``seek_requested(ms)``."""

    seek_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(False)
        self._duration_ms = 0
        self._position_ms = 0
        self._segments: tuple[Segment, ...] = ()
        self._selected: int | None = None
        self._in_ms: int | None = None
        self._out_ms: int | None = None

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt API
        """A wide, short strip."""
        return QSize(400, _HEIGHT)

    def set_state(self, *, duration_ms: int, segments: tuple[Segment, ...],
                  selected: int | None, in_ms: int | None, out_ms: int | None) -> None:
        """Show this length, these segments (one selected) and these marks."""
        self._duration_ms = max(0, int(duration_ms))
        self._segments = segments
        self._selected = selected
        self._in_ms = in_ms
        self._out_ms = out_ms
        self.update()

    def set_position(self, ms: int) -> None:
        """Move the painted playhead."""
        self._position_ms = max(0, int(ms))
        self.update()

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def _x(self, ms: int) -> int:
        return ms_to_x(ms, self._duration_ms, self.width())

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt API
        """Track, In-Out range, segments, marks and playhead, back to front."""
        painter = QPainter(self)
        try:
            track = QRect(0, _TRACK_MARGIN, self.width(), self.height() - 2 * _TRACK_MARGIN)
            painter.fillRect(track, self.palette().mid())
            if self._duration_ms <= 0:
                return
            self._paint_in_out(painter)
            self._paint_segments(painter, track)
            self._paint_marks(painter)
        finally:
            painter.end()

    def _paint_in_out(self, painter: QPainter) -> None:
        if self._in_ms is None or self._out_ms is None:
            return
        left, right = sorted((self._x(self._in_ms), self._x(self._out_ms)))
        painter.fillRect(QRect(left, 0, max(1, right - left), self.height()), _IN_OUT_COLOUR)

    def _paint_segments(self, painter: QPainter, track: QRect) -> None:
        for index, segment in enumerate(self._segments):
            if index != self._selected:
                self._paint_segment(painter, track, index, segment)
        if self._selected is not None and 0 <= self._selected < len(self._segments):
            self._paint_segment(painter, track, self._selected, self._segments[self._selected])

    def _paint_segment(self, painter: QPainter, track: QRect, index: int, segment: Segment) -> None:
        left = self._x(segment.start_ms)
        rect = QRect(left, track.top() + 4, max(2, self._x(segment.end_ms) - left),
                     track.height() - 8)
        colour = QColor(_SEGMENT_COLOURS[index % len(_SEGMENT_COLOURS)])
        if index == self._selected:
            colour.setAlpha(255)
        painter.fillRect(rect, colour)
        if index == self._selected:
            painter.setPen(QPen(self.palette().text(), 2))
            painter.drawRect(rect.adjusted(1, 1, -1, -1))
        painter.setPen(Qt.GlobalColor.white)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(index + 1))

    def _paint_marks(self, painter: QPainter) -> None:
        for ms, colour in ((self._in_ms, _IN_COLOUR), (self._out_ms, _OUT_COLOUR)):
            if ms is not None:
                painter.setPen(QPen(colour, 2))
                x = self._x(ms)
                painter.drawLine(x, 0, x, self.height())
        painter.setPen(QPen(self.palette().text(), 2))
        x = self._x(self._position_ms)
        painter.drawLine(x, 0, x, self.height())

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def _seek_to(self, x: float) -> None:
        if self._duration_ms > 0:
            self.seek_requested.emit(x_to_ms(x, self._duration_ms, self.width()))

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        """A left click moves the playhead there."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._seek_to(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        """Dragging with the left button scrubs."""
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._seek_to(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)
