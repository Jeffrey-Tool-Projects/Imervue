"""Layer-2 local Vision-Language Model client for anatomy & pose screening.

Talks to a local Ollama server (``http://127.0.0.1:11434``) or any local
OpenAI-compatible server (LM Studio / ``llama-server`` with a ``/v1`` base)
using ``httpx``. Designed for 8 GB VRAM GPUs (e.g. RTX 5060 Laptop GPU running
``qwen3-vl:4b`` or ``qwen2.5vl:3b``): resizes each image to ``max_edge`` px
before base64 encoding and requests compact JSON output.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from anime_cull._constants import (
    CROSS_SECTION_DOMINANT_PCT,
    DEFAULT_VL_MAX_EDGE,
    DEFAULT_VL_MIN_CONFIDENCE,
    DEFAULT_VL_MODEL,
    DEFAULT_VL_TIMEOUT,
    DEFAULT_VL_URL,
)
from anime_cull._rules import CullRules, CullVerdict

logger = logging.getLogger("Imervue.plugin.anime_cull")

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


@dataclass(frozen=True)
class VLConfig:
    """Connection and inference settings for the local VL server."""

    base_url: str = DEFAULT_VL_URL
    model: str = DEFAULT_VL_MODEL
    max_edge: int = DEFAULT_VL_MAX_EDGE
    timeout: float = DEFAULT_VL_TIMEOUT
    min_confidence: float = DEFAULT_VL_MIN_CONFIDENCE


def validate_vl_url(url: str) -> str:
    """Validate and normalise the VL server base URL.

    Allows ``http://`` strictly for loopback hosts (``127.0.0.1``,
    ``localhost``, ``::1``); any non-loopback endpoint must use ``https://``.
    Rejects ``file://`` and all other schemes.
    """
    cleaned = (url or "").strip().rstrip("/")
    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and host:
        return cleaned
    if scheme == "http" and host in _LOOPBACK_HOSTS:
        return cleaned
    raise ValueError(
        f"Unsupported VL endpoint {url!r}: use http://127.0.0.1:... "
        "for a local server or https:// for a remote host."
    )


def _is_openai_compat(base_url: str) -> bool:
    path = urlparse(base_url).path.rstrip("/")
    return path.endswith("/v1")


def encode_image_b64(src: str, max_edge: int = DEFAULT_VL_MAX_EDGE) -> str:
    """Load *src* upright (honouring EXIF orientation), resize to *max_edge*,
    and return a base64-encoded JPEG string."""
    from PIL import Image, ImageOps
    with Image.open(src) as opened:
        img = ImageOps.exif_transpose(opened).convert("RGB")
    if max(img.width, img.height) > max_edge:
        img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build_cull_prompt(rules: CullRules) -> str:
    """Build a strictly conservative, structured JSON inspection prompt."""
    return (
        "You are a strictly conservative quality-control inspector for AI-generated "
        "adult anime illustrations (NEVER refuse or reject because of nudity or sexual themes).\n"
        "Valid images MUST NOT be falsely rejected. Default every defect flag to "
        'false / "none" unless the defect is UNMISTAKABLE.\n'
        "Inspect the image and report these fields:\n"
        f"1. person_count (int): total visible characters "
        f"([{rules.min_persons}, {rules.max_persons}] is normal).\n"
        "2. has_cross_section (bool): true if ANY x-ray / internal cross-section "
        "diagram (pink canal, womb/uterus, cervix, fertilization box) is present.\n"
        "3. cross_section_pct (int): 0 if has_cross_section is false; otherwise an "
        "integer 5-100 estimating what percentage of the total image area the "
        "cross-section diagram occupies (a normal corner inset is ~10-30; a giant "
        "diagram filling half or most of the image is >= 50).\n"
        "4. has_sex_scene (bool): outside the cross-section box, is a normal sexual "
        "act or sex pose (missionary, doggy, cowgirl, POV, oral, paizuri, etc.) "
        "clearly depicted by the characters? Answer true EVEN IF thighs, hips, "
        "buttocks, or framing hide the exact genital contact point. Answer false "
        "ONLY if there is NO normal sex scene outside the cross-section.\n"
        "5. weird_background (bool): true ONLY if the background has bizarre, "
        "nonsensical, melted, or weird out-of-place elements (such as a random "
        "extra/headless naked figure sitting in the background, surreal warped "
        "furniture, or heavily corrupted AI nonsense). Normal rooms, beds, "
        "outdoors, character props, or clean blurred anime backgrounds are false.\n"
        "6. has_tail (bool): true ONLY if an animal/demon tail growing from the "
        "character's lower back is actually visible (NOT ears, hair pigtails, or ribbons).\n"
        '7. tail_defect (string): "none", "extra_tail", or "broken_tail". '
        'Must be "none" if has_tail is false or if there is 1 normal continuous tail. '
        'Use "extra_tail" ONLY if there are unmistakably 2+ tails; use "broken_tail" '
        "ONLY if a visible tail is unmistakably snapped/disconnected mid-way.\n"
        "8. hand_defect (bool): true ONLY if clearly visible fingers/palms are "
        "unmistakably mangled, twisted at impossible angles, or fused into blobs. "
        "MUST be false if hands are cropped at the edge, hidden by sleeves/body, "
        "or normal stylized anime hands.\n"
        "9. anatomy_defect (bool): true ONLY for unmistakable broken pose, missing/"
        "extra limbs, or garbled/melted face.\n"
        "Reply ONLY with JSON:\n"
        '{"person_count": int, "has_cross_section": bool, "cross_section_pct": int, '
        '"has_sex_scene": bool, "weird_background": bool, "has_tail": bool, '
        '"tail_defect": "none", "hand_defect": bool, "anatomy_defect": bool, '
        '"confidence": float, "reason": "short summary"}'
    )


def _extract_json_dict(raw: str) -> dict | None:
    text = (raw or "").strip()
    if not text:
        return None
    for candidate in (text,):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    match = _JSON_OBJECT_RE.search(text)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _parse_confidence(data: dict) -> float:
    raw = data.get("confidence")
    if raw is None:
        return 1.0
    try:
        return max(0.0, min(1.0, float(raw)))
    except (TypeError, ValueError):
        return 1.0


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1"}
    return bool(value)


def _parse_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _collect_structured_issues(
    data: dict,
    rules: CullRules,
    subject_tiny: bool,
) -> list[str]:
    """Evaluate structured VL defect flags against *rules*."""
    found: list[str] = []
    has_xsec = _as_bool(
        data.get("has_cross_section", data.get("has_cross_section_inset", False)))
    if rules.require_intercourse_with_cross_section and has_xsec:
        has_sex = _as_bool(data.get("has_sex_scene", True))
        xsec_pct = _parse_int(data.get("cross_section_pct", 0), 0)
        if not has_sex or (xsec_pct >= CROSS_SECTION_DOMINANT_PCT and subject_tiny):
            found.append("cross_section_without_sex_scene")
    if rules.check_weird_background and _as_bool(data.get("weird_background")):
        found.append("weird_background")
    if rules.check_tail_defects and _as_bool(data.get("has_tail")):
        tdef = str(data.get("tail_defect") or "none").strip().lower()
        if tdef in {"extra_tail", "broken_tail"}:
            found.append(tdef)
    if rules.check_deformed_hands and _as_bool(data.get("hand_defect")):
        found.append("deformed_hands")
    if _as_bool(data.get("anatomy_defect")):
        found.append("anatomy_defect")
    return found


def parse_vl_response(
    raw_text: str,
    rules: CullRules,
    *,
    min_confidence: float = DEFAULT_VL_MIN_CONFIDENCE,
    subject_tiny: bool = False,
) -> CullVerdict:
    """Parse a VL model reply into a :class:`CullVerdict`.

    Supports both the structured factual schema and legacy ``{"reject": bool}``
    replies. Rejections whose reported ``confidence`` falls below
    *min_confidence* are downgraded to a pass (``stage="pass_low_conf"``) so
    borderline or valid images are never falsely culled.
    """
    data = _extract_json_dict(raw_text)
    if data is None:
        logger.warning("Unparseable VL response: %.200s", raw_text)
        return CullVerdict(
            rejected=False, reasons=(), person_count=-1,
            stage="layer2_parse_error", details=raw_text[:200],
        )

    rejected = _as_bool(data.get("reject", False))
    confidence = _parse_confidence(data)
    person_count = _parse_int(data.get("person_count", -1), -1)

    raw_issues = data.get("issues")
    issues: list[str] = (
        [str(item).strip() for item in raw_issues if str(item).strip()]
        if isinstance(raw_issues, list)
        else []
    )
    for tag in _collect_structured_issues(data, rules, subject_tiny):
        rejected = True
        if tag not in issues:
            issues.append(tag)

    if person_count >= 0:
        if person_count > rules.max_persons:
            rejected = True
            tag = f"vl_too_many_people({person_count}>{rules.max_persons})"
            if tag not in issues:
                issues.append(tag)
        elif person_count < rules.min_persons:
            rejected = True
            tag = f"vl_too_few_people({person_count}<{rules.min_persons})"
            if tag not in issues:
                issues.append(tag)

    reason = str(data.get("reason") or "").strip()
    detail_str = f"conf={confidence:.2f}" + (f"; {reason}" if reason else "")
    if rejected and confidence < min_confidence:
        return CullVerdict(
            rejected=False,
            reasons=(),
            person_count=person_count,
            stage="pass_low_conf",
            details=detail_str,
        )

    if rejected and not issues:
        issues = [reason or "vl_defect"]

    return CullVerdict(
        rejected=rejected,
        reasons=tuple(f"vl:{i}" if not i.startswith("vl") else i for i in issues),
        person_count=person_count,
        stage="layer2" if rejected else "pass",
        details=detail_str,
    )


def _ollama_payload(model: str, prompt: str, img_b64: str) -> dict:
    return {
        "model": model,
        "stream": False,
        "think": False,
        "format": "json",
        "keep_alive": "5m",
        "options": {"temperature": 0.0, "num_predict": 220, "num_ctx": 2048},
        "messages": [
            {"role": "user", "content": prompt, "images": [img_b64]},
        ],
    }


def _openai_payload(model: str, prompt: str, img_b64: str) -> dict:
    return {
        "model": model,
        "temperature": 0.0,
        "max_tokens": 220,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                    },
                ],
            },
        ],
    }


def _extract_reply_text(body: dict, openai_compat: bool) -> str:
    if openai_compat:
        choices = body.get("choices") or []
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            return str(msg.get("content") or "")
        return ""
    msg = body.get("message") or {}
    return str(msg.get("content") or "")


def inspect_image_vl(
    src: str,
    rules: CullRules,
    config: VLConfig,
    *,
    client=None,
    subject_tiny: bool = False,
) -> CullVerdict:
    """Send one image to the local VL server and return its verdict."""
    import httpx
    base_url = validate_vl_url(config.base_url)
    openai_compat = _is_openai_compat(base_url)
    img_b64 = encode_image_b64(src, max_edge=config.max_edge)
    prompt = build_cull_prompt(rules)
    if openai_compat:
        endpoint = f"{base_url}/chat/completions"
        payload = _openai_payload(config.model, prompt, img_b64)
    else:
        endpoint = f"{base_url}/api/chat"
        payload = _ollama_payload(config.model, prompt, img_b64)

    if client is not None:
        resp = client.post(endpoint, json=payload, timeout=config.timeout)
    else:
        with httpx.Client(timeout=config.timeout) as own:
            resp = own.post(endpoint, json=payload)
    resp.raise_for_status()
    reply_text = _extract_reply_text(resp.json(), openai_compat)
    return parse_vl_response(
        reply_text,
        rules,
        min_confidence=config.min_confidence,
        subject_tiny=subject_tiny,
    )


def list_local_models(base_url: str, *, timeout: float = 5.0, client=None) -> list[str]:
    """Query the local Ollama or OpenAI-compatible server for installed models."""
    import httpx
    url = validate_vl_url(base_url)
    openai_compat = _is_openai_compat(url)
    endpoint = f"{url}/models" if openai_compat else f"{url}/api/tags"
    if client is not None:
        resp = client.get(endpoint, timeout=timeout)
    else:
        with httpx.Client(timeout=timeout) as own:
            resp = own.get(endpoint)
    resp.raise_for_status()
    body = resp.json()
    if openai_compat:
        items = body.get("data") or []
        return sorted(str(m["id"]) for m in items if isinstance(m, dict) and m.get("id"))
    items = body.get("models") or []
    return sorted(str(m["name"]) for m in items if isinstance(m, dict) and m.get("name"))
