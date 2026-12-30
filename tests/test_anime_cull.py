"""Unit tests for the anime_cull two-stage screening plugin.

Covers Layer-1 body-part culling rules (person count, NMS dedup, extra hands /
feet, missing head, extra eyes, double face), Layer-2 VL URL guard, EXIF-
upright encoding, Ollama + OpenAI-compat HTTP payloads, JSON response parsing,
two-stage short-circuiting, SHA-pinned model download, safe copy/move/report
actions, and a Qt dialog smoke test under ``qapp``.
"""
from __future__ import annotations

import json
import sys
import types
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from anime_cull import _constants, _engine, _rules, _wd14_tagger
from anime_cull._rules import BodyDetection, CullRules, evaluate_body_detections
from anime_cull._vl_client import (
    VLConfig,
    encode_image_b64,
    inspect_image_vl,
    list_local_models,
    parse_vl_response,
    validate_vl_url,
)


# ---------------------------------------------------------------------------
# Layer-1 pure rules
# ---------------------------------------------------------------------------

def _det(cls_id: int, box=(0, 0, 100, 100), score: float = 0.9) -> BodyDetection:
    return BodyDetection(cls_id=cls_id, score=score, box=box)


def test_clean_single_person_passes():
    dets = [
        _det(_constants.CLS_PERSON, (10, 10, 200, 400)),
        _det(_constants.CLS_HEAD, (60, 20, 140, 100)),
        _det(_constants.CLS_FACE, (70, 40, 130, 95)),
        _det(_constants.CLS_EYE, (80, 55, 95, 70)),
        _det(_constants.CLS_EYE, (105, 55, 120, 70)),
        _det(_constants.CLS_HAND, (20, 200, 60, 240)),
        _det(_constants.CLS_HAND, (150, 200, 190, 240)),
        _det(_constants.CLS_FOOT, (50, 350, 90, 395)),
        _det(_constants.CLS_FOOT, (110, 350, 150, 395)),
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=1))
    assert v.rejected is False
    assert v.person_count == 1
    assert v.stage == "pass"


def test_duplicate_overlapping_heads_are_nms_merged():
    dets = [
        _det(_constants.CLS_HEAD, (50, 50, 150, 150), score=0.9),
        _det(_constants.CLS_HEAD, (52, 52, 148, 148), score=0.7),
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=1))
    assert v.rejected is False
    assert v.person_count == 1


def test_too_many_people_by_extra_head():
    dets = [
        _det(_constants.CLS_HEAD, (10, 10, 80, 80)),
        _det(_constants.CLS_HEAD, (200, 10, 270, 80)),
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=1))
    assert v.rejected is True
    assert v.person_count == 2
    assert any("too_many_people" in r for r in v.reasons)


def test_too_few_people_flags_empty_image():
    v = evaluate_body_detections([], CullRules(min_persons=1, max_persons=1))
    assert v.rejected is True
    assert v.person_count == 0
    assert any("too_few_people" in r for r in v.reasons)


def test_missing_head_flagged_when_body_present():
    dets = [_det(_constants.CLS_PERSON, (10, 10, 200, 300))]
    v = evaluate_body_detections(
        dets, CullRules(min_persons=1, max_persons=1, check_missing_head=True))
    assert v.rejected is True
    assert "missing_head" in v.reasons


def test_extra_hands_and_feet_flagged():
    dets = [
        _det(_constants.CLS_HEAD, (50, 10, 110, 70)),
        _det(_constants.CLS_HAND, (10, 100, 40, 130)),
        _det(_constants.CLS_HAND, (60, 100, 90, 130)),
        _det(_constants.CLS_HAND, (120, 100, 150, 130)),
        _det(_constants.CLS_FOOT, (10, 300, 40, 340)),
        _det(_constants.CLS_FOOT, (60, 300, 90, 340)),
        _det(_constants.CLS_FOOT, (120, 300, 150, 340)),
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=1))
    assert v.rejected is True
    assert any("extra_hands" in r for r in v.reasons)
    assert any("extra_feet" in r for r in v.reasons)


def test_extra_eyes_in_one_face_and_double_face():
    dets = [
        _det(_constants.CLS_FACE, (100, 100, 200, 200)),
        _det(_constants.CLS_FACE, (140, 100, 240, 200)),  # IoU ~ 0.43 → double face
        _det(_constants.CLS_EYE, (110, 130, 125, 145)),
        _det(_constants.CLS_EYE, (145, 130, 160, 145)),
        _det(_constants.CLS_EYE, (175, 130, 190, 145)),
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=2))
    assert v.rejected is True
    assert "double_face" in v.reasons
    assert any("extra_eyes" in r for r in v.reasons)


