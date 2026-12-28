"""The Video Edit timeline: the whole source, its kept segments, In / Out marks, the playhead.

Clicking or dragging on it moves the playhead (``seek_requested``). The pixel
arithmetic is :func:`Imervue.video_edit.project.ms_to_x` / ``x_to_ms``.
"""
from __future__ import annotations

from math import ceil

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QHelpEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from Imervue.video_edit.project import Segment, format_time_ms, ms_to_x, x_to_ms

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
        self._segment_layer: QPixmap | None = None
        self._layer_key: tuple[QSize, float, QFont] | None = None
        self._selected: int | None = None
        self._in_ms: int | None = None
        self._out_ms: int | None = None

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt API
        """A wide, short strip."""
        return QSize(400, _HEIGHT)

    def set_state(self, *, duration_ms: int, segments: tuple[Segment, ...],
                  selected: int | None, in_ms: int | None, out_ms: int | None) -> None:
        """Show this length, these segments (one selected) and these marks."""
        duration_ms = max(0, int(duration_ms))
        if self._duration_ms != duration_ms or self._segments != segments:
            self._segment_layer = None
        self._duration_ms = duration_ms
        self._segments = segments
        self._selected = selected
        self._in_ms = in_ms
        self._out_ms = out_ms
        self.update()

    def set_position(self, ms: int) -> None:
        """Move the painted playhead."""
        self._position_ms = max(0, int(ms))
        self.update()

    def position_ms(self) -> int:
        """Return the displayed playhead, including a pending seek to another preview window."""
        return self._position_ms

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def _x(self, ms: int) -> int:
        return ms_to_x(ms, self._duration_ms, self.width())

    def _segment_rect(self, segment: Segment) -> QRect:
        left = self._x(segment.start_ms)
        top = _TRACK_MARGIN + 4
        return QRect(left, top, max(2, self._x(segment.end_ms) - left), self.height() - 2 * top)

    def _selected_index(self) -> int | None:
        if self._selected is not None and 0 <= self._selected < len(self._segments):
            return self._selected
        return None

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt API
        """Track, In-Out range, segments, marks and playhead, back to front."""
        painter = QPainter(self)
        try:
            track = QRect(0, _TRACK_MARGIN, self.width(), self.height() - 2 * _TRACK_MARGIN)
            painter.fillRect(track, self.palette().mid())
            if self._duration_ms <= 0:
                return
            self._paint_in_out(painter)
            self._paint_segments(painter)
            self._paint_marks(painter)
        finally:
            painter.end()

    def _paint_in_out(self, painter: QPainter) -> None:
        if self._in_ms is None or self._out_ms is None:
            return
        left, right = sorted((self._x(self._in_ms), self._x(self._out_ms)))
        painter.fillRect(QRect(left, 0, max(1, right - left), self.height()), _IN_OUT_COLOUR)

    def _paint_segments(self, painter: QPainter) -> None:
        if not self._segments:
            return
        ratio = self.devicePixelRatioF()
        key = self.size(), ratio, self.font()
        if self._segment_layer is None or key != self._layer_key:
            layer = QPixmap(ceil(self.width() * ratio), ceil(self.height() * ratio))
            layer.setDevicePixelRatio(ratio)
            layer.fill(Qt.GlobalColor.transparent)
            with QPainter(layer) as background:
                background.setFont(self.font())
                for index in range(len(self._segments)):
                    self._paint_segment(background, index, selected=False)
            self._segment_layer = layer
            self._layer_key = key
        painter.drawPixmap(0, 0, self._segment_layer)
        # The opaque selection covers its normal rendering, even when ranges overlap.
        selected = self._selected_index()
        if selected is not None:
            self._paint_segment(painter, selected, selected=True)

    def _paint_segment(self, painter: QPainter, index: int, *, selected: bool) -> None:
        rect = self._segment_rect(self._segments[index])
        colour = _SEGMENT_COLOURS[index % len(_SEGMENT_COLOURS)]
        if selected:
            colour = QColor(colour)
            colour.setAlpha(255)
        painter.fillRect(rect, colour)
        interior = rect.adjusted(2, 2, -2, -2)
        if not interior.isValid():
            if selected:
                painter.fillRect(rect, self.palette().text())
            return
        if selected:
            painter.setPen(QPen(self.palette().text(), 2))
            painter.drawRect(rect.adjusted(1, 1, -1, -1))
        label = str(index + 1)
        align = Qt.AlignmentFlag.AlignCenter
        if interior.contains(painter.boundingRect(interior, align, label)):
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(interior, align, label)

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
    def _segment_at(self, pos: QPoint) -> int | None:
        if self._duration_ms <= 0:
            return None
        selected = self._selected_index()
        if selected is not None and self._segment_rect(self._segments[selected]).contains(pos):
            return selected
        for index in reversed(range(len(self._segments))):
            if self._segment_rect(self._segments[index]).contains(pos):
                return index
        return None

    def event(self, event: QEvent) -> bool:
        """Show the topmost range's number and times, keeping the normal hint elsewhere."""
        if event.type() == QEvent.Type.ToolTip and isinstance(event, QHelpEvent):
            index = self._segment_at(event.pos())
            if index is not None:
                clip = self._segments[index]
                times = f"{format_time_ms(clip.start_ms)} – {format_time_ms(clip.end_ms)}"
                QToolTip.showText(event.globalPos(), f"{index + 1}    {times}", self,
                                  self._segment_rect(clip))
                return True
            if self.toolTip():
                QToolTip.showText(event.globalPos(), self.toolTip(), self)
                return True
        return super().event(event)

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
