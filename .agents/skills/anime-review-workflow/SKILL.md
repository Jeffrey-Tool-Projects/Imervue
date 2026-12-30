---
name: anime-review-workflow
description: >-
  End-to-end runbook for Imervue's anime image review pipeline: tight automatic
  censoring (plugins/safety_review) and two-stage defect/pose culling
  (plugins/anime_cull) with Layer-1 local body-part YOLO and Layer-2 local
  Ollama VL tuned for 8 GB VRAM GPUs. Use when operating, tuning, or testing
  anime auto-censoring, batch pose/anatomy screening, or local VL setup in this
  repository.
---

# Anime Review Workflow (Auto-Censor + Two-Stage Quality Cull)

This skill documents the production workflow for batch-screening and tightly
censoring 2D anime illustrations in Imervue without damaging original source
folders or overflowing an 8 GB VRAM GPU.

## 1. Two-Stage Quality Cull (`plugins/anime_cull`)

Use **AI Tools → Anime Quality Cull** (`plugins/anime_cull/`) to flag broken
poses, wrong character counts, extra limbs, double faces, or rendering defects
**without deleting originals**.

### Stage 1 — Fast Local Body-Part YOLO (`_rules.py`, `_engine.py`)
- **Model**: `krau/anime-body-part-yolo26m` (`v2.1.pt`, pinned SHA
  `6272874a865045d7101d43fc04dfdaddba6b2991`, 16 anatomy classes).
- **Speed**: ~0.2–0.35 s/image even on CPU.
- **Rules & defaults**:
  - `min_persons = 1`, `max_persons = 2` (covers solo + 1-female / 1-faceless-male
    scenes; lower `max_persons` to `1` for strict solo folders).
  - Deduplicates same-class overlaps (`IoU >= 0.55`).
  - Flags: too many / too few people (`max(persons, heads, faces)`), extra hands
    or feet (`> 2 * max(detected, max_persons)`), extra eyes (`> 2` inside one
    face), single-person overlapping double faces (`0.25 <= IoU < 0.65`, gated
    on `len(persons) <= 1 and len(heads) <= 1` so 2-person kissing scenes are
    not false-rejected), and optional missing head (`False` by default so POV /
    bust close-ups are not false-rejected).
- Any image rejected by Stage 1 **short-circuits** and skips WD14 & Stage 2.

### Stage 1.5 — WD14 Anime Tag Audit (`_wd14_tagger.py`, CPU ONNX, 0 VRAM)
- **Model**: `SmilingWolf/wd-swinv2-tagger-v3` (`model.onnx` + `selected_tags.csv`,
  pinned SHA `627aef95638667ddcaa3ac8ae625e88ea5b02f51`).
- **Speed & VRAM**: ~1.15 s/image on CPU, **0 GPU VRAM**, enabled by default.
- **Calibrated high-precision rules** (all toggleable in the dialog; short-circuit
  before Stage 2 VL):
  - **Mismatched cross-section**: `paizuri >= 0.70` + `cross-section >= 0.50`,
    `oral/fellatio >= 0.60` + `cross-section >= 0.40`, `handjob >= 0.70` +
    `cross-section >= 0.50` (with `vaginal/anal < 0.50`), or standalone/closeup
    `cross-section >= 0.70` with `sex < 0.72` and `vaginal/anal < 0.50`.
  - **Cross-section + fertilization on the same image**:
    `cross-section >= 0.50` AND `fertilization >= 0.50` (keeps pure
    fertilization insets cleanly).
  - **Multiple unintended tails**: `multiple_tails >= 0.50` (zero false
    positives on animal ears or twintails).
  - **Girl count**: respects `rules.max_persons` (`2girls/multiple_girls >= 0.75`
    when `max_persons == 1`; `3girls >= 0.75` when `max_persons <= 2`).

### Stage 2 — Local Ollama VL (`_vl_client.py`) for 8 GB VRAM
- **Empirical note on 4B vs 9B**: `huihui_ai/qwen3.5-abliterated:9b` runs 100%
  GPU on RTX 5060 8 GB (~7.0 GB VRAM, ~2.4 s/img), but still cannot reliably
  separate tangled overlapping-limb sex poses from valid side-view poses
  (75% false-reject rate on clean side-view pairs), and `think: true` burns
  ~7500 chars / ~40 s/img without emitting JSON. Keep `qwen3.5-abliterated:4b`
  as the conservative Stage-2 default and rely on Stage 1 + WD14 for
  high-precision automatic filtering.