def test_two_person_kissing_overlapping_faces_not_flagged_as_double_face():
    dets = [
        _det(_constants.CLS_PERSON, (10, 10, 260, 400)),
        _det(_constants.CLS_PERSON, (180, 10, 440, 400)),
        _det(_constants.CLS_HEAD, (80, 20, 190, 140)),
        _det(_constants.CLS_HEAD, (195, 20, 310, 140)),
        _det(_constants.CLS_FACE, (120, 40, 220, 140)),
        _det(_constants.CLS_FACE, (160, 40, 260, 140)),  # IoU ~ 0.43 from kissing
    ]
    v = evaluate_body_detections(dets, CullRules(min_persons=1, max_persons=2))
    assert v.rejected is False
    assert "double_face" not in v.reasons


def test_wd14_tag_contradiction_rules_and_thresholds():
    # Paizuri + cross-section -> reject
    v_paizuri = _wd14_tagger.evaluate_wd14_tags(
        {"paizuri": 0.92, "cross-section": 0.92, "sex": 0.65}, CullRules())
    assert v_paizuri.rejected is True
    assert any("paizuri_with_cross_section" in r for r in v_paizuri.reasons)

    # Oral + cross-section (calibrated 0.60/0.40 threshold) -> reject
    v_oral = _wd14_tagger.evaluate_wd14_tags(
        {"oral": 0.67, "cross-section": 0.45, "sex": 0.50}, CullRules())
    assert v_oral.rejected is True
    assert any("oral_with_cross_section" in r for r in v_oral.reasons)

    # Cross-section + fertilization on same image -> reject
    v_both = _wd14_tagger.evaluate_wd14_tags(
        {"sex": 0.98, "vaginal": 0.89, "cross-section": 0.51, "fertilization": 1.00},
        CullRules(),
    )
    assert v_both.rejected is True
    assert any("cross_section_and_fertilization" in r for r in v_both.reasons)

    # Pure fertilization inset (cross-section < 0.50) -> PASS
    v_pure_fert = _wd14_tagger.evaluate_wd14_tags(
        {"sex": 0.96, "vaginal": 0.85, "cross-section": 0.46, "fertilization": 0.99},
        CullRules(),
    )
    assert v_pure_fert.rejected is False

    # Cross-section without real sex scene (face-only closeup) -> reject
    v_no_sex = _wd14_tagger.evaluate_wd14_tags(
        {"cross-section": 0.75, "sex": 0.69, "vaginal": 0.20}, CullRules())
    assert v_no_sex.rejected is True
    assert any("cross_section_without_sex" in r for r in v_no_sex.reasons)

    # Normal sex + cross-section -> PASS
    v_clean = _wd14_tagger.evaluate_wd14_tags(
        {"sex": 0.97, "vaginal": 0.94, "cross-section": 0.95, "multiple_tails": 0.02},
        CullRules(),
    )
    assert v_clean.rejected is False

    # Multiple tails -> reject
    v_tails = _wd14_tagger.evaluate_wd14_tags({"multiple_tails": 0.82}, CullRules())
    assert v_tails.rejected is True
    assert any("multiple_tails" in r for r in v_tails.reasons)

    # Girl count respects max_persons
    v_solo = _wd14_tagger.evaluate_wd14_tags(
        {"2girls": 0.85}, CullRules(min_persons=1, max_persons=1))
    assert v_solo.rejected is True
    v_pair = _wd14_tagger.evaluate_wd14_tags(
        {"2girls": 0.85}, CullRules(min_persons=1, max_persons=2))
    assert v_pair.rejected is False


