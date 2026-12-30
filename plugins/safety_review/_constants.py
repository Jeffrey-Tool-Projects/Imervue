"""Shared constants and category mapping helpers for the safety_review plugin.

Pure data + pure functions only — no Qt, no heavy ML imports. Splitting these
out keeps the Qt UI, the worker threads and the detection core importable
without dragging the whole 2000-line module into every consumer.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Detection modes
# ---------------------------------------------------------------------------
MODE_REAL = "real"
MODE_ANIME = "anime"
MODE_AUTO = "auto"

# ---------------------------------------------------------------------------
# NudeNet labels (real-photo mode)
# ---------------------------------------------------------------------------
MOSAIC_LABELS = frozenset({
    "FEMALE_GENITALIA_EXPOSED",
    "MALE_GENITALIA_EXPOSED",
    "ANUS_EXPOSED",
})

# ---------------------------------------------------------------------------
# EraX-Anti-NSFW labels (anime mode) — YOLO11 classes
# ---------------------------------------------------------------------------
# Classes: 0=anus, 1=make_love, 2=nipple, 3=penis, 4=vagina
# We mosaic anus, penis, vagina. make_love is NOT censored directly — its box
# bounds the whole intercourse scene (often most of the frame), so censoring it
# blankets the image; the junction is instead covered by merging the penis and
# vagina boxes. Skip nipple.
ANIME_MOSAIC_CLASSES = frozenset({0, 3, 4})   # anus, penis, vagina

_ERAX_REPO = "erax-ai/EraX-Anti-NSFW-V1.1"
_ERAX_MODEL = "erax-anti-nsfw-yolo11m-v1.1.pt"   # medium — best accuracy
# Pin an explicit commit so a future repo compromise cannot silently swap the
# weights we download (bandit B615). This is the latest commit on `main` as of
# 2024-12-25; the repo ships no tags, so a full SHA is the stable anchor.
_ERAX_REVISION = "90878ab981060833413ae1a24df72f5e1fff66bc"

# ---------------------------------------------------------------------------
# DeepGHS anime_censor_detection (anime-native YOLOv8s — tight 2D boxes)
# ---------------------------------------------------------------------------
# Trained specifically on 2D anime illustrations (Danbooru) for Pixiv-tight
# censor points. EraX is trained primarily on real-world media so its boxes on
# anime are loose; DeepGHS handles penis/pussy/nipple tightly while EraX still
# supplies anus (class 0) and opt-in make_love (class 1).
# Classes: 0=nipple_f, 1=penis, 2=pussy → canonical EraX class ids {2, 3, 4}.
_DEEPGHS_REPO = "deepghs/anime_censor_detection"
_DEEPGHS_MODEL = "censor_detect_v1.0_s/model.pt"
_DEEPGHS_REVISION = "0cf62fd6b28213b40ae0c0055f92e7ae6a96bdc2"
_DEEPGHS_TO_CANONICAL_CLASS: dict[int, int] = {0: 2, 1: 3, 2: 4}
_DEEPGHS_CANONICAL_CLASSES = frozenset(_DEEPGHS_TO_CANONICAL_CLASS.values())
_ERAX_ANUS_CLASS = 0

# ---------------------------------------------------------------------------
# krau/anime-body-part-yolo26m (anime body-part detector — pinpoint anus)
# ---------------------------------------------------------------------------
# Explicitly separates buttocks (12) from anus (14) and genitalia (13), so its
# anus box hugs only the actual anal opening rather than blanketing both cheeks
# the way EraX's anus class does.
_ANIME_BODY_REPO = "krau/anime-body-part-yolo26m"
_ANIME_BODY_MODEL = "v2.1.pt"
_ANIME_BODY_REVISION = "6272874a865045d7101d43fc04dfdaddba6b2991"
_ANIME_BODY_ANUS_CLASS = 14
_ANIME_BODY_TO_CANONICAL_CLASS: dict[int, int] = {_ANIME_BODY_ANUS_CLASS: _ERAX_ANUS_CLASS}

# EraX's anus boxes (fallback only, when anime-body-part is unavailable) include
# generous surrounding margin; floor confidence and inset to keep it tight.
_ANUS_MIN_CONFIDENCE = 0.25
_ANUS_TIGHTEN_FRAC = 0.72

# FastSAM is class-agnostic and often grabs the whole thigh/torso on skin-on-
# skin anatomy; reject masks that flood the box or collapse to an empty sliver
# so they fall back to the tight inset ellipse instead of blanketing the box.
_FASTSAM_MAX_FILL_FRAC = 0.85
_FASTSAM_MIN_FILL_FRAC = 0.05

# ---------------------------------------------------------------------------
# Packages per mode
# ---------------------------------------------------------------------------
REQUIRED_PACKAGES_REAL = [
    ("nudenet", "nudenet"),
    ("onnxruntime", "onnxruntime"),
]
REQUIRED_PACKAGES_ANIME = [
    ("ultralytics", "ultralytics"),
    ("huggingface_hub", "huggingface_hub"),
]
REQUIRED_PACKAGES_AUTO = REQUIRED_PACKAGES_REAL + [
    p for p in REQUIRED_PACKAGES_ANIME if p not in REQUIRED_PACKAGES_REAL
]
# Precise (pixel-level) censor shape uses FastSAM, which ships with ultralytics.
REQUIRED_PACKAGES_PRECISE = [
    ("ultralytics", "ultralytics"),
]

DEFAULT_BLOCK_SIZE = 4   # mosaic granularity — 4 px

# Per-mode defaults
# padding = fixed pixels, expand_pct = adjust box by % of its own size (may be negative)
_MODE_DEFAULTS: dict[str, dict] = {
    MODE_REAL:  {"confidence": 0.25, "padding": 0, "expand_pct": 0},
    # 0.20 balances recall on partially-occluded anime genitalia with zero
    # false positives on clean illustrations for DeepGHS + anime-body-part.
    MODE_ANIME: {"confidence": 0.20, "padding": 0, "expand_pct": 0},
    MODE_AUTO:  {"confidence": 0.20, "padding": 0, "expand_pct": 0},
}

DEFAULT_PADDING = 0
DEFAULT_EXPAND_PCT = 0     # 0 = use exact detected box
MIN_CONFIDENCE = 0.25

# ---------------------------------------------------------------------------
# Censoring styles
# ---------------------------------------------------------------------------
STYLE_MOSAIC = "mosaic"
STYLE_BLUR = "blur"
STYLE_BLACK = "black"

# ---------------------------------------------------------------------------
# Censoring shape — how tightly the censor hugs the detected region
# ---------------------------------------------------------------------------
# RECT    — the whole (expanded) detection rectangle (fastest, coarsest).
# ELLIPSE — only the ellipse inscribed in the box, so the rectangular corners
#           (usually background / skin) stay clear. Geometric, no extra deps.
# PRECISE — a pixel-level segmentation mask of the region (tightest); needs an
#           optional segmentation model and falls back to ELLIPSE without it.
SHAPE_RECT = "rect"
SHAPE_ELLIPSE = "ellipse"
SHAPE_PRECISE = "precise"
DEFAULT_SHAPE = SHAPE_ELLIPSE

# The inscribed ellipse touches all four box edges at their midpoints, so it
# still visually fills a loose detection / hand-drawn box. With tight anime
# boxes, 0.88 insets slightly from all four edges and clears the rectangular
# corners (thighs/background) without leaving anatomy tips exposed.
ELLIPSE_COVER_FRAC = 0.88

# ---------------------------------------------------------------------------
# Abstract detection categories → per-mode labels / class IDs
# ---------------------------------------------------------------------------
CAT_GENITALIA = "genitalia"
CAT_ANUS = "anus"
CAT_NIPPLE = "nipple"
CAT_SEXUAL_ACT = "sexual_act"

ALL_CATEGORIES = (CAT_GENITALIA, CAT_ANUS, CAT_NIPPLE, CAT_SEXUAL_ACT)
# Sexual act (anime make_love) is OFF by default: its box covers nearly the
# whole scene, so censoring it blankets the image. The junction is covered by
# merging the genital boxes instead; the checkbox stays for opt-in use.
DEFAULT_CATEGORIES = frozenset({CAT_GENITALIA, CAT_ANUS})

_CAT_TO_REAL_LABELS: dict[str, frozenset[str]] = {
    CAT_GENITALIA: frozenset({"FEMALE_GENITALIA_EXPOSED", "MALE_GENITALIA_EXPOSED"}),
    CAT_ANUS: frozenset({"ANUS_EXPOSED"}),
    CAT_NIPPLE: frozenset({"FEMALE_BREAST_EXPOSED"}),
    CAT_SEXUAL_ACT: frozenset(),  # NudeNet has no "sexual act" label
}

_CAT_TO_ANIME_CLASSES: dict[str, frozenset[int]] = {
    CAT_GENITALIA: frozenset({3, 4}),   # penis, vagina
    CAT_ANUS: frozenset({0}),
    CAT_NIPPLE: frozenset({2}),
    CAT_SEXUAL_ACT: frozenset({1}),     # make_love
}

# Supported image extensions for folder scanning
_IMAGE_EXTS = frozenset({
    ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp",
    ".gif", ".apng",
})

# Output format → Pillow format name (allocated once, reused)
_FMT_MAP = {
    ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG",
    ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF",
    ".webp": "WEBP",
}


def _categories_to_real_labels(categories) -> frozenset[str]:
    """Convert abstract category set → NudeNet label set."""
    if categories is None:
        categories = DEFAULT_CATEGORIES
    labels: set[str] = set()
    for cat in categories:
        labels |= _CAT_TO_REAL_LABELS.get(cat, frozenset())
    return frozenset(labels)


def _categories_to_anime_classes(categories) -> frozenset[int]:
    """Convert abstract category set → EraX YOLO class-ID set."""
    if categories is None:
        categories = DEFAULT_CATEGORIES
    classes: set[int] = set()
    for cat in categories:
        classes |= _CAT_TO_ANIME_CLASSES.get(cat, frozenset())
    return frozenset(classes)
