"""Shared constants for the anime_cull plugin.

Pure data only — no Qt, no heavy ML imports.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Layer 1: krau/anime-body-part-yolo26m (16 anime anatomy classes)
# ---------------------------------------------------------------------------
# Pinned full commit SHA for supply-chain safety (bandit B615).
_BODY_MODEL_REPO = "krau/anime-body-part-yolo26m"
_BODY_MODEL_FILE = "v2.1.pt"
_BODY_MODEL_REVISION = "6272874a865045d7101d43fc04dfdaddba6b2991"

# WD14 Danbooru ONNX tagger (CPU, 0 VRAM) for anime tag-contradiction checks.
_WD14_MODEL_REPO = "SmilingWolf/wd-swinv2-tagger-v3"
_WD14_MODEL_FILE = "model.onnx"
_WD14_TAGS_FILE = "selected_tags.csv"
_WD14_MODEL_REVISION = "627aef95638667ddcaa3ac8ae625e88ea5b02f51"
WD14_INPUT_SIZE = 448

# Calibrated WD14 probability thresholds (verified for ~0% false rejects)
WD14_PAIZURI_THRESH = 0.70
WD14_ORAL_THRESH = 0.60
WD14_ORAL_XSEC_THRESH = 0.40
WD14_HANDJOB_THRESH = 0.70
WD14_XSEC_THRESH = 0.50
WD14_XSEC_SOLO_THRESH = 0.70
WD14_SEX_FLOOR_FOR_XSEC = 0.72
WD14_FERTILIZATION_THRESH = 0.50
WD14_MULTIPLE_TAILS_THRESH = 0.50
WD14_MULTI_GIRLS_THRESH = 0.75

# Cross-section dominance guard: reject when a cutaway diagram takes over
# >= 50% of the canvas while the character's head/face is missing or tiny.
CROSS_SECTION_DOMINANT_PCT = 50
TINY_HEAD_FRAC = 0.05
TINY_FACE_FRAC = 0.025

# Class indices from krau/anime-body-part-yolo26m v2.1.pt:
# 0: person, 1: halfbody, 2: head, 3: face, 4: eye, 5: shoulder, 6: armpit,
# 7: bust, 8: nipple, 9: belly, 10: hand, 11: hip, 12: buttocks,
# 13: genitalia, 14: anus, 15: foot
CLS_PERSON = 0
CLS_HALFBODY = 1
CLS_HEAD = 2
CLS_FACE = 3
CLS_EYE = 4
CLS_HAND = 10
CLS_ANUS = 14
CLS_FOOT = 15

# Detection & rule defaults
DEFAULT_MIN_PERSONS = 1
DEFAULT_MAX_PERSONS = 2
DEFAULT_DET_CONF = 0.30
DEFAULT_LIMB_CONF = 0.40
DEFAULT_EYE_CONF = 0.35
SAME_CLASS_NMS_IOU = 0.55
DOUBLE_FACE_MIN_IOU = 0.25
DOUBLE_FACE_MAX_IOU = 0.65

# ---------------------------------------------------------------------------
# Layer 2: Local Vision-Language Model (tuned for 8 GB VRAM GPUs)
# ---------------------------------------------------------------------------
DEFAULT_VL_URL = "http://127.0.0.1:11434"
DEFAULT_VL_MODEL = "huihui_ai/qwen3.5-abliterated:4b"
RECOMMENDED_VL_MODELS = (
    "huihui_ai/qwen3.5-abliterated:4b",
    "huihui_ai/qwen3-vl-abliterated:4b-instruct",
    "huihui_ai/qwen2.5-vl-abliterated:3b",
    "qwen3-vl:4b-instruct",
    "qwen2.5vl:3b",
)
DEFAULT_VL_MAX_EDGE = 768
DEFAULT_VL_TIMEOUT = 90.0
# Conservative floor: only reject when the VL model is >= 0.80 confident that
# there is an unmistakable defect, so valid images are never falsely culled.
DEFAULT_VL_MIN_CONFIDENCE = 0.80

# Settings keys in user_setting_dict
SETTING_VL_URL = "anime_cull_vl_url"
SETTING_VL_MODEL = "anime_cull_vl_model"
SETTING_VL_MIN_CONF = "anime_cull_vl_min_conf"

# ---------------------------------------------------------------------------
# File actions for rejected images (never deletes originals)
# ---------------------------------------------------------------------------
FILE_ACTION_NONE = "none"
FILE_ACTION_COPY = "copy"
FILE_ACTION_MOVE = "move"

# Supported image extensions
IMAGE_EXTS = frozenset({
    ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp", ".gif", ".apng",
})

# Packages required for Layer 1 and WD14 ONNX tagger
REQUIRED_PACKAGES_LAYER1 = [
    ("ultralytics", "ultralytics"),
    ("huggingface_hub", "huggingface_hub"),
]
REQUIRED_PACKAGES_WD14 = [
    ("onnxruntime", "onnxruntime"),
    ("huggingface_hub", "huggingface_hub"),
]
