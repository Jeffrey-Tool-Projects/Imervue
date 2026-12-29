"""Background DeepZoom loader: decode one image off the UI thread and build its pyramid.

Split out of :mod:`image_loader`, which re-exports :class:`LoadDeepZoomWorker`.
The decode goes through ``image_loader.load_image_file`` looked up at call time,
so a replacement installed on the loader reaches the worker.
"""
from __future__ import annotations

import logging
import os
from threading import Event

from PySide6.QtCore import QRunnable, Signal, QObject

from Imervue.gpu_image_view.tile_loader_offline import FileSignature, file_signature
from Imervue.image.file_stat import reconcile_file_stats
from Imervue.image.pyramid import DeepZoomImage
from Imervue.image.recipe_file_identity import RecipeSourceChangedError

logger = logging.getLogger("Imervue.image_loader")


# ================================================================
# DeepZoom 非同步載入 Worker
# ================================================================

class _DeepZoomWorkerSignals(QObject):
    finished = Signal(object, str)  # (DeepZoomImage, path)
    error = Signal(str, str)  # (path, message)
    completed = Signal(object, object, str)  # worker, result-or-None, error; always emitted


class LoadDeepZoomWorker(QRunnable):
    """在背景執行緒載入全解析度圖片並建立金字塔，避免凍結 UI"""

    def __init__(self, path: str, recipe=None, preview: bool = False, *,
                 memory_budget=None, load_stored_recipe: bool = False):
        super().__init__()
        self.path = path
        self.recipe = recipe
        self.recipe_identity = ""
        self._load_stored_recipe = load_stored_recipe
        self.preview = preview
        self.signals = _DeepZoomWorkerSignals()
        self._abort = False
        self.memory_budget = memory_budget
        self.source_signature: FileSignature | None = None
        self.completed = Event()

    def abort(self):
        self._abort = True

    def run(self):
        result, message = None, ""
        try:
            if not self._prepare_decode():
                return
            from Imervue.gpu_image_view.images import image_loader  # the patchable decode entry
            img_data = image_loader.load_image_file(
                self.path,
                thumbnail=self.preview,
                recipe=self.recipe,
            )
            if self._abort:
                return
            dzi = DeepZoomImage(img_data, source_signature=self.source_signature,
                                recipe_identity=self.recipe_identity)
            del img_data  # 釋放原始圖片記憶體，金字塔已持有降採樣副本
            if not self._abort and self._reserve_result(dzi):
                result = dzi
            if result is not None and self.memory_budget is None:
                self.signals.finished.emit(dzi, self.path)
        except Exception as e:
            logger.exception(f"DeepZoom load failed: {self.path} - {e}")
            message = str(e)
            if not self._abort:
                self.signals.error.emit(self.path, message)
        finally:
            self.completed.set()
            if self._abort:
                result = None
            if result is None and self.memory_budget is not None:
                self.memory_budget.release(self)
            self.signals.completed.emit(self, result, message)

    def _prepare_decode(self) -> bool:
        for _ in range(2):
            if self._abort:
                return False
            observed = None
            if self._load_stored_recipe:
                from Imervue.image.recipe_store import recipe_for_worker, recipe_store
                try:
                    self.recipe, observed = recipe_for_worker(recipe_store, self)
                except RecipeSourceChangedError:
                    continue
            if self._abort or not self._reserve_decode() or self._abort:
                return False
            try:
                current = os.stat(self.path)
            except OSError:
                current = None
            if self._abort:
                return False
            if self._load_stored_recipe:
                matches, current = reconcile_file_stats(observed, current)
                if not matches:
                    continue
            if current is not None:
                self.source_signature = file_signature(self.path, current)
            return not self._abort
        raise OSError("Photo keeps changing while loading")

    def _reserve_decode(self) -> bool:
        """Read headers off the UI thread and skip speculation when its quota is full."""
        if self.memory_budget is None:
            return True
        from Imervue.gpu_image_view.ram_budget import decode_reservation
        return self.memory_budget.reserve(self, decode_reservation(self.path, self.recipe))

    def _reserve_result(self, result: DeepZoomImage) -> bool:
        """Keep queued result pixels accounted until their UI receiver releases the ticket."""
        if self.memory_budget is None:
            return True
        from Imervue.gpu_image_view.ram_budget import image_bytes
        return self.memory_budget.reserve(self, image_bytes(result))
