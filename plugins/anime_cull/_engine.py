"""Two-stage anime culling engine: Layer-1 body-part YOLO + Layer-2 local VL.

No Qt imports — safe to call from worker threads and unit tests.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import threading
from pathlib import Path

from anime_cull._constants import (
    _BODY_MODEL_FILE,
    _BODY_MODEL_REPO,
    _BODY_MODEL_REVISION,
    FILE_ACTION_COPY,
    FILE_ACTION_MOVE,
    FILE_ACTION_NONE,
    IMAGE_EXTS,
)
from anime_cull._rules import (
    BodyDetection,
    CullRules,
    CullVerdict,
    evaluate_body_detections,
    is_tiny_subject_behind_cross_section,
)
from anime_cull._vl_client import VLConfig, inspect_image_vl
from anime_cull._wd14_tagger import evaluate_wd14_tags, predict_wd14_tags

logger = logging.getLogger("Imervue.plugin.anime_cull")

_cached_body_model = None
_cached_body_lock = threading.Lock()


def get_body_model():
    """Return the cached ``krau/anime-body-part-yolo26m`` YOLO detector."""
    global _cached_body_model
    with _cached_body_lock:
        if _cached_body_model is None:
            from huggingface_hub import hf_hub_download
            from ultralytics import YOLO
            model_path = hf_hub_download(
                repo_id=_BODY_MODEL_REPO,
                filename=_BODY_MODEL_FILE,
                revision=_BODY_MODEL_REVISION,
            )
            _cached_body_model = YOLO(model_path)
        return _cached_body_model


def scan_folder(folder: str, recursive: bool = False) -> list[str]:
    """Return a deterministic sorted list of image paths under *folder*."""
    result: list[str] = []
    if recursive:
        for root, _dirs, files in os.walk(folder):
            for name in files:
                if Path(name).suffix.lower() in IMAGE_EXTS:
                    result.append(os.path.join(root, name))
        result.sort(key=str.lower)
        return result
    try:
        for entry in os.scandir(folder):
            if entry.is_file() and Path(entry.name).suffix.lower() in IMAGE_EXTS:
                result.append(entry.path)
    except OSError:
        return []
    result.sort(key=lambda p: os.path.basename(p).lower())
    return result


def detect_body_parts(src: str, min_conf: float = 0.25) -> list[BodyDetection]:
    """Run Layer-1 body-part YOLO on *src* → list of :class:`BodyDetection`."""
    model = get_body_model()
    results = model(src, conf=min_conf, iou=0.45, verbose=False)
    detections: list[BodyDetection] = []
    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cls_id = int(box.cls[0])
            conf_arr = getattr(box, "conf", None)
            score = float(conf_arr[0]) if conf_arr is not None else 1.0
            detections.append(
                BodyDetection(
                    cls_id=cls_id,
                    score=score,
                    box=(int(x1), int(y1), int(x2), int(y2)),
                )
            )
    return detections


def _read_upright_size(src: str) -> tuple[int, int]:
    """Return ``(width, height)`` of *src* after EXIF orientation, or ``(0, 0)``."""
    try:
        from PIL import Image, ImageOps
        with Image.open(src) as opened:
            return ImageOps.exif_transpose(opened).size
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        logger.debug("Could not read image size for %s", src, exc_info=True)
        return (0, 0)


def evaluate_image(
    src: str,
    rules: CullRules,
    *,
    use_layer1: bool = True,
    use_wd14: bool = False,
    use_layer2: bool = False,
    vl_config: VLConfig | None = None,
    vl_client=None,
) -> CullVerdict:
    """Run the configured multi-stage cull pipeline on one image.

    Layer 1 (body-part YOLO) and WD14 (CPU ONNX Danbooru tagger) short-circuit
    on rejection so Layer 2 (local VL) only spends GPU time on images that pass
    the faster deterministic checks.
    """
    layer1_verdict: CullVerdict | None = None
    subject_tiny = False
    if use_layer1:
        floor = min(rules.det_conf, rules.limb_conf, rules.eye_conf)
        detections = detect_body_parts(src, min_conf=floor)
        layer1_verdict = evaluate_body_detections(detections, rules)
        if layer1_verdict.rejected:
            return layer1_verdict
        if use_layer2 and rules.require_intercourse_with_cross_section:
            subject_tiny = is_tiny_subject_behind_cross_section(
                detections, _read_upright_size(src), det_conf=rules.det_conf)

    if use_wd14:
        scores = predict_wd14_tags(src)
        person_count = layer1_verdict.person_count if layer1_verdict is not None else -1
        wd_verdict = evaluate_wd14_tags(scores, rules, person_count=person_count)
        if wd_verdict.rejected:
            return wd_verdict

    if use_layer2:
        cfg = vl_config or VLConfig()
        vl_verdict = inspect_image_vl(
            src,
            rules,
            cfg,
            client=vl_client,
            subject_tiny=subject_tiny,
        )
        if vl_verdict.rejected:
            return vl_verdict
        if layer1_verdict is not None:
            return layer1_verdict
        return vl_verdict

    if layer1_verdict is not None:
        return layer1_verdict
    return CullVerdict(rejected=False, reasons=(), person_count=-1, stage="pass")


def _unique_dest(src: str, reject_dir: str, scan_root: str | None) -> str:
    """Compute a non-clashing destination inside *reject_dir* mirroring
    subfolders relative to *scan_root*."""
    target_dir = reject_dir
    if scan_root:
        rel = os.path.relpath(os.path.dirname(src), scan_root)
        if rel != os.curdir and not rel.startswith(os.pardir):
            target_dir = os.path.join(reject_dir, rel)
    stem = Path(src).stem
    suffix = Path(src).suffix or ".png"
    dst = os.path.join(target_dir, f"{stem}{suffix}")
    counter = 1
    while os.path.exists(dst):
        dst = os.path.join(target_dir, f"{stem}_{counter}{suffix}")
        counter += 1
    return dst


def apply_reject_action(
    src: str,
    verdict: CullVerdict,
    *,
    mark_reject: bool = True,
    file_action: str = FILE_ACTION_NONE,
    reject_dir: str | None = None,
    scan_root: str | None = None,
) -> str | None:
    """Apply the configured non-destructive action when *verdict.rejected* is True.

    Returns the destination path if the file was copied/moved, else ``None``.
    """
    if not verdict.rejected:
        return None
    if mark_reject:
        try:
            from Imervue.library import image_index
            image_index.set_cull_state(src, image_index.CULL_REJECT)
        except Exception:  # noqa: BLE001 - best-effort index update outside host
            logger.debug("Could not mark cull state for %s", src, exc_info=True)
    if file_action in (FILE_ACTION_COPY, FILE_ACTION_MOVE) and reject_dir:
        dst = _unique_dest(src, reject_dir, scan_root)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if file_action == FILE_ACTION_MOVE:
            shutil.move(src, dst)
        else:
            shutil.copy2(src, dst)
        return dst
    return None


def write_report(report_dir: str, entries: list[dict]) -> str:
    """Write ``cull_report.json`` and ``cull_report.txt`` into *report_dir*.

    Returns the path to ``cull_report.txt``.
    """
    os.makedirs(report_dir, exist_ok=True)
    json_path = os.path.join(report_dir, "cull_report.json")
    txt_path = os.path.join(report_dir, "cull_report.txt")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(entries, fh, ensure_ascii=False, indent=2)
    with open(txt_path, "w", encoding="utf-8") as fh:
        for item in entries:
            reasons = ", ".join(item.get("reasons") or ())
            line = (
                f"[{item.get('stage', '')}] {item.get('path', '')} "
                f"| people={item.get('person_count', -1)} | {reasons}"
            )
            details = item.get("details")
            if details:
                line += f" ({details})"
            fh.write(line + "\n")
    return txt_path
