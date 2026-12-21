"""A zoomable, pannable picture for the click-on-the-photo tools (Healing Brush, Clone Stamp).

Both dialogs showed the photo at a fixed 720-pixel preview, so a small spot
could not be hit precisely. :class:`ZoomCanvas` fits the picture to the
widget and lets the wheel zoom in around the cursor (up to
:data:`MAX_ZOOM` × the fitted size), the middle button or Space + drag pan,
and a double-click fit it again. Subclasses get clicks in image pixels
(:meth:`ZoomCanvas.image_press`) and draw their marks through
:meth:`ZoomCanvas.view_point` / :meth:`ZoomCanvas.view_length`.
:class:`ViewTransform` is the Qt-free arithmetic.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

MAX_ZOOM = 32.0
WHEEL_STEP = 1.25


@dataclass
class ViewTransform:
    """Where an image of ``image_size`` sits in a view of ``view_size``.

    ``zoom`` multiplies the fitted scale (1 = the whole picture fits) and
    ``centre`` is the image point at the middle of the view.
    """

    image_size: tuple[float, float]
    view_size: tuple[float, float]
    zoom: float = 1.0
    centre: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if self.centre is None:
            self.centre = (self.image_size[0] / 2.0, self.image_size[1] / 2.0)

    def fit_scale(self) -> float:
        iw, ih = max(1.0, self.image_size[0]), max(1.0, self.image_size[1])
        return min(self.view_size[0] / iw, self.view_size[1] / ih)

    def scale(self) -> float:
        """View pixels per image pixel."""
        return self.fit_scale() * self.zoom

    def to_view(self, x: float, y: float) -> tuple[float, float]:
        s = self.scale()
        return ((x - self.centre[0]) * s + self.view_size[0] / 2.0,
                (y - self.centre[1]) * s + self.view_size[1] / 2.0)

    def to_image(self, px: float, py: float) -> tuple[float, float]:
        s = self.scale() or 1.0
        return ((px - self.view_size[0] / 2.0) / s + self.centre[0],
                (py - self.view_size[1] / 2.0) / s + self.centre[1])

    def zoom_at(self, factor: float, px: float, py: float) -> None:
        """Zoom by *factor*, keeping the image point under ``(px, py)`` where it is."""
        anchor = self.to_image(px, py)
        self.zoom = max(1.0, min(MAX_ZOOM, self.zoom * factor))
        s = self.scale() or 1.0
        self.centre = (anchor[0] - (px - self.view_size[0] / 2.0) / s,
                       anchor[1] - (py - self.view_size[1] / 2.0) / s)
        self._clamp()

    def pan(self, dx: float, dy: float) -> None:
        """Move the picture by ``(dx, dy)`` view pixels."""
        s = self.scale() or 1.0
        self.centre = (self.centre[0] - dx / s, self.centre[1] - dy / s)
        self._clamp()

    def fit(self) -> None:
        self.zoom = 1.0
        self.centre = (self.image_size[0] / 2.0, self.image_size[1] / 2.0)

    def _clamp(self) -> None:
        """Keep the view's middle on the picture, so it can't be panned out of sight."""
        x = max(0.0, min(float(self.image_size[0]), self.centre[0]))
        y = max(0.0, min(float(self.image_size[1]), self.centre[1]))
        self.centre = (x, y)


class ZoomCanvas(QWidget):
    """The picture, fitted, zoomable and pannable; subclasses add the tool's clicks and marks."""

    def __init__(self, pixmap: QPixmap, image_size: tuple[int, int], parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self._image_size = (int(image_size[0]), int(image_size[1]))
        self._view = ViewTransform(self._image_size, (max(1, pixmap.width()),
                                                      max(1, pixmap.height())))
        self._pan_from: QPointF | None = None
        self._space_held = False
        self.setMinimumSize(320, 240)
        self.resize(pixmap.size())
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    # ---- for subclasses ---------------------------------------------------

    @property
    def view(self) -> ViewTransform:
        """The current placement, sized to the widget as it is now."""
        self._view.view_size = (max(1, self.width()), max(1, self.height()))
        return self._view

    def view_point(self, x: float, y: float) -> QPointF:
        """Where image pixel ``(x, y)`` is drawn."""
        return QPointF(*self.view.to_view(x, y))

    def view_length(self, length: float) -> float:
        """How long *length* image pixels are on screen."""
        return float(length) * self.view.scale()

    def image_press(self, x: int, y: int, event) -> None:
        """A click on image pixel ``(x, y)`` (not a pan); subclasses act on it."""

    def paint_overlay(self, painter: QPainter) -> None:
        """Draw the tool's marks over the picture."""

    # ---- Qt events --------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        _ = event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        top_left = self.view_point(0, 0)
        bottom_right = self.view_point(*self._image_size)
        painter.drawPixmap(QRectF(top_left, bottom_right), self._pixmap,
                           QRectF(self._pixmap.rect()))
        self.paint_overlay(painter)
        painter.end()

    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt override
        steps = event.angleDelta().y() / 120.0
        if steps:
            pos = event.position()
            self.view.zoom_at(WHEEL_STEP ** steps, pos.x(), pos.y())
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.MouseButton.MiddleButton or self._space_held:
            self._pan_from = event.position()
            return
        x, y = self.view.to_image(event.position().x(), event.position().y())
        self.image_press(int(x), int(y), event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self._pan_from is not None:
            delta = event.position() - self._pan_from
            self._pan_from = event.position()
            self.view.pan(delta.x(), delta.y())
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        _ = event
        self._pan_from = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt override
        _ = event
        self._view.fit()
        self.update()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_held = True
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_held = False
            self._pan_from = None
            return
        super().keyReleaseEvent(event)