def test_wd14_short_circuits_layer2_and_pins_sha(monkeypatch, tmp_path):
    csv_path = tmp_path / "selected_tags.csv"
    csv_path.write_text("tag_id,name,category,count\n0,paizuri,0,1\n1,cross-section,0,1\n", encoding="utf-8")

    downloads: list[dict] = []

    def _fake_download(**kw):
        downloads.append(kw)
        return str(csv_path) if kw["filename"].endswith(".csv") else "fake.onnx"

    class _FakeInput:
        name = "input"
        shape = ["batch", 448, 448, 3]

    class _FakeSession:
        def __init__(self, *_a, **_k):
            pass

        def get_inputs(self):
            return [_FakeInput()]

    fake_hf = types.ModuleType("huggingface_hub")
    fake_hf.hf_hub_download = _fake_download
    fake_ort = types.ModuleType("onnxruntime")
    fake_ort.InferenceSession = _FakeSession
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hf)
    monkeypatch.setitem(sys.modules, "onnxruntime", fake_ort)
    monkeypatch.setattr(_wd14_tagger, "_cached_wd14", None)

    _sess, tag_idx, in_name, size = _wd14_tagger.get_wd14_tagger()
    assert tag_idx == {"paizuri": 0, "cross-section": 1}
    assert in_name == "input"
    assert size == 448
    assert len(downloads) == 2
    assert all(len(d["revision"]) == 40 for d in downloads)

    # WD14 rejection short-circuits Layer 2 VL
    monkeypatch.setattr(_engine, "predict_wd14_tags", lambda _s: {"paizuri": 0.95, "cross-section": 0.90})
    monkeypatch.setattr(
        _engine, "inspect_image_vl",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("Layer 2 must not run")),
    )
    v = _engine.evaluate_image("x.png", CullRules(), use_layer1=False, use_wd14=True, use_layer2=True)
    assert v.rejected is True
    assert v.stage == "wd14"


# ---------------------------------------------------------------------------
# Layer-2 VL URL guard, encoding, JSON parsing & HTTP protocol
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434",
    "http://localhost:1234/v1/",
    "http://[::1]:8080/v1",
    "https://vl.example.com/v1",
])
def test_validate_vl_url_accepts_loopback_http_and_remote_https(url):
    assert validate_vl_url(url) == url.rstrip("/")


@pytest.mark.parametrize("url", [
    "http://example.com/v1",  # NOSONAR
    "file:///etc/passwd",     # NOSONAR
    "ftp://127.0.0.1/x",      # NOSONAR
    "",
])
def test_validate_vl_url_rejects_unsafe_urls(url):
    with pytest.raises(ValueError, match="Unsupported VL endpoint"):
        validate_vl_url(url)


def test_encode_image_b64_turns_exif_portrait_upright_and_resizes(tmp_path):
    import base64
    import io

    src = tmp_path / "portrait.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # stored 1600x800 → upright 800x1600
    Image.new("RGB", (1600, 800), (120, 80, 40)).save(src, exif=exif)
    raw = base64.b64decode(encode_image_b64(str(src), max_edge=400))
    with Image.open(io.BytesIO(raw)) as decoded:
        assert decoded.width == 200
        assert decoded.height == 400


def test_parse_vl_response_handles_fenced_json_and_person_count_override():
    reply = (
        "Here is my analysis:\n```json\n"
        '{"reject": false, "person_count": 2, "issues": [], "reason": "two girls"}\n'
        "```"
    )
    v = parse_vl_response(reply, CullRules(min_persons=1, max_persons=1))
    assert v.rejected is True
    assert v.person_count == 2
    assert any("vl_too_many_people" in r for r in v.reasons)


def test_parse_vl_response_handles_broken_pose_and_garbage():
    v = parse_vl_response(
        '{"reject": true, "confidence": 0.92, "person_count": 1, '
        '"issues": ["broken_pose"], "reason": "twisted leg"}',
        CullRules(),
        min_confidence=0.80,
    )
    assert v.rejected is True
    assert v.reasons == ("vl:broken_pose",)
    assert "conf=0.92" in v.details
    assert "twisted leg" in v.details

    # Borderline / low-confidence rejection is downgraded to a pass so valid
    # images are never falsely culled.
    borderline = parse_vl_response(
        '{"reject": true, "confidence": 0.60, "person_count": 1, '
        '"issues": ["broken_pose"], "reason": "maybe foreshortened"}',
        CullRules(),
        min_confidence=0.80,
    )
    assert borderline.rejected is False
    assert borderline.stage == "pass_low_conf"
    assert "conf=0.60" in borderline.details

    bad = parse_vl_response("not json at all", CullRules())
    assert bad.rejected is False
    assert bad.stage == "layer2_parse_error"


