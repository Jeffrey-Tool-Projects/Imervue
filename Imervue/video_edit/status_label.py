"""Video Edit status messages, output paths and notifications across tabs."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFontMetrics, QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

_STATUS_LINES = 4


def announce_output(window: QWidget, path: str, template: str, *, reveal_label: str | None) -> None:
    """Notify across tabs, binding a successful save's action to its exact file."""
    toast = getattr(window, "toast", None)
    if toast is None:
        return
    name = Path(path).name
    message = template.format(path=name, name=name)
    if reveal_label is None:
        toast.error(message)
    else:
        from Imervue.system.file_manager import reveal_or_warn
        toast.success(message, action=(reveal_label, lambda: reveal_or_warn(path)))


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
        self._saving_frame = False
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._fit()

    def begin_frame_save(self, text: str) -> None:
        """Let the frame result replace only this message, regardless of language."""
        self.setText(text)
        self._saving_frame = True

    @property
    def saving_frame(self) -> bool:
        """Whether the frame's progress message still owns the status line."""
        return self._saving_frame

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        self._saving_frame = False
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
