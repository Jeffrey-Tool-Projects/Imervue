import logging
import os
from pathlib import Path

from PySide6.QtCore import QRunnable, Signal, QObject
import numpy as np
from PIL import Image

from Imervue.gpu_image_view.tile_loader_offline import file_signature
from Imervue.image.file_stat import reconcile_file_stats
from Imervue.image.recipe import Recipe
from Imervue.image.recipe_file_identity import RecipeSourceChangedError
from Imervue.image.recipe_store import recipe_for_worker, recipe_store
from Imervue.image.thumbnail_disk_cache import thumbnail_disk_cache
from Imervue.system.best_effort import best_effort

logger = logging.getLogger("Imervue.thumbnail_worker")


class WorkerSignals(QObject):
    finished = Signal(object, str, int)  # img_data, path, generation
    error = Signal(str, str, int)  # path, message, generation


class LoadThumbnailWorker(QRunnable):

    def __init__(self, path, size=None, generation=0):
        super().__init__()
        self.path = path
        self.size = size      # None means use the original image size
        self.generation = generation
        self.recipe_identity = ""
        self.signals = WorkerSignals()
        self._tile_delivery = None
        self._abort = False

    def abort(self):
        self._abort = True

    def run(self):
        try:
            source = self._prepare_decode()
            if source is None:
                return
            recipe, r_hash, source_stat = source
            img_data = None
            if self.size is not None:
                img_data = thumbnail_disk_cache.get(
                    self.path, self.size, r_hash, source_stat=source_stat)
            cache_fresh = self.size is not None and img_data is None
            if img_data is None:
                img_data = self._bake_fresh(recipe)
                if img_data is None:
                    return
            if not self._abort:
                if source_stat is not None:
                    self._record_signature(source_stat)
                self.signals.finished.emit(img_data, self.path, self.generation)
        except Exception as e:
            logger.exception(f"Thumbnail load failed: {self.path} - {e}")
            if not self._abort:
                self.signals.error.emit(self.path, str(e), self.generation)
            return

        # Even a decode cancelled mid-flight warms the disk cache. Keep the
        # encode in this pool slot so slow storage bounds the number of writes.
        if cache_fresh:
            with best_effort("cache the decoded thumbnail", logger):
                thumbnail_disk_cache.put(
                    self.path, self.size, img_data, r_hash, source_stat=source_stat)

    def _prepare_decode(self) -> tuple[Recipe | None, str, os.stat_result | None] | None:
        for _ in range(2):
            if self._abort:
                return None
            try:
                recipe, observed = recipe_for_worker(recipe_store, self)
            except RecipeSourceChangedError:
                continue
            if self._abort:
                return None
            r_hash = recipe.recipe_hash() if recipe is not None else ""
            try:
                current = self._source_stat()
            except OSError:
                if observed is None:
                    raise
                continue
            if self._abort:
                return None
            matches, source_stat = reconcile_file_stats(observed, current)
            if matches:
                return recipe, r_hash, source_stat
        raise OSError("Photo keeps changing while loading")

    def _source_stat(self) -> os.stat_result | None:
        try:
            return Path(self.path).stat()
        except OSError:
            # The cache needs a file version. An original-size decoder can
            # supply pixels without a filesystem entry or report its own error.
            if self.size is not None:
                raise
            return None

    def _record_signature(self, source_stat: os.stat_result) -> None:
        from Imervue.gpu_image_view.tile_loader_offline import note_landed_signature
        if self._tile_delivery is None:
            # Standalone callers collect the signature by path.
            note_landed_signature(self.path, source_stat)
        else:
            # Other windows and superseded jobs can decode the same path.
            self.source_signature = file_signature(self.path, source_stat)

    def _bake_fresh(self, recipe):
        img_data = self._load_by_extension(orient=recipe is None or recipe.base_is_oriented())
        if self._abort and self.size is None:
            return None
        img_data = self._ensure_rgba(img_data)
        return self._apply_recipe(img_data, recipe)

    def _load_by_extension(self, *, orient: bool = True):
        from Imervue.image.formats import RAW_EXTENSIONS
        from Imervue.image.heif_support import ensure_heif_opener, is_heif_path
        from Imervue.image.jxl_support import ensure_jxl_opener, is_jxl_path
        from Imervue.image.video_frames import is_video_path
        ext = Path(self.path).suffix.lower()
        if ext in RAW_EXTENSIONS:
            return self._load_raw()
        if ext == ".svg":
            return self._load_svg()
        if is_video_path(self.path):
            return self._load_video()
        if is_heif_path(self.path):
            ensure_heif_opener()
        elif is_jxl_path(self.path):
            ensure_jxl_opener()
        return self._load_standard(orient=orient)

    def _load_video(self) -> np.ndarray:
        """Decode a video poster frame, downscaled for thumbnails."""
        from Imervue.image.video_frames import poster_frame
        img_data = poster_frame(self.path)
        if self.size is not None:
            img_pil = Image.fromarray(img_data)
            img_pil.thumbnail((self.size, self.size), Image.Resampling.LANCZOS)
            img_data = np.array(img_pil)
        return img_data

    @staticmethod
    def _ensure_rgba(img_data: np.ndarray) -> np.ndarray:
        if img_data.ndim == 2:
            img_data = np.stack([img_data, img_data, img_data], axis=2)
        if img_data.shape[2] == 3:
            alpha = np.full((*img_data.shape[:2], 1), 255, dtype=np.uint8)
            img_data = np.concatenate([img_data, alpha], axis=2)
        return img_data

    def _apply_recipe(self, img_data, recipe):
        if recipe is None or recipe.is_identity():
            return img_data
        try:
            return recipe.apply(img_data)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Recipe apply failed for thumbnail {self.path}: {e}")
            return img_data

    def _load_standard(self, *, orient: bool = True) -> np.ndarray:
        """A raster decoded exactly as the viewer decodes it, scaled down to the tile size.

        Upright by EXIF, sRGB from an embedded profile, 16-bit and float grey
        scaled to 8 bits, and a picture past Pillow's default size waiting for
        the one giant-decode slot (``image_loader``).
        """
        from Imervue.gpu_image_view.images.image_loader import _load_raster, _load_raster_thumbnail
        if self.size is None:
            return _load_raster(self.path, orient=orient)
        return _load_raster_thumbnail(self.path, self.size, orient=orient)

    def _load_svg(self) -> np.ndarray:
        """載入 SVG 圖片"""
        from Imervue.gpu_image_view.images.image_loader import _load_svg
        return _load_svg(self.path, thumbnail=(self.size is not None))

    def _load_raw(self) -> np.ndarray:
        """Decode a camera RAW's embedded preview, upright; a half-size develop without one."""
        # Imported here so the viewer's startup does not pay for rawpy.
        from Imervue.image.raw_loader import develop_raw
        img_data = develop_raw(self.path, thumbnail=True)

        # 自動限制最大尺寸（避免爆 VRAM）
        if self.size is None:
            MAX_DIM = 2048
            h, w = img_data.shape[:2]
            if max(w, h) > MAX_DIM:
                scale = MAX_DIM / max(w, h)
                img_pil = Image.fromarray(img_data)
                img_pil.thumbnail((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
                img_data = np.array(img_pil)
        else:
            # 使用 thumbnail 保持比例並降低記憶體
            img_pil = Image.fromarray(img_data).convert("RGBA")
            img_pil.thumbnail((self.size, self.size), Image.Resampling.LANCZOS)
            img_data = np.array(img_pil)

        return img_data