def test_structured_vl_rules_cross_section_bg_tail_and_hands():
    # Standalone cross-section without any sex scene -> reject
    xsec_only = parse_vl_response(
        '{"person_count": 1, "has_cross_section": true, "cross_section_pct": 80, '
        '"has_sex_scene": false, "weird_background": false, '
        '"has_tail": false, "tail_defect": "none", "hand_defect": false, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "xsec only"}',
        CullRules(),
    )
    assert xsec_only.rejected is True
    assert "vl:cross_section_without_sex_scene" in xsec_only.reasons

    # Giant cross-section burying tiny character (subject_tiny=True) -> reject
    xsec_giant = parse_vl_response(
        '{"person_count": 1, "has_cross_section": true, "cross_section_pct": 70, '
        '"has_sex_scene": true, "weird_background": false, '
        '"has_tail": false, "tail_defect": "none", "hand_defect": false, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "giant xsec"}',
        CullRules(),
        subject_tiny=True,
    )
    assert xsec_giant.rejected is True
    assert "vl:cross_section_without_sex_scene" in xsec_giant.reasons

    # Normal sex scene + normal corner cross-section -> KEEP (even if thighs cover crotch!)
    xsec_normal = parse_vl_response(
        '{"person_count": 1, "has_cross_section": true, "cross_section_pct": 25, '
        '"has_sex_scene": true, "weird_background": false, '
        '"has_tail": false, "tail_defect": "none", "hand_defect": false, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "normal sex + inset"}',
        CullRules(),
        subject_tiny=False,
    )
    assert xsec_normal.rejected is False

    # Normal-sized character even if VL overestimates pct -> KEEP
    xsec_visible_body = parse_vl_response(
        '{"person_count": 1, "has_cross_section": true, "cross_section_pct": 60, '
        '"has_sex_scene": true, "weird_background": false, '
        '"has_tail": false, "tail_defect": "none", "hand_defect": false, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "full body visible"}',
        CullRules(),
        subject_tiny=False,
    )
    assert xsec_visible_body.rejected is False

    # Tail defect is gated by has_tail=true so human characters are never false-rejected
    human_guard = parse_vl_response(
        '{"person_count": 1, "has_cross_section": false, "cross_section_pct": 0, '
        '"has_sex_scene": true, "weird_background": false, '
        '"has_tail": false, "tail_defect": "extra_tail", "hand_defect": false, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "human"}',
        CullRules(),
    )
    assert human_guard.rejected is False

    # Tailed character with broken tail, weird bg, and deformed hands -> all flagged
    multi = parse_vl_response(
        '{"person_count": 1, "has_cross_section": false, "cross_section_pct": 0, '
        '"has_sex_scene": true, "weird_background": true, '
        '"has_tail": true, "tail_defect": "broken_tail", "hand_defect": true, '
        '"anatomy_defect": false, "confidence": 0.92, "reason": "multiple"}',
        CullRules(),
    )
    assert multi.rejected is True
    assert set(multi.reasons) == {"vl:weird_background", "vl:broken_tail", "vl:deformed_hands"}

    # Disabling the individual rule toggles suppresses those rejections
    relaxed = parse_vl_response(
        '{"person_count": 1, "has_cross_section": true, "cross_section_pct": 85, '
        '"has_sex_scene": false, "weird_background": true, '
        '"has_tail": true, "tail_defect": "extra_tail", "hand_defect": true, '
        '"anatomy_defect": false, "confidence": 0.95, "reason": "all disabled"}',
        CullRules(
            require_intercourse_with_cross_section=False,
            check_weird_background=False,
            check_tail_defects=False,
            check_deformed_hands=False,
        ),
        subject_tiny=True,
    )
    assert relaxed.rejected is False


def test_is_tiny_subject_behind_cross_section():
    # Tiny face/head peeking behind a giant cross-section -> True
    tiny = [
        _det(_constants.CLS_HEAD, (400, 100, 550, 250)),   # 0.0225
        _det(_constants.CLS_FACE, (420, 130, 520, 220)),   # 0.0090
    ]
    assert _rules.is_tiny_subject_behind_cross_section(tiny, (1000, 1000)) is True
    # Normal head & face -> False
    normal = [
        _det(_constants.CLS_HEAD, (200, 50, 600, 450)),    # 0.16
        _det(_constants.CLS_FACE, (250, 120, 520, 380)),   # 0.0702
    ]
    assert _rules.is_tiny_subject_behind_cross_section(normal, (1000, 1000)) is False


def test_default_vl_models_include_8gb_abliterated_presets():
    assert _constants.DEFAULT_VL_MODEL == "huihui_ai/qwen3.5-abliterated:4b"
    assert "huihui_ai/qwen3-vl-abliterated:4b-instruct" in _constants.RECOMMENDED_VL_MODELS
    assert "huihui_ai/qwen2.5-vl-abliterated:3b" in _constants.RECOMMENDED_VL_MODELS
    default_conf = _constants.DEFAULT_VL_MIN_CONFIDENCE
    assert default_conf == pytest.approx(0.80)