- **Recommended models** (must use **non-thinking Instruct** tags or models that
  respect `think: false` so Ollama does not burn tokens in `<think>` loops):
  - `huihui_ai/qwen3.5-abliterated:4b` (**default** — unified multimodal Qwen3.5
    4.5B `Q4_K_M`, 3.1 GB model, ~5.4 GB warm VRAM, 100% GPU, ~2.37 s/img warm,
    respects `think: false`, 0% adult-art refusal)
  - `huihui_ai/qwen3-vl-abliterated:4b-instruct` (3.3 GB model, ~5.9 GB warm
    VRAM, 100% GPU, ~2.75 s/img warm, faster cold start ~8.2 s, 0% refusal)
  - `huihui_ai/qwen2.5-vl-abliterated:3b` (lighter alternative)
- **Measured RTX 5060 Laptop GPU (8 GB VRAM) A/B comparison** (12 copied samples,
  `max_edge = 768`, `num_ctx = 2048`, `think = False`, `min_confidence = 0.80`):
  | Model | Warm VRAM (GPU%) | Cold 1st img | Warm avg (min–max) | Refusals / Parse Err / False Rejects |
  | --- | --- | --- | --- | --- |
  | `huihui_ai/qwen3.5-abliterated:4b` | **5383 MiB** (100% GPU) | 31.95 s | **2.37 s/img** (1.92–2.90 s) | 0 / 0 / 0 |
  | `huihui_ai/qwen3-vl-abliterated:4b-instruct` | 5933 MiB (100% GPU) | **8.22 s** | 2.75 s/img (2.20–3.11 s) | 0 / 0 / 0 |
- **Avoid** the bare `:4b` thinking tag (`huihui_ai/qwen3-vl-abliterated:4b`),
  which forces `<think>` output even when `think: false` is passed. Also keep
  `think: false` on `qwen3.5-abliterated:4b` (enabling `think: true` burns ~4000
  chars / ~22 s per image and exhausts `num_predict` before writing JSON).
- **Setup on Windows (C: drive)**:
  ```powershell
  winget install --id Ollama.Ollama -e --silent --accept-package-agreements --accept-source-agreements
  & "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" pull huihui_ai/qwen3.5-abliterated:4b
  ```
- **8 GB VRAM & accuracy safeguards** (configured in `_vl_client.py`):
  - Loopback-only HTTP (`http://127.0.0.1:11434` or LM Studio `/v1`); remote
    endpoints require `https://`.
  - Resizes upright EXIF-transposed input to `max_edge = 768` JPEG before
    encoding and sets `num_ctx = 2048`, `think = False`, `format = "json"`,
    `temperature = 0.0`.
  - Conservative rejection floor: `min_confidence = 0.80` (adjustable `0.50–1.00`
    in the dialog). Rejections below threshold are downgraded to `pass_low_conf`
    so valid images are never falsely culled.
  - Structured Stage-2 rules (all toggleable in the dialog):
    - **Cross-section + sex scene coexistence**: keeps every normal sex pose
      paired with a normal corner/side cross-section inset (even when legs or
      hips cover the exact genital junction); rejects
      `vl:cross_section_without_sex_scene` only when there is no normal sex
      scene outside the cutaway OR a giant cutaway (`>= 50%` area) buries the
      character (`head < 5%` and `face < 2.5%` area).
    - **Weird background**: rejects `vl:weird_background` for severely melted /
      nonsensical / corrupted backgrounds or weird out-of-place background
      figures.
    - **Tail defects**: gated by `has_tail = true` (prevents false positives on
      ears or twintails); rejects `vl:extra_tail` (2+ tails) and
      `vl:broken_tail` (snapped / disconnected tail).
    - **Deformed hands**: rejects `vl:deformed_hands` for clearly twisted or
      mangled hands/fingers.
