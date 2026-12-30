"""WD14 Danbooru ONNX tagger audit (CPU, 0 VRAM) for anime tag-contradiction rules.

Uses ``SmilingWolf/wd-swinv2-tagger-v3`` (pinned full 40-char commit SHA) to
catch high-precision semantic contradictions that local 4B-9B VLMs cannot
reliably separate:
- non-intercourse act (paizuri / oral / handjob) paired with a vaginal
  cross-section cutaway inset,
- cross-section inset with no actual sex scene (e.g. face-only closeup),
- cross-section and fertilization diagram appearing together on one image,
- multiple unintended tails (without false-triggering on animal ears or
  twintails),
- girl count exceeding ``rules.max_persons``.
"""
from __future__ import annotations

import csv
import threading

from anime_cull._constants import (
    _WD14_MODEL_FILE,
    _WD14_MODEL_REPO,
    _WD14_MODEL_REVISION,
    _WD14_TAGS_FILE,
    WD14_FERTILIZATION_THRESH,
    WD14_HANDJOB_THRESH,
    WD14_INPUT_SIZE,
    WD14_MULTI_GIRLS_THRESH,
    WD14_MULTIPLE_TAILS_THRESH,
    WD14_ORAL_THRESH,
    WD14_ORAL_XSEC_THRESH,
    WD14_PAIZURI_THRESH,
    WD14_SEX_FLOOR_FOR_XSEC,
    WD14_XSEC_SOLO_THRESH,
    WD14_XSEC_THRESH,
)
from anime_cull._rules import CullRules, CullVerdict

WATCHED_WD14_TAGS: tuple[str, ...] = (
    "sex",
    "vaginal",
    "anal",
    "paizuri",
    "fellatio",
    "oral",
    "handjob",
    "x-ray",
    "cross-section",
    "fertilization",
    "multiple_tails",
    "2girls",
    "3girls",
    "multiple_girls",
)

_cached_wd14 = None
_cached_wd14_lock = threading.Lock()


def _load_tag_index(csv_path: str) -> dict[str, int]:
    with open(csv_path, encoding="utf-8", newline="") as fh:
        return {row["name"]: idx for idx, row in enumerate(csv.DictReader(fh))}


def get_wd14_tagger():
    """Return cached ``(session, tag_index, input_name, input_size)`` for WD14 ONNX."""
    global _cached_wd14
    with _cached_wd14_lock:
        if _cached_wd14 is None:
            import onnxruntime as ort
            from huggingface_hub import hf_hub_download

            model_path = hf_hub_download(
                repo_id=_WD14_MODEL_REPO,
                filename=_WD14_MODEL_FILE,
                revision=_WD14_MODEL_REVISION,
            )
            tags_path = hf_hub_download(
                repo_id=_WD14_MODEL_REPO,
                filename=_WD14_TAGS_FILE,
                revision=_WD14_MODEL_REVISION,
            )
            tag_index = _load_tag_index(tags_path)
            sess = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
            inp = sess.get_inputs()[0]
            shape = inp.shape
            size = int(shape[1]) if len(shape) >= 2 and isinstance(shape[1], int) else WD14_INPUT_SIZE
            _cached_wd14 = (sess, tag_index, inp.name, size)
        return _cached_wd14