def test_inspect_image_vl_ollama_and_openai_protocols(tmp_path):
    src = tmp_path / "img.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(src)
    seen: list[tuple[str, dict]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen.append((str(request.url), body))
        if request.url.path == "/api/chat":
            return httpx.Response(200, json={
                "message": {"content": '{"reject": true, "person_count": 1, "issues": ["broken_pose"], "reason": "bad arm"}'},
            })
        return httpx.Response(200, json={
            "choices": [{"message": {"content": '{"reject": false, "person_count": 1, "issues": [], "reason": "ok"}'}}],
        })

    transport = httpx.MockTransport(_handler)
    with httpx.Client(transport=transport) as client:
        v1 = inspect_image_vl(str(src), CullRules(), VLConfig(base_url="http://127.0.0.1:11434", model="qwen3-vl:4b"), client=client)
        v2 = inspect_image_vl(str(src), CullRules(), VLConfig(base_url="http://127.0.0.1:1234/v1", model="qwen2.5vl"), client=client)

    assert v1.rejected is True
    assert v1.reasons == ("vl:broken_pose",)
    assert seen[0][0] == "http://127.0.0.1:11434/api/chat"
    assert seen[0][1]["format"] == "json"
    assert v2.rejected is False
    assert seen[1][0] == "http://127.0.0.1:1234/v1/chat/completions"


def test_list_local_models_supports_ollama_and_openai():
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3-vl:4b"}, {"name": "qwen2.5vl:3b"}]})
        return httpx.Response(200, json={"data": [{"id": "qwen2.5-vl-3b"}]})

    with httpx.Client(transport=httpx.MockTransport(_handler)) as client:
        assert list_local_models("http://127.0.0.1:11434", client=client) == [
            "qwen2.5vl:3b", "qwen3-vl:4b",
        ]
        assert list_local_models("http://127.0.0.1:1234/v1", client=client) == [
            "qwen2.5-vl-3b",
        ]


# ---------------------------------------------------------------------------
# Engine two-stage short-circuit, SHA pin, actions & report
# ---------------------------------------------------------------------------

def test_upright_size_is_unknown_above_pixel_limit(tmp_path, monkeypatch):
    src = tmp_path / "large.png"
    Image.new("RGB", (8, 8)).save(src)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 16)
    assert _engine._read_upright_size(str(src)) == (0, 0)


def test_upright_size_is_unknown_for_broken_exif(tmp_path, monkeypatch):
    def broken_exif(self):
        raise SyntaxError("invalid TIFF header")

    src = tmp_path / "bad-exif.png"
    Image.new("RGB", (8, 8)).save(src)
    monkeypatch.setattr(Image.Image, "getexif", broken_exif)
    assert _engine._read_upright_size(str(src)) == (0, 0)


def test_evaluate_image_short_circuits_layer2_when_layer1_rejects(monkeypatch):
    monkeypatch.setattr(_engine, "detect_body_parts", lambda _s, min_conf=0.25: [])
    monkeypatch.setattr(
        _engine, "inspect_image_vl",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("Layer 2 must not run")),
    )
    v = _engine.evaluate_image("x.png", CullRules(min_persons=1, max_persons=1),
                               use_layer1=True, use_layer2=True)
    assert v.rejected is True
    assert v.stage == "layer1"


def test_body_model_loader_pins_full_commit_sha(monkeypatch):
    captured: dict = {}

    def _fake_download(**kw):
        captured.update(kw)
        return "fake.pt"

    fake_hf = types.ModuleType("huggingface_hub")
    fake_hf.hf_hub_download = _fake_download
    fake_ultra = types.ModuleType("ultralytics")
    fake_ultra.YOLO = lambda path: ("YOLO", path)
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hf)
    monkeypatch.setitem(sys.modules, "ultralytics", fake_ultra)
    monkeypatch.setattr(_engine, "_cached_body_model", None)

    assert _engine.get_body_model() == ("YOLO", "fake.pt")
    assert captured["repo_id"] == _constants._BODY_MODEL_REPO
    assert captured["filename"] == _constants._BODY_MODEL_FILE
    assert len(captured["revision"]) == 40


