"""Video Edit status messages and output paths in the export panel."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFontMetrics, QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy

_STATUS_LINES = 4


def _fit_name(file: Path, template: str, metrics: QFontMetrics, width: int) -> str:
    if metrics.horizontalAdvance(file.name) <= width:
        return file.name
    room = width - metrics.horizontalAdvance(template.format(path=file.suffix))
    edges = file.stem[:2] + "…" + file.stem[-2:]
    if room <= metrics.horizontalAdvance(edges):
        # Let the translation wrap, reserving only text attached to the filename.
        field = next((word for word in template.split() if "{path}" in word), "{path}")
        room = width - metrics.horizontalAdvance(field.format(path=file.suffix))
    return metrics.elidedText(file.stem, Qt.TextElideMode.ElideMiddle, room) + file.suffix


class VideoStatusLabel(QLabel):
    """Keep output names readable and the full message available on hover."""

    def __init__(self) -> None:
        super().__init__()
        self._output: tuple[str, str] | None = None
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._fit()

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        self._output = None
        self.setMinimumHeight(0)
        self.setToolTip(text)
        self.setAccessibleName(text)
        super().setText(text)

    def set_path(self, template: str, path: str) -> None:
        """Fit the path inside its localized message, retaining the extension."""
        self.setText(template.format(path=path))
        self._output = template, path
        self._fit()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt override
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()

    def _fit(self) -> None:
        metrics = self.fontMetrics()
        # A multiline ffmpeg diagnostic must leave room for the settings above.
        self.setMaximumHeight(_STATUS_LINES * metrics.lineSpacing())
        if self._output is None:
            return
        template, path = self._output
        width = self.contentsRect().width() - 4
        message = template.format(path=path)
        if metrics.horizontalAdvance(message) > width:
            message = template.format(path=_fit_name(Path(path), template, metrics, width))
        super().setText(message)
        self.setMinimumHeight(min(self.heightForWidth(self.width()), self.maximumHeight()))
