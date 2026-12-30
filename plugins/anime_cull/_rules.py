"""Pure Layer-1 anatomy & person-count culling rules.

No Qt and no ML imports — operates strictly on normalised ``BodyDetection``
records so every rule and boundary is unit-tested deterministically.
"""
from __future__ import annotations

from dataclasses import dataclass

from anime_cull._constants import (
    CLS_EYE,
    CLS_FACE,
    CLS_FOOT,
    CLS_HAND,
    CLS_HEAD,
    CLS_PERSON,
    DEFAULT_DET_CONF,
    DEFAULT_EYE_CONF,
    DEFAULT_LIMB_CONF,
    DEFAULT_MAX_PERSONS,
    DEFAULT_MIN_PERSONS,
    DOUBLE_FACE_MAX_IOU,
    DOUBLE_FACE_MIN_IOU,
    SAME_CLASS_NMS_IOU,
    TINY_FACE_FRAC,
    TINY_HEAD_FRAC,
)


@dataclass(frozen=True)
class BodyDetection:
    """One body-part detection in upright pixel coordinates."""

    cls_id: int
    score: float
    box: tuple[int, int, int, int]


@dataclass(frozen=True)
class CullRules:
    """User-selected Layer-1, WD14, and Layer-2 screening rules."""

    min_persons: int = DEFAULT_MIN_PERSONS
    max_persons: int = DEFAULT_MAX_PERSONS
    check_extra_limbs: bool = True
    check_missing_head: bool = False
    check_extra_eyes: bool = True
    check_double_face: bool = True
    check_wd14_mismatched_cross_section: bool = True
    check_wd14_cross_section_and_fertilization: bool = True
    check_wd14_multiple_tails: bool = True
    require_intercourse_with_cross_section: bool = True
    check_weird_background: bool = True
    check_tail_defects: bool = True
    check_deformed_hands: bool = True
    det_conf: float = DEFAULT_DET_CONF
    limb_conf: float = DEFAULT_LIMB_CONF
    eye_conf: float = DEFAULT_EYE_CONF


@dataclass(frozen=True)
class CullVerdict:
    """Decision produced for one image."""

    rejected: bool
    reasons: tuple[str, ...]
    person_count: int
    stage: str
    details: str = ""


def box_iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    """Intersection-over-Union of two ``(x1, y1, x2, y2)`` boxes."""
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _nms_class(items: list[BodyDetection], iou_thresh: float = SAME_CLASS_NMS_IOU) -> list[BodyDetection]:
    """Keep highest-scoring non-duplicate detections of one class."""
    ordered = sorted(items, key=lambda d: d.score, reverse=True)
    kept: list[BodyDetection] = []
    for det in ordered:
        if all(box_iou(det.box, prev.box) < iou_thresh for prev in kept):
            kept.append(det)
    return kept


def _center_inside(inner: tuple[int, int, int, int], outer: tuple[int, int, int, int]) -> bool:
    cx = (inner[0] + inner[2]) / 2.0
    cy = (inner[1] + inner[3]) / 2.0
    return outer[0] <= cx <= outer[2] and outer[1] <= cy <= outer[3]


def _has_overlapping_faces(faces: list[BodyDetection]) -> bool:
    for i in range(len(faces)):
        for j in range(i + 1, len(faces)):
            overlap = box_iou(faces[i].box, faces[j].box)
            if DOUBLE_FACE_MIN_IOU <= overlap < DOUBLE_FACE_MAX_IOU:
                return True
    return False


def _max_eyes_in_face(faces: list[BodyDetection], eyes: list[BodyDetection]) -> int:
    best = 0
    for face in faces:
        count = sum(1 for eye in eyes if _center_inside(eye.box, face.box))
        best = max(best, count)
    return best


def _by_class(detections: list[BodyDetection], cls_id: int, min_score: float) -> list[BodyDetection]:
    return _nms_class([d for d in detections if d.cls_id == cls_id and d.score >= min_score])


def is_tiny_subject_behind_cross_section(
    detections: list[BodyDetection],
    img_size: tuple[int, int],
    *,
    det_conf: float = DEFAULT_DET_CONF,
    max_head_frac: float = TINY_HEAD_FRAC,
    max_face_frac: float = TINY_FACE_FRAC,
) -> bool:
    """Return True when the character's head & face occupy negligible image area.

    Used together with the VL model's ``cross_section_pct >= 50`` report to
    catch giant cutaway diagrams that bury or omit the character's sex scene,
    while keeping every normal sex pose paired with a normal corner inset.
    """
    w, h = img_size
    area = float(w * h)
    if area <= 0:
        return False
    best_head = 0.0
    best_face = 0.0
    for det in detections:
        if det.score < det_conf:
            continue
        box_area = max(0, det.box[2] - det.box[0]) * max(0, det.box[3] - det.box[1])
        frac = box_area / area
        if det.cls_id == CLS_HEAD:
            best_head = max(best_head, frac)
        elif det.cls_id == CLS_FACE:
            best_face = max(best_face, frac)
    return best_head < max_head_frac and best_face < max_face_frac


def evaluate_body_detections(
    detections: list[BodyDetection],
    rules: CullRules,
) -> CullVerdict:
    """Apply Layer-1 anatomy & person-count checks to *detections*."""
    persons = _by_class(detections, CLS_PERSON, rules.det_conf)
    heads = _by_class(detections, CLS_HEAD, rules.det_conf)
    faces = _by_class(detections, CLS_FACE, rules.det_conf)
    hands = _by_class(detections, CLS_HAND, rules.limb_conf)
    feet = _by_class(detections, CLS_FOOT, rules.limb_conf)
    eyes = _by_class(detections, CLS_EYE, rules.eye_conf)

    person_count = max(len(persons), len(heads), len(faces))
    reasons: list[str] = []

    if person_count > rules.max_persons:
        reasons.append(f"too_many_people({person_count}>{rules.max_persons})")
    elif person_count < rules.min_persons:
        reasons.append(f"too_few_people({person_count}<{rules.min_persons})")

    if rules.check_missing_head and persons and not heads and not faces:
        reasons.append("missing_head")

    if (
        rules.check_double_face
        and len(persons) <= 1
        and len(heads) <= 1
        and _has_overlapping_faces(faces)
    ):
        reasons.append("double_face")

    if rules.check_extra_eyes:
        eyes_in_face = _max_eyes_in_face(faces, eyes)
        if eyes_in_face > 2:
            reasons.append(f"extra_eyes({eyes_in_face})")

    if rules.check_extra_limbs:
        allowed_pairs = max(1, person_count, rules.max_persons) * 2
        if len(hands) > allowed_pairs:
            reasons.append(f"extra_hands({len(hands)}>{allowed_pairs})")
        if len(feet) > allowed_pairs:
            reasons.append(f"extra_feet({len(feet)}>{allowed_pairs})")

    details = (
        f"persons={len(persons)} heads={len(heads)} faces={len(faces)} "
        f"hands={len(hands)} feet={len(feet)} eyes={len(eyes)}"
    )
    return CullVerdict(
        rejected=bool(reasons),
        reasons=tuple(reasons),
        person_count=person_count,
        stage="layer1" if reasons else "pass",
        details=details,
    )