- **How to start Ollama & run a scan**:
  1. Ensure Ollama is running (`ollama serve` or launch the Ollama tray app;
     verify with `ollama list` showing `huihui_ai/qwen3.5-abliterated:4b`).
  2. In Imervue open **AI Tools → Anime Quality Cull**, choose the folder,
     enable both Layer 1 and Layer 2, click **Test / Detect Models** to confirm
     connection, select `huihui_ai/qwen3.5-abliterated:4b`, choose file handling
     (`Keep in place` / `Copy` / `Move` to `_cull_rejected`), and click
     **Start Screening**.
- **Non-destructive outputs**:
  - Marks flagged images as Imervue `CULL_REJECT` and/or copies/moves them to
    `<folder>_cull_rejected` with `cull_report.txt` and `cull_report.json`.
  - Never deletes original files automatically.

### Optional High-Precision Vision Audit (2×2 Contact-Sheet Batching)
When fine-grained pose/limb/garment screening is needed beyond Stage 1 + WD14:
1. Run **Stage 1 YOLO + WD14 ONNX** first (0 tokens, ~1.15 s/img) to filter out
   automatic contradictions.
2. Pack remaining images into temporary numbered **2×2 contact sheets**
   (`1536×1148` JPEG q90, `#01..#N` banners) inside `scratch/` (read-only on
   originals) and inspect in small batches (~10 sheets / 40 images per batch).
3. **Verified visual rejection checklist** (0% false positives on pilot):
   - Tangled/merged limbs, extra limbs (e.g. 3rd leg), floating disembodied
     hands, **bent-knee/mating-press poses missing lower legs/calves**,
     **limbs or feet clipping/vanishing into the partner's body**, or
     **limbs growing from impossible anatomy** (arms emerging from chest/breasts
     or merging out of hips/thighs).
   - **Male/partner body-orientation or proportion errors** (e.g. headless torso
     lying behind while pelvis penetrates from an incompatible angle, grossly
     oversized/misproportioned male thighs/torso, or awkward full-body/wide-shot
     two-person poses).
   - Back-of-head-only shots wedged between knees with no coherent body/sex
     pose, or cut-off headless/faceless framing.
   - Extra/duplicate tails (2 tails on opposite sides), snapped/misplaced tails
     (growing from upper back/shoulder), **crooked/off-center tail root**, or
     **tail growing from the wrong character** (e.g. out of the male partner's
     buttocks).
   - Cross-section without normal sex scene (**including smooth/non-penetrated
     crotch with a cross-section inset**), mismatched paizuri/oral +
     cross-section, or cross-section + fertilization combined on one image.
   - **Unheld/floating leashes, red strings, or straps** pulling out of frame
     with no hand holding them, bizarre out-of-place background figures,
     distorted finger tangles, or abruptly missing clothing/stocking segments.
4. Separate copies into `passed/` and `rejected/` + report, and **delete all
   temporary contact sheets and scratch scripts** immediately afterward.

## 2. Tight Anime Auto-Censor (`plugins/safety_review`)

Use **AI Tools → Safety Review** (`plugins/safety_review/`) after culling to
mosaic only genitalia, anus, and the narrow intercourse junction.

- **Default mode**: `Anime / Illustration`, `confidence = 0.20`, `padding = 0`,
  `expand_pct = 0` (supports negative shrink `-50% .. +200%`), shape
  `Ellipse (tighter)` (`ELLIPSE_COVER_FRAC = 0.88`).
- **Specialised model routing** (`_detection.py` & `_runner.py`):
  - **Penis / vagina / nipple**: `deepghs/anime_censor_detection`
    (`censor_detect_v1.0_s/model.pt`, pinned SHA `0cf62fd6...`).
  - **Anus**: `krau/anime-body-part-yolo26m` (`v2.1.pt`, class `14`, pinned SHA
    `6272874a...`) — separates `buttocks` (`12`) from `anus` (`14`) so butt
    cheeks stay clean.
  - **EraX**: only used for opt-in `Sexual Act` or offline fallback (with anus
    confidence floor `0.25` and `0.72` center shrink).
- **Junction bridging** (`_censor_core.py`): bridges only the narrow gap seam
  (`_MERGE_GAP_FRAC = 0.25`) instead of unioning full box widths or diagonals.
- **Precise pixel mode**:
  - Uses native `r.masks` automatically when a custom YOLO-seg `.pt` is loaded.
  - Otherwise runs FastSAM once and unions segments `>= 80%` contained inside
    each box (keeps multi-part diagonal anatomy whole while excluding eyes /
    faces extending outside), rejecting masks with fill `> 85%` or `< 5%`.