def preprocess_wd14_image(src: str, size: int = WD14_INPUT_SIZE):
    """Load *src* upright, alpha-composite onto white, square-pad, resize, and
    return a ``(1, size, size, 3)`` BGR float32 array in ``[0, 255]``."""
    import numpy as np
    from PIL import Image, ImageOps

    with Image.open(src) as opened:
        rgba = ImageOps.exif_transpose(opened).convert("RGBA")
    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    rgb = Image.alpha_composite(bg, rgba).convert("RGB")
    max_dim = max(rgb.size)
    padded = Image.new("RGB", (max_dim, max_dim), (255, 255, 255))
    padded.paste(rgb, ((max_dim - rgb.width) // 2, (max_dim - rgb.height) // 2))
    if max_dim != size:
        padded = padded.resize((size, size), Image.Resampling.BICUBIC)
    arr = np.asarray(padded, dtype=np.float32)[:, :, ::-1]
    return np.expand_dims(arr, axis=0)


def predict_wd14_tags(src: str) -> dict[str, float]:
    """Run WD14 ONNX inference on *src* and return watched tag probabilities."""
    sess, tag_index, input_name, size = get_wd14_tagger()
    inp = preprocess_wd14_image(src, size=size)
    probs = sess.run(None, {input_name: inp})[0][0]
    return {
        tag: float(probs[tag_index[tag]])
        for tag in WATCHED_WD14_TAGS
        if tag in tag_index
    }


def _check_cross_section_contradictions(scores: dict[str, float]) -> list[str]:
    found: list[str] = []
    xsec = scores.get("cross-section", 0.0)
    paizuri = scores.get("paizuri", 0.0)
    oral = max(scores.get("fellatio", 0.0), scores.get("oral", 0.0))
    handjob = scores.get("handjob", 0.0)
    sex = scores.get("sex", 0.0)
    vag = scores.get("vaginal", 0.0)
    anal = scores.get("anal", 0.0)

    if paizuri >= WD14_PAIZURI_THRESH and xsec >= WD14_XSEC_THRESH:
        found.append(f"wd14:paizuri_with_cross_section({paizuri:.2f}/{xsec:.2f})")
    if oral >= WD14_ORAL_THRESH and xsec >= WD14_ORAL_XSEC_THRESH:
        found.append(f"wd14:oral_with_cross_section({oral:.2f}/{xsec:.2f})")
    if (
        handjob >= WD14_HANDJOB_THRESH
        and xsec >= WD14_XSEC_THRESH
        and vag < WD14_XSEC_THRESH
        and anal < WD14_XSEC_THRESH
    ):
        found.append(f"wd14:handjob_with_cross_section({handjob:.2f}/{xsec:.2f})")
    if (
        xsec >= WD14_XSEC_SOLO_THRESH
        and sex < WD14_SEX_FLOOR_FOR_XSEC
        and vag < WD14_XSEC_THRESH
        and anal < WD14_XSEC_THRESH
    ):
        found.append(f"wd14:cross_section_without_sex({xsec:.2f}/{sex:.2f})")
    return found


def evaluate_wd14_tags(
    scores: dict[str, float],
    rules: CullRules,
    *,
    person_count: int = -1,
) -> CullVerdict:
    """Evaluate calibrated WD14 tag-contradiction rules on *scores*."""
    reasons: list[str] = []
    xsec = scores.get("cross-section", 0.0)
    fert = scores.get("fertilization", 0.0)

    if rules.check_wd14_mismatched_cross_section:
        reasons.extend(_check_cross_section_contradictions(scores))

    if (
        rules.check_wd14_cross_section_and_fertilization
        and xsec >= WD14_XSEC_THRESH
        and fert >= WD14_FERTILIZATION_THRESH
    ):
        reasons.append(f"wd14:cross_section_and_fertilization({xsec:.2f}/{fert:.2f})")

    mult_tails = scores.get("multiple_tails", 0.0)
    if rules.check_wd14_multiple_tails and mult_tails >= WD14_MULTIPLE_TAILS_THRESH:
        reasons.append(f"wd14:multiple_tails({mult_tails:.2f})")

    two_plus_girls = max(scores.get("2girls", 0.0), scores.get("multiple_girls", 0.0))
    three_girls = scores.get("3girls", 0.0)
    if rules.max_persons == 1 and two_plus_girls >= WD14_MULTI_GIRLS_THRESH:
        reasons.append(f"wd14:too_many_girls({two_plus_girls:.2f})")
    elif rules.max_persons <= 2 and three_girls >= WD14_MULTI_GIRLS_THRESH:
        reasons.append(f"wd14:too_many_girls({three_girls:.2f})")

    top_str = ", ".join(
        f"{k}={v:.2f}" for k, v in sorted(scores.items()) if v >= 0.35
    )
    return CullVerdict(
        rejected=bool(reasons),
        reasons=tuple(reasons),
        person_count=person_count,
        stage="wd14" if reasons else "pass",
        details=top_str,
    )
