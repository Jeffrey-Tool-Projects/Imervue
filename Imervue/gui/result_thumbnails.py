"""Thumbnails beside the photos a search lists, decoded off the GUI thread.

Library Search, Find Similar and Semantic Search listed bare paths, so a
result could only be judged by opening it. :class:`ResultThumbnails` gives a
``QListWidget`` an icon size and, after each fill, decodes a small preview of
every row's photo on the thread pool and sets it as the row's icon. A refill
drops the previews still on their way for the old rows.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QRunnable, QSize, QThreadPool, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QListWidget

from Imervue.system.ui_scale import scaled_px

logger = logging.getLogger("Imervue.result_thumbnails")

THUMB_PX = 56


def row_path(item, role: int) -> str | None:
    """The photo path a row carries in *role*, falling back to its text."""
    value = item.data(role)
    text = value if isinstance(value, str) and value else item.text()
    return text or None


class _Signals(QObject):
    done = Signal(int, int, object)          # generation, row, QImage or None


class _ThumbJob(QRunnable):
    """Decode one preview and report it, whatever happens."""

    def __init__(self, generation: int, row: int, path: str, edge: int, signals: _Signals):
        super().__init__()
        self._args = (generation, row, path, edge)
        self._signals = signals

    def run(self) -> None:
        """Decode, then emit ``done``; an unexpected error is logged and reported as no preview."""
        generation, row, path, edge = self._args
        image = None
        try:
            from Imervue.gui.hover_preview import load_preview_image
            image = load_preview_image(path, max_edge=edge)
        except Exception:  # noqa: BLE001 - worker boundary: always report back
            logger.exception("Result thumbnail of %s failed", path)
        try:
            self._signals.done.emit(generation, row, image)
        except RuntimeError:
            logger.debug("Result thumbnail finished after its list was deleted")


class ResultThumbnails(QObject):
    """Owns the previews of one result list; call :meth:`fill` after each refill."""

    def __init__(self, list_widget: QListWidget, *, role: int = 256, edge: int = THUMB_PX):
        super().__init__(list_widget)
        self._list = list_widget
        self._role = role
        self._edge = scaled_px(edge)
        self._generation = 0
        self._signals = _Signals(self)
        self._signals.done.connect(self._on_done)
        list_widget.setIconSize(QSize(self._edge, self._edge))

    @property
    def generation(self) -> int:
        """Counts the fills; a preview from an older fill is ignored."""
        return self._generation

    def fill(self) -> int:
        """Queue a preview for every row now in the list; returns how many were queued."""
        self._generation += 1
        pool = QThreadPool.globalInstance()
        queued = 0
        for row in range(self._list.count()):
            path = row_path(self._list.item(row), self._role)
            if path:
                pool.start(_ThumbJob(self._generation, row, path, self._edge, self._signals))
                queued += 1
        return queued

    def _on_done(self, generation: int, row: int, image) -> None:
        if generation != self._generation or not isinstance(image, QImage) or image.isNull():
            return
        item = self._list.item(row)
        if item is not None:
            item.setIcon(QIcon(QPixmap.fromImage(image)))