### Hybrid 4-Pixel Tight Mosaic + Visual Miss-Patching Runbook
Automatic detectors (`ELLIPSE_COVER_FRAC = 0.88` + YOLO boxes) can still leave
glans tips, cross-section shafts, narrow occluded crotch slits, rear-view
anuses, or POV oral junctions under-censored. When zero-miss 4-pixel mosaic
(`block_size = 4`) is required:

1. **Auto-censor pass (read-only on originals)**: run `safety_review` with
   `block_size = 4`, `padding = 0`, `expand_pct = 0`, `confidence = 0.20`,
   `mode = anime`, `shape = ellipse`, writing copies to a separate output
   folder.
2. **Strict visual miss-audit rules** (inspect every post-censor image on
   high-res contact sheets; flag ANY miss):
   - **Any exposed lower genitalia / crotch junction**: MUST censor every
     visible vulva, labia, penis, scrotum, anus, or **narrow intercourse
     contact slit**, including thin slivers partially occluded by thighs,
     panties/skirt hems, or the partner's body.
   - **Oral sex (`fellatio` / `deepthroat` / `cunnilingus`)**: MUST censor the
     **mouth-genital contact junction** and any visible shaft/glans/scrotum
     entry point, including POV framings where a foreground belly or thighs
     hide most of the shaft and leave only the mouth-groin seam under the chin.
   - **Cross-section insets**: MUST achieve **100% continuous coverage** from
     the glans tip and left/right rims all the way down the **entire tilted
     penis shaft** to the clothing/frame boundary (never leave a small patch on
     the glans with an uncensored lower shaft).
   - **Rear-view / anal scenes**: MUST cover exposed anus and any visible
     vulva/penis/intercourse seam.
   - **Zero-spillover boundary**: NEVER censor breasts, nipples, faces, eyes,
     cheeks, noses, buttocks, thighs, skirt ruffles, or uterus/cervix interior
     above the glans.
3. **0–100 coordinate-grid + green mosaic-coverage pinpoint patching**:
   - Because `block_size = 4` on smooth flat-color anime skin can look subtle
     to the eye, tint already-mosaicked pixels neon green (by detecting
     periodic 4px horizontal+vertical nearest-neighbor step seams) and overlay
     a strictly aligned 0–100 coordinate grid (10-unit major / 5-unit minor, or
     zoomed 2-unit crop grids for narrow slits) on the same sheet. Uncensored
     slits, oral junctions, anuses, and shafts then stand out with zero green
     and zero false positives.
   - Apply tight `ellipse` (`[x1, y1, x2, y2]`) for glans/anus/oral junctions
     and multi-point diagonal `poly` (`[[x, y], ...]`) for tilted shafts or
     narrow diagonal crotch seams between fabric edges, using `block_size = 4`
     (`BILINEAR` downscale + `NEAREST` upscale composited via binary mask).
4. **Full post-patch verification & cleanup**:
   - Visually verify patched images (and re-audit the full set when strict
     coverage rules are updated) to confirm zero misses and zero spillover.
   - Delete all temporary contact sheets, grid overlays, verification crops,
     and scratch scripts immediately afterward.

## 3. Safe Real-Data Testing Procedure

Whenever evaluating changes against real image folders:

1. **Never modify or run directly on the original folder.** Copy a small sample
   into the session scratch directory first.
2. Run evaluation and visually inspect censored / flagged copies.
3. Verify GPU offload and VRAM if testing Stage 2:
   ```powershell
   & "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" ps
   nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv
   ```
4. **Delete all copied sample images, debug renders, and temporary weights**
   (including any `FastSAM-s.pt` dropped in the workspace root) when finished.

## 4. Verification Gates

Before finishing any change to either plugin:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_anime_cull.py tests/test_safety_review_core.py tests/test_safety_review_revision.py tests/test_safety_review_runner_parity.py tests/test_plugin_audit.py tests/test_plugin_translations_defined.py tests/test_code_size_limits.py tests/test_no_silent_suppress.py -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m bandit -c pyproject.toml -r plugins/safety_review/ plugins/anime_cull/
```