def test_apply_reject_action_copy_move_and_write_report(tmp_path):
    src_root = tmp_path / "src"
    (src_root / "sub").mkdir(parents=True)
    img = src_root / "sub" / "bad.png"
    img.write_bytes(b"imgdata")
    rej = tmp_path / "rejected"
    verdict = _rules.CullVerdict(rejected=True, reasons=("missing_head",), person_count=1, stage="layer1")

    copied = _engine.apply_reject_action(
        str(img), verdict, mark_reject=False, file_action=_constants.FILE_ACTION_COPY,
        reject_dir=str(rej), scan_root=str(src_root),
    )
    assert copied == str(rej / "sub" / "bad.png")
    assert img.exists()

    moved = _engine.apply_reject_action(
        str(img), verdict, mark_reject=False, file_action=_constants.FILE_ACTION_MOVE,
        reject_dir=str(rej), scan_root=str(src_root),
    )
    assert moved == str(rej / "sub" / "bad_1.png")
    assert not img.exists()

    report_txt = _engine.write_report(str(rej), [{
        "path": str(img), "stage": "layer1", "person_count": 1,
        "reasons": ["missing_head"], "details": "persons=1 heads=0",
    }])
    assert (rej / "cull_report.json").is_file()
    assert "missing_head" in (rej / "cull_report.txt").read_text(encoding="utf-8")
    assert report_txt.endswith("cull_report.txt")


# ---------------------------------------------------------------------------
# Qt worker and dialog
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(("failure", "expected"), [
    ("open", (0, 0, 2, "")),
    ("close", (2, 0, 0, "")),
    ("report", (2, 2, 0, "")),
])
def test_worker_reports_once_if_client_or_report_fails(qapp, tmp_path, monkeypatch, failure, expected):
    from anime_cull import _worker

    def fail(*args):
        raise RuntimeError(failure)

    job = _worker.CullJobConfig(
        rules=CullRules(), use_layer1=False, use_wd14=False, use_layer2=True,
        mark_reject=False, reject_dir=str(tmp_path),
    )
    worker = _worker.AnimeCullWorker(["a.png", "b.png"], job)
    client = SimpleNamespace(close=fail if failure == "close" else lambda: None)
    monkeypatch.setattr(worker, "_open_vl_client", fail if failure == "open" else lambda: client)
    verdict = _rules.CullVerdict(failure == "report", (), 1, "layer2")
    monkeypatch.setattr(_worker, "evaluate_image", lambda *args, **kwargs: verdict)
    monkeypatch.setattr(_worker, "write_report", fail)
    results = []
    worker.result_ready.connect(lambda *args: results.append(args))
    worker.run()
    worker.deleteLater()
    assert results == [expected]


def test_anime_cull_dialog_smoke(qapp, tmp_path, monkeypatch):
    from anime_cull._dialog import AnimeCullDialog

    img = tmp_path / "a.png"
    Image.new("RGB", (16, 16), (0, 0, 0)).save(img)
    dlg = AnimeCullDialog(SimpleNamespace(main_window=None), initial_paths=[str(img)])
    assert dlg._folder_edit.text() == str(tmp_path)
    assert dlg._start_btn.isEnabled() is True
    assert dlg._min_persons.value() == 1
    assert dlg._max_persons.value() == 2
    assert dlg._layer1_check.isChecked() is True
    assert dlg._wd14_check.isChecked() is True
    assert dlg._layer2_check.isChecked() is False

    monkeypatch.setattr(
        "anime_cull._dialog.list_local_models",
        lambda _u: ["huihui_ai/qwen3.5-abliterated:4b"])
    dlg._test_vl_connection()
    assert "1" in dlg._vl_status.text()
    assert dlg._vl_conf_spin.value() == pytest.approx(0.80)

    dlg._vl_conf_spin.setValue(0.85)
    dlg._tail_defects_check.setChecked(False)
    dlg._wd14_mult_tails_check.setChecked(False)
    job = dlg._collect_job()
    assert job.use_wd14 is True
    assert job.rules.max_persons == 2
    assert job.rules.check_missing_head is False
    assert job.rules.check_wd14_mismatched_cross_section is True
    assert job.rules.check_wd14_cross_section_and_fertilization is True
    assert job.rules.check_wd14_multiple_tails is False
    assert job.rules.require_intercourse_with_cross_section is True
    assert job.rules.check_weird_background is True
    assert job.rules.check_tail_defects is False
    assert job.rules.check_deformed_hands is True
    assert job.vl_config.model == "huihui_ai/qwen3.5-abliterated:4b"
    assert job.vl_config.min_confidence == pytest.approx(0.85)
    dlg.deleteLater()
