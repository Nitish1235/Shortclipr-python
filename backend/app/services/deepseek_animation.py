"""Topic-first, thinking-enabled DeepSeek compiler for pure Canvas 2D films."""
from __future__ import annotations

import asyncio
import base64
import copy
import json
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

from ..core.config import LUNA_MODEL, Settings
from .animation_contracts import (
    ASPECT_LOGICAL,
    MAX_FILM_SOURCE,
    MAX_SHARED_SOURCE,
    MAX_SHOT_SOURCE,
    _mask_js_comments_and_strings,
    analyze_mechanism_motion,
    extract_shared_draw_helpers,
    extract_shared_function_signatures,
    find_unresolved_film_draw_helpers,
    replace_shared_draw_helpers,
    validate_generated_fragment,
    validate_scene_plan,
    validate_visual_bible,
)
from .art_direction import build_art_direction, format_art_direction, validate_art_direction
from .sequence_continuity import (
    drop_unsupported_accents,
    is_frame_accent,
    link_scene_sequence,
    prop_size_factor,
    sequence_prompt,
)
from .shot_design_contracts import build_visual_continuity_contract
from .character_rig import (
    EXPRS as RIG_EXPRS,
    POSES as RIG_POSES,
    build_rig_function,
    character_kind,
    normalize_acting,
    normalize_rig,
    rig_runtime_reference,
    speech_track,
)
from .storytelling import film_topic
from .visual_languages import (
    build_language_prompt_pack,
    infer_visual_language_from_topic,
    normalize_content_mode,
    normalize_layout_type,
    normalize_visual_language,
)
from .style_registry import extract_caption_style
from .video_formats import apply_format_prompt_override, resolve_video_format

logger = logging.getLogger(__name__)


async def _gather_cancel_on_error(*coroutines):
    """Cancel sibling generation calls immediately when one fails or is cancelled."""
    tasks = [asyncio.create_task(coro) for coro in coroutines]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


def required_shot_helpers(
    scene: dict[str, Any],
    reusable_envs: dict[str, dict[str, Any]],
    reusable_chars: dict[str, dict[str, Any]],
    reusable_props: dict[str, dict[str, Any]],
) -> list[tuple[str, str, str]]:
    """Return (kind, id, fn_name) for reusable drawings this shot must show."""
    required: list[tuple[str, str, str]] = []
    eid = str(scene.get("environment") or "").strip()
    if eid in reusable_envs:
        required.append(("env", eid, reusable_envs[eid]["fn_name"]))
    for cid in scene.get("characters") or []:
        cid = str(cid or "").strip()
        if cid in reusable_chars:
            required.append(("char", cid, reusable_chars[cid]["fn_name"]))
    for pid in scene.get("props") or []:
        pid = str(pid or "").strip()
        if pid in reusable_props:
            required.append(("prop", pid, reusable_props[pid]["fn_name"]))
    return required


def missing_shot_helpers(body: str, required: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    masked = _mask_js_comments_and_strings(body or "")
    missing: list[tuple[str, str, str]] = []
    for item in required:
        if not re.search(rf"(?<![\w$.]){re.escape(item[2])}\s*\(", masked):
            missing.append(item)
    return missing


def ensure_shot_draws_subjects(
    body: str,
    scene: dict[str, Any],
    required: list[tuple[str, str, str]],
    width: int,
    height: int,
) -> str:
    """Keep the planned place and subjects visible even if the shot coder omitted them."""
    missing = missing_shot_helpers(body, required)
    if not missing:
        return body
    anchors = scene.get("entry_anchors") if isinstance(scene.get("entry_anchors"), dict) else {}
    prefix: list[str] = []
    suffix: list[str] = []
    char_slot = 0
    shot_chars = [str(c).strip() for c in (scene.get("characters") or []) if str(c).strip()]
    for kind, item_id, fn_name in missing:
        anchor = anchors.get(item_id) if isinstance(anchors.get(item_id), dict) else {}
        if kind == "env":
            prefix.append(f"{fn_name}(g, absoluteTime, env, {{ panX: 0, panY: 0 }});")
            continue
        if kind == "char":
            default_x = 0.5 if len(shot_chars) <= 1 else (0.34 if char_slot == 0 else 0.66)
            x = round(width * max(0.18, min(0.82, float(anchor.get("x", default_x)))))
            y = round(height * max(0.42, min(0.78, float(anchor.get("y", 0.72)))))
            scale = round(max(0.7, min(1.35, float(anchor.get("scale", 1.0)))), 2)
            suffix.append(
                f"{fn_name}(g, {x}, {y}, {{ t: t, scale: {scale}, facing: 1, showShadow: true }});"
            )
            char_slot += 1
            continue
        default_x = 0.5 if not shot_chars else 0.7
        x = round(width * max(0.18, min(0.82, float(anchor.get("x", default_x)))))
        y = round(height * max(0.28, min(0.7, float(anchor.get("y", 0.5)))))
        scale = round(max(0.6, min(1.4, float(anchor.get("scale", 1.0)))), 2)
        suffix.append(f"{fn_name}(g, {x}, {y}, {{ t: t, scale: {scale}, progress: 0 }});")
    parts: list[str] = []
    if prefix:
        parts.append("// Required place for this shot\n" + "\n".join(prefix))
    if body:
        parts.append(body)
    if suffix:
        parts.append("// Required subjects for this shot\n" + "\n".join(suffix))
    return "\n".join(parts)


_TOOLKIT_REFERENCE = """
CORE RUNTIME PRIMITIVES (pre-loaded globals — NEVER redefine them):
0. StudioKit & StudioCam (visual-language backdrops and optional diagram widgets — use widgets only when this shot's layout calls for them):
   - StudioKit.backdrop(g, env, t, lang, palette) — 14 studio worlds: 'cosmos', 'editorial', 'cartoon_world', 'isometric', 'paper_cutout', 'whiteboard', 'blueprint_schematic', 'tech_glass', 'comic_pop', 'noir_documentary', 'anatomical_bio', 'retro_pixel_arcade', 'minimal_kinetic_type', 'storybook_myth'
   - StudioKit.roomBackdrop(g, env, t, 'cozy_living_room'|'night_bedroom'|'sunny_park') — illustrated cartoon interiors/outdoors (floor at y = env.H * 0.72)
   - StudioKit.sphere3D(g, x, y, r, { litColor, midColor, darkColor, rimColor, outerGlow, drawSurface }) | StudioKit.glowRing(g, x, y, rx, ry, tilt, t, { pass:'back'|'front', innerColor, midColor, outerColor }) | StudioKit.warpedGrid(g, env, t, wells, opts)
   - StudioKit.bezelDial(g, x, y, r, { handMin, handSec, accent }) | StudioKit.lineChart(g, x, y, w, h, seriesList, progress, opts) | StudioKit.flowArrow(g, p0, cp, p1, progress, opts)
   - StudioKit.isoProj(ix, iy, iz, ox, oy, scale) | StudioKit.isoBox(g, ix, iy, iz, w, d, h, ox, oy, scale, color)
   - StudioKit.paperWave(g, env, yBase, amp, freq, phase, color) | StudioKit.styledPath(g, svgD, x, y, scale, { mode:'fill'|'paper'|'cad'|'ink_reveal', color, ink, progress })
   - StudioKit.watercolorWash(g, x, y, rx, ry, color, alpha, seed) | StudioKit.highlighterSweep(g, x, y, w, h, progress, color) | StudioKit.dimensionLine(g, x1, y1, x2, y2, label, color)
   - StudioKit.comicBurst(g, x, y, r, text, opts) | StudioKit.dossierCard(g, x, y, w, h, { rot, stamp, kicker, value, subtitle }) | StudioKit.redString(g, p0, p1, sag)
   - StudioKit.speechBubble(g, x, y, text, { w, tailDir }) | StudioKit.pixelSprite(g, gridRows, x, y, pxSize, paletteMap) | StudioKit.pixelBar(g, x, y, w, h, progress, color, label)
   - StudioKit.studioCard(g, x, y, w, h, { theme:'dark'|'editorial', accent, kicker, value, subtitle, progress }) & StudioKit.titleBanner(g, env, title, subtitle, opts) — ALWAYS auto-fit & auto-clamp; draw OUTSIDE StudioCam.apply!
   - StudioKit.calloutLabel(g, targetX, targetY, labelX, labelY, text, { progress, accent }) — crisp mobile-readable 2-4 word pointer label with glowing anchor dot & animated leader line (auto-clamped!)
   - StudioKit.messagePopup / chatBubble / notifyChip / colorCallout — draw only when this shot lists the matching tagged SCENE_OBJECT; otherwise leave them unused
   - StudioKit.compareBars(g, x, y, w, h, [{ label, valueText, ratio, color }], progress) — crisp Kurzgesagt/Vox side-by-side animated bar & number comparison card (auto-clamped!)
   - StudioKit.cutawayLens(g, x, y, r, (g, R) => { /* draw magnified/cross-section interior centered at (0,0) */ }, { rimColor, bg, label, progress }) — circular cutaway viewport, ONLY for `labeled_cutaway`/`zoom_reveal` shots and never over a character
   - StudioKit.flowNode(g, x, y, w, h, { step, title, subtitle, accent, drawIcon, progress }) — sleek numbered Cause -> Effect / Process node card with icon medallion (auto-clamped!)
   - StudioCam.apply(g, env, { x: panX, y: panY, zoom, rot }, depth, (g) => { ... }) — panX=0, panY=0 is zero pan; drawing coords inside callback are ALWAYS full canvas pixels (0..W, 0..H, center is W/2, H/2)!
1. Ease (timing curves):
   - Ease.clamp(x, a, b), Ease.seg(t, a, b), Ease.lerp(a, b, u), Ease.lerpPt(p, q, u)
   - Ease.inOut(u), Ease.out(u), Ease.in(u), Ease.outCubic(u), Ease.inOutCubic(u), Ease.outBack(u), Ease.outExpo(u), Ease.back(u), Ease.elastic(u), Ease.bump(t, a, dur), Ease.pop(t, at, dur)
   (NEVER call bare mix() — use Ease.lerp(a, b, u).)
2. Motion (deterministic math, sprite caching & 2.5D compositing):
   - Motion.rng(seed) -> deterministic PRNG fn returning [0, 1)
   - Motion.noise1(seed, x) -> smooth deterministic noise in [-1, 1] (great for subtle handheld camera drift!)
   - Motion.keys(frames, t, Ease.inOut) -> multi-keyframe interpolation [[t0, v0], [t1, v1], ...]
   - Motion.sprite(key, { x, y, w, h }, env.k, (g) => { /* paint complex static layer once */ }).draw(g) -> offscreen high-res cache so rich layered backgrounds/textures render at 30 FPS!
   - Motion.layer(env, name, (g) => { ... }) + Motion.drawLayer(g, env, canvas) -> offscreen compositing for clean wipes/transitions
   - Motion.quad(g, srcCanvas, [tl, tr, br, bl], 8) -> 2.5D perspective cards, tilted planes, page flips!
3. MotionFX (STUDIO KINETIC MOTION & MAGIC-MOVE CONTINUITY — CRITICAL COORDINATE RULES!):
   - **PREFERRED MAGIC MOVE (`MotionFX.glide`) — ZERO DOUBLE-TRANSFORM BUGS:**
     `const p = MotionFX.glide(t, [[0, x0, y0, scale0, rot0], [triggerT, x1, y1, scale1, rot1]], { arc: 0.14 });`
     `drawChar_<id>(g, p.x, p.y, { ...acting, scale: p.scale, t });` or `g.save(); g.translate(p.x, p.y); g.rotate(p.rot); g.scale(p.scale, p.scale); /* draw object at (0,0) */ g.restore();`
     (NEVER pass `p.x, p.y` to a helper that is also inside `g.translate(p.x, p.y)` — that doubles coordinates and pushes objects off-screen!)
   - MotionFX.popIn(g, t, at, (g) => { /* draw object centered at (0, 0) */ }, { x, y, scale=1, dur=0.36, overshoot=1.55, ringColor, ringMaxR=140, sparks=true, shadowW })
     -> IMPORTANT: `popIn` ALREADY translates to `(x, y)` and scales by `scale`! Inside its callback ALWAYS draw around `(0, 0)` at scale 1!
   - MotionFX.slamIn(g, t, at, (g) => { /* draw object centered at (0, 0) */ }, { x, y, scale=1, dropH=260, fallDur=0.20, ringColor, dust=true, shadowW }) + MotionFX.slamShake(t, at + 0.20, amp=9, dur=0.28)
     -> IMPORTANT: `slamIn` ALREADY translates to `(x, y)` and scales! Inside its callback ALWAYS draw around `(0, 0)`! (Reserve for `is_peak_accent: true`!)
   - MotionFX.focusDim(g, env, cx, cy, r=240, amount=0.48, { rimColor }) -> soft spotlight scrim that dims surroundings and locks viewer focus!
   - MotionFX.shockwave(g, x, y, t, at, { color, r0=20, maxR=180, dur=0.45, lineWidth=7, sparks=true })
   - MotionFX.breathe(t, { rate=2.1, phase=0, ampY=6, ampScale=0.016, ampRot=0.012 }) -> { dy, scaleX, scaleY, rot, glowAlpha } — NOTE: `scaleX`/`scaleY` are ALREADY centered at `1.0` (pass `g.scale(b.scaleX, b.scaleY)` directly, NEVER `1 + b.scaleX`!)
   - MotionFX.dynamicShadow(g, x, y, w, h, lift=0, { alpha=0.28 }) -> grounded contact shadow that shrinks/softens as lift increases!
   - MotionFX.splitReveal(g, t, at, leftFn, rightFn, coreFn, { x, y, spread=130, dur=0.55 }) -> cutaway outer-shell split revealing an animated core (callbacks draw around local `(0, 0)`)!
   - MotionFX.staggerProgress(t, idx, start=0, step=0.09, dur=0.34) -> { raw, ease, pop, visible } for domino-cascade reveals!
   - MotionFX.cinemaFrame(g, env, t, { lightColor, lightX, lightY, lightAlpha=0.16, vignette=0.24 }) -> subtle directional light + cinema vignette finish!
4. ShortcliprStyles (lighting, shaders, explainers & FX):
   - ShortcliprStyles.palette(styleId), ShortcliprStyles.backdrop(g, styleId, env, t)
   - ShortcliprStyles.shadedShape(g, traceFn, { fill, stroke, lineWidth, shadowBlur, shadowY, highlight, innerShadow })
   - ShortcliprStyles.clayShape(g, traceFn, opts), ShortcliprStyles.paperLayer(g, traceFn, opts)
   - ShortcliprStyles.glow(g, x, y, r, color, alpha), ShortcliprStyles.lightBeam(g, x0, y0, x1, y1, r0, r1, color, alpha)
   - ShortcliprStyles.particles(g, seed, count, t, box, { color, minR, maxR, speed, mode: 'drift'|'rise'|'fall'|'sparkle'|'stream', alpha })
   - ShortcliprStyles.spring(t, start, stiffness=180, damping=14), ShortcliprStyles.cameraRig(g, env, { cx, cy, zoom, rotation, shake, t })
   - ShortcliprStyles.flowPath(g, pts, t, { color, width, dash, pulseColor, speed }), ShortcliprStyles.strokeReveal(g, pts, u, opts)
   - ShortcliprStyles.zoomLens(g, x, y, r, drawInsideFn, opts), ShortcliprStyles.calloutBracket(g, x0, y0, x1, y1, u, opts)
   - ShortcliprStyles.impactShake(g, amp, t), ShortcliprStyles.impactFlash(g, env, u, color), ShortcliprStyles.smearStreak(g, x0, y0, x1, y1, opts)
   - ShortcliprStyles.glassCard(g, x, y, w, h, opts), ShortcliprStyles.animatedChart(g, x, y, w, h, data, u, opts)
5. DrawGrammar & STAGE_GEO:
   - DrawGrammar.inkPath, DrawGrammar.celShape (zero g.clip!), DrawGrammar.halftone, DrawGrammar.crosshatch, DrawGrammar.squashStretch, DrawGrammar.smearTrail, DrawGrammar.speedLines, DrawGrammar.driftParticles, DrawGrammar.energyAura.
   - STAGE_GEO.W, STAGE_GEO.H, STAGE_GEO.safeCaptionY (keep hero focal visuals cleanly above safeCaptionY).
   - `const f = STAGE_GEO.frameChar(shotScale)` -> `{ y, scale, showShadow }` for grounding characters. Do not use it for objects or diagrams.
""".strip() + "\n" + rig_runtime_reference()

_ACCENT_KIT = {
    "popup": "messagePopup",
    "chat": "chatBubble",
    "notify": "notifyChip",
    "color": "colorCallout",
}


def frame_accent_prompt(scene_objects: Any) -> str:
    """Tell the shot compiler which kit drawing to use for tagged scene objects."""
    lines: list[str] = []
    for item in scene_objects or []:
        text = str(item or "").strip()
        if not is_frame_accent(text):
            continue
        tag, _, body = text.partition(":")
        fn = _ACCENT_KIT.get(tag.strip().lower())
        if not fn:
            continue
        label = body.strip() or text
        lines.append(
            f"- `{text}` → `StudioKit.{fn}(g, x, y, {json.dumps(label, ensure_ascii=False)}, {{ progress }})`"
        )
    if not lines:
        return ""
    return "FRAME ACCENTS (draw large enough to read; keep clear of the subject and captions):\n" + "\n".join(lines) + "\n"


_CRAFT_REFERENCE_SNIPPET = """
STUDIO 2D ANIMATION CRAFT (BOLD, LUMINOUS, LIVING CINEMA — NEVER TINY DOTS IN AN EMPTY VOID!):
1. BOLD HERO PRESENCE & LUMINOUS FIGURE-GROUND CONTRAST:
   - Hero subjects MUST command the mobile frame (340-480px wide/tall at scale 1.0 — immediately readable at phone size!). NEVER draw timid 80px objects lost in 85% empty dark fog!
   - A full frame is a place: far plane, midground landmark, and a near edge. The hero is not alone on a gradient. Keep the highest contrast on the hero. Put texture and smaller shapes at the frame edges. Leave a quiet pool around the subject so the action reads. A close-up, extreme close-up, or macro fills the frame with the subject. A table, list, chart, map, diagram, or shape shot fills the frame with that structure instead of extra scenery.
   - Paint rich high-contrast hero forms: vivid saturated base fills, bright luminous rim highlights (`#fff7d6` / `#ffffff` at 0.65-0.90 alpha), strong specular glow (`ShortcliprStyles.glow`), deep shadow planes, and clear silhouette separation from the atmospheric backdrop.
2. CONTRAST & RESTRAINT IN MOTION:
   - Keep 75% of motion smooth, weighted, and deliberate (`MotionFX.glide`, `MotionFX.popIn`, `MotionFX.breathe`, `MotionFX.focusDim`, `MotionFX.staggerProgress`, gentle `cameraRig` drift).
   - Reserve loud impact effects (`MotionFX.slamIn`, `MotionFX.slamShake`, crash-zoom, `impactFlash`) ONLY when `is_peak_accent` is true!
3. PROGRESSIVE DISCLOSURE + WORD-SYNCED MAGIC MOVE:
   - Open with the subject visible and already alive, then trigger a **clear, unmistakable visual change** right on `TRIGGER_T` (a character reaction, an object transforming, a glide, or a reveal)!
   - Use `const p = MotionFX.glide(t, [[0, x0, y0, s0, r0], [triggerT, x1, y1, s1, r1]])` and apply `p` exactly once — NEVER double-translate!
4. LIVING PAINTING MICRO-MOTION & DETERMINISM:
   - Every frame feels alive: subtle camera breathing (`Motion.noise1`), drifting ambient motes, light shimmer, and `MotionFX.cinemaFrame` polish.
   - Always pair `g.save()`/`g.restore()`. NEVER use `Math.random`, `Date`, `performance`, `window`, `document`, `fetch`, `eval`, `g.filter`, `g.clip()` inside character faces, or bare `mix()`.
""".strip()


class DeepSeekAnimationCompiler:
    """Compiles a Visual Bible + Storyboard into cohesive, pure Canvas 2D films."""

    def __init__(self, settings: Settings):
        self.model = LUNA_MODEL
        self.max_output_tokens = settings.DEEPSEEK_MAX_OUTPUT_TOKENS
        self.max_parallel_shots = max(1, min(8, settings.DEEPSEEK_MAX_PARALLEL_SHOTS))
        self.enable_thinking = True
        self.shared_reasoning_effort = "low"
        self.client = (
            AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=360.0,
                max_retries=2,
            )
            if settings.OPENAI_API_KEY else None
        )
        self.node = os.getenv("NODE_BINARY", shutil.which("node") or "")
        self.validator_script = self._resolve_validator_script()

    @staticmethod
    def _resolve_validator_script() -> Path | None:
        candidates = [
            Path(os.getenv("DRAWN_BY_CODE_ROOT", "/app/drawn_by_code")) / "engine" / "validate-scene.mjs",
            Path(__file__).resolve().parents[2] / "drawn_by_code" / "engine" / "validate-scene.mjs",
        ]
        for path in candidates:
            if path.is_file():
                return path
        return None

    @staticmethod
    def validate_compiled_program(program: dict[str, Any]) -> None:
        """Validate cached and freshly compiled programs for structural and safety integrity."""
        if not isinstance(program, dict):
            raise ValueError("Animation program must be an object")
        source = program.get("scene_js")
        if not isinstance(source, str) or not source:
            raise ValueError("Animation program is missing scene_js")

        bundle = program.get("repair_bundle")
        if bundle is None:
            return
        if not isinstance(bundle, dict):
            raise ValueError("Animation repair_bundle must be an object when present")
        shared_js = bundle.get("shared_js")
        shots = bundle.get("shots")
        duration = bundle.get("duration")
        logical = bundle.get("logical")
        style_id = bundle.get("style_id")
        if (
            not isinstance(shared_js, str)
            or not isinstance(shots, list)
            or not shots
            or isinstance(duration, bool)
            or not isinstance(duration, int)
            or not isinstance(logical, list)
            or len(logical) != 2
            or not all(isinstance(v, int) and not isinstance(v, bool) for v in logical)
            or not isinstance(style_id, str)
        ):
            raise ValueError("Animation repair bundle is incomplete or malformed")

        for shot in shots:
            if (
                not isinstance(shot, dict)
                or isinstance(shot.get("index"), bool)
                or not isinstance(shot.get("index"), int)
                or isinstance(shot.get("start_frame"), bool)
                or not isinstance(shot.get("start_frame"), int)
                or isinstance(shot.get("end_frame"), bool)
                or not isinstance(shot.get("end_frame"), int)
                or not isinstance(shot.get("name"), str)
                or not isinstance(shot.get("draw_body"), str)
            ):
                raise ValueError("Animation repair bundle contains an invalid shot")

        DeepSeekAnimationCompiler.validate_source(source, duration, logical)

    async def _code_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        token_limit: int,
        label: str = "animation fragment",
        enable_thinking: bool = True,
        reasoning_effort: str | None = None,
        images: list[tuple[bytes, str]] | None = None,
        image_detail: str = "high",
    ) -> str:
        """Generate raw JavaScript (optionally multimodal Vision-to-Code); strips markdown fences cleanly."""
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        request_started = asyncio.get_running_loop().time()
        user_content: Any = user_prompt
        if images:
            parts: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
            for img_bytes, mime_type in images:
                encoded = base64.b64encode(img_bytes).decode("ascii")
                parts.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime_type};base64,{encoded}",
                        "detail": image_detail,
                    },
                })
            user_content = parts

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "max_completion_tokens": token_limit,
            "reasoning_effort": (reasoning_effort or self.shared_reasoning_effort) if enable_thinking else "none",
        }

        response = None
        for attempt in range(3):
            try:
                response = await self.client.chat.completions.create(**kwargs)
                break
            except Exception as api_err:
                status_code = getattr(api_err, "status_code", None)
                err_str = str(api_err)
                if "reasoning_effort" in err_str and "reasoning_effort" in kwargs:
                    logger.warning(
                        "openai.animation.reasoning_effort_fallback",
                        extra={"label": label, "error": err_str[:300]},
                    )
                    kwargs.pop("reasoning_effort", None)
                    response = await self.client.chat.completions.create(**kwargs)
                    break
                is_transient = status_code in {429, 500, 502, 503, 504} or any(
                    tok in err_str for tok in ("Error code: 504", "Error code: 502", "Error code: 503", "Gateway Timeout")
                )
                if is_transient and attempt < 2:
                    delay_s = 3.0 * (attempt + 1)
                    logger.warning(
                        "openai.animation.transient_retry",
                        extra={"label": label, "attempt": attempt + 1, "delay_s": delay_s, "error": err_str[:240]},
                    )
                    await asyncio.sleep(delay_s)
                    continue
                raise
        latency_ms = round((asyncio.get_running_loop().time() - request_started) * 1000)
        choice = response.choices[0] if response.choices else None
        message = choice.message if choice else None
        raw = (message.content or "").strip() if message else ""
        usage = response.usage
        prompt_details = getattr(usage, "prompt_tokens_details", None)
        completion_details = getattr(usage, "completion_tokens_details", None)
        finish_reason = getattr(choice, "finish_reason", None)
        logger.info("deepseek.animation.response", extra={
            "model": self.model,
            "label": label,
            "thinking_enabled": enable_thinking,
            "reasoning_effort": kwargs.get("reasoning_effort", "none"),
            "latency_ms": latency_ms,
            "finish_reason": finish_reason,
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "prompt_cache_hit_tokens": getattr(prompt_details, "cached_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "reasoning_tokens": getattr(completion_details, "reasoning_tokens", None),
            "total_tokens": getattr(usage, "total_tokens", None),
            "content_chars": len(raw),
        })
        if not raw:
            raise RuntimeError(f"DeepSeek returned empty JavaScript for {label}")
        if finish_reason == "length":
            raise RuntimeError(f"OpenAI truncated JavaScript for {label} (hit max_completion_tokens={token_limit})")
        fenced = re.search(r"```(?:javascript|js)?\s*\n([\s\S]*)\n```", raw, re.IGNORECASE)
        if fenced:
            raw = fenced.group(1).strip()
        elif raw.startswith("```"):
            raw = re.sub(r"^```(?:javascript|js)?\s*", "", raw, flags=re.IGNORECASE)
            raw = re.sub(r"\s*```$", "", raw).strip()
        # Strip any leftover standalone markdown fence lines (a stray ``` parses as `` + unclosed ` in JS!).
        raw = re.sub(r"(?m)^\s*```[a-zA-Z0-9_-]*\s*$", "", raw)
        raw = re.sub(r"^\s*</?[a-zA-Z_][a-zA-Z0-9_-]*[^>]*>\s*", "", raw)
        raw = re.sub(r"\s*</?[a-zA-Z_][a-zA-Z0-9_-]*[^>]*>\s*$", "", raw)
        raw = re.sub(r"(?m)^\s*</?[a-zA-Z_][a-zA-Z0-9_-]*[^>]*>\s*$", "", raw).strip()
        return raw

    async def _run_local_js_validation(self, source: str) -> str | None:
        """Run Node syntax + Acorn/eslint-scope AST linker + VM preflight if Node is available."""
        if not self.node or not shutil.which(self.node):
            return None
        work = Path(tempfile.mkdtemp(prefix="shortclipr-link-"))
        try:
            scene_file = work / "scene.js"
            scene_file.write_text(source, encoding="utf-8")

            syntax = await asyncio.create_subprocess_exec(
                self.node, "--check", str(scene_file),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(syntax.communicate(), timeout=20)
            if syntax.returncode != 0:
                return "JavaScript syntax error:\n" + stderr.decode(errors="replace")[-1200:]

            if self.validator_script and self.validator_script.is_file():
                linker = await asyncio.create_subprocess_exec(
                    self.node, str(self.validator_script), str(scene_file),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                stdout, _ = await asyncio.wait_for(linker.communicate(), timeout=20)
                if linker.returncode != 0:
                    return "JavaScript linker error:\n" + (stdout or b"").decode(errors="replace")[-1400:]
            return None
        finally:
            shutil.rmtree(work, ignore_errors=True)

    @staticmethod
    def _shot_visual_context(visual_bible: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any]:
        """Send each shot only the visual-bible entities it actually uses."""
        character_ids = set(scene.get("characters") or [])
        prop_ids = set(scene.get("props") or [])
        environment_id = scene.get("environment")
        mechanism_ids = {item.get("mechanism_id") for item in scene.get("mechanism_actions", [])}
        mechanisms = [
            item for item in visual_bible.get("mechanisms", [])
            if item.get("id") in mechanism_ids
        ]
        mechanism_prop_ids = {
            component.get("prop_id")
            for mechanism in mechanisms
            for component in mechanism.get("components", [])
        }
        prop_ids.update(mechanism_prop_ids)
        return {
            "style_id": visual_bible["style_id"],
            "style_notes": visual_bible.get("style_notes", ""),
            "visual_direction": visual_bible.get("visual_direction", {}),
            "characters": [
                item for item in visual_bible.get("characters", [])
                if item.get("id") in character_ids
            ],
            "props": [
                item for item in visual_bible.get("props", [])
                if item.get("id") in prop_ids
            ],
            "environments": [
                item for item in visual_bible.get("environments", [])
                if item.get("id") == environment_id
            ],
            "mechanisms": mechanisms,
        }

    @staticmethod
    def _extract_shared_constants(shared_js: str) -> str:
        """Extract top-level uppercase layout/palette constants (e.g. STAGE, PALETTE) for parallel shots."""
        masked = _mask_js_comments_and_strings(shared_js)
        depth = 0
        brace_depth = [0] * (len(masked) + 1)
        for index, char in enumerate(masked):
            brace_depth[index] = depth
            if char == "{":
                depth += 1
            elif char == "}":
                depth = max(0, depth - 1)

        blocks: list[str] = []
        pattern = re.compile(r"\b(?:const|let|var)\s+([A-Z][A-Z0-9_]{1,40})\s*=")
        for match in pattern.finditer(masked):
            if brace_depth[match.start()] != 0:
                continue
            # Scan forward to the terminating top-level semicolon or newline after balanced braces/parens.
            b_depth = 0
            p_depth = 0
            k_depth = 0
            end = None
            for pos in range(match.end(), len(masked)):
                ch = masked[pos]
                if ch == "{":
                    b_depth += 1
                elif ch == "}":
                    b_depth = max(0, b_depth - 1)
                elif ch == "(":
                    p_depth += 1
                elif ch == ")":
                    p_depth = max(0, p_depth - 1)
                elif ch == "[":
                    k_depth += 1
                elif ch == "]":
                    k_depth = max(0, k_depth - 1)
                elif b_depth == 0 and p_depth == 0 and k_depth == 0 and ch == ";":
                    end = pos + 1
                    break
            if end is not None:
                snippet = shared_js[match.start():end].strip()
                if len(snippet) <= 1200:
                    blocks.append(snippet)
        return "\n".join(blocks[:6])

    @staticmethod
    def _build_function_metadata(
        shared_signatures: list[dict[str, str]],
        compiled_shots: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Build function_specs and function_registry from the REAL generated shared_js."""
        specs: list[dict[str, Any]] = []
        registry: list[dict[str, Any]] = []
        for entry in shared_signatures:
            name = entry["name"]
            used_in = sorted({
                shot["index"]
                for shot in compiled_shots
                if re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", shot["draw_body"])
            })
            specs.append({
                "name": name,
                "category": "visual",
                "signature": entry["signature"],
                "purpose": entry["doc"] or f"Shared visual helper {name}",
                "visual_target": entry["doc"] or name,
                "dependencies": [],
                "required_by_shots": used_in,
                "version": 1,
            })
            registry.append({
                "name": name,
                "category": "visual",
                "signature": entry["signature"],
                "purpose": entry["doc"] or f"Shared visual helper {name}",
                "visual_target": entry["doc"] or name,
                "dependencies": [],
                "required_by_shots": used_in,
                "version": 1,
                "source_scope": "shared",
                "static_status": "implementation_validated",
                "runtime_status": "not_render_verified",
            })
        return specs, registry

    @staticmethod
    def _visual_qa_context(
        visual_bible: dict[str, Any],
        scenes: list[dict[str, Any]],
        function_specs: list[dict[str, Any]] | None = None,
        function_registry: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        storyboard_fields = (
            "index", "start_frame", "end_frame", "purpose", "visual_objective",
            "composition", "shot_scale", "camera_position", "depth_layers",
            "focal_entity", "internal_details", "environment_motion", "camera_motion",
            "subject_pose", "subject_micro_motion", "visual_change", "continuity_note",
            "characters", "props", "environment", "mechanism_actions",
        )
        return {
            "visual_bible": visual_bible,
            "storyboard": [
                {key: scene.get(key) for key in storyboard_fields if key in scene}
                for scene in scenes
            ],
            "function_specs": function_specs or [],
            "function_registry": function_registry or [],
        }

    @staticmethod
    def _unwrap_shot_body(body: str, shot_index: int) -> str:
        """If the model wrapped the shot in `function drawShot_N(...) { ... }`, unwrap its body."""
        stripped = body.strip()
        match = re.match(
            rf"^(?:export\s+)?function\s+drawShot_{shot_index}\s*\([^)]*\)\s*\{{([\s\S]*)\}}\s*;?$",
            stripped,
        )
        if match:
            return match.group(1).strip()
        return stripped

    @staticmethod
    def _strip_motion_scene_call(source: str) -> str:
        """Remove any accidental Motion.scene(...) call from generated shared/single-pass JS."""
        masked = _mask_js_comments_and_strings(source)
        match = re.search(r"\bMotion\s*\.\s*scene\s*\(", masked)
        if not match:
            return source
        depth = 1
        end = len(masked)
        for pos in range(match.end(), len(masked)):
            ch = masked[pos]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = pos + 1
                    while end < len(source) and source[end] in " \t;":
                        end += 1
                    break
        return (source[:match.start()] + source[end:]).strip()

    @classmethod
    def _split_single_pass_film(
        cls,
        raw_source: str,
        scenes: list[dict[str, Any]],
        visual_bible: dict[str, Any],
    ) -> tuple[str, list[dict[str, Any]]]:
        """Split a cohesive single-pass film into shared_js and shot draw bodies."""
        cleaned = cls._strip_motion_scene_call(raw_source)
        masked = _mask_js_comments_and_strings(cleaned)
        depth = 0
        brace_depth = [0] * (len(masked) + 1)
        for index, char in enumerate(masked):
            brace_depth[index] = depth
            if char == "{":
                depth += 1
            elif char == "}":
                depth = max(0, depth - 1)

        shot_spans: dict[int, tuple[int, int, str]] = {}
        decl_pattern = re.compile(
            r"(?:\bfunction\s+drawShot_(\d+)\s*\(([^)]*)\)\s*\{|"
            r"\b(?:const|let|var)\s+drawShot_(\d+)\s*=\s*(?:function\s*)?\(([^)]*)\)\s*(?:=>\s*)?\{)"
        )
        for match in decl_pattern.finditer(masked):
            if brace_depth[match.start()] != 0:
                continue
            shot_idx = int(match.group(1) or match.group(3))
            raw_param_str = match.group(2) if match.group(1) is not None else match.group(4)
            b_depth = 1
            body_end = None
            for pos in range(match.end(), len(masked)):
                if masked[pos] == "{":
                    b_depth += 1
                elif masked[pos] == "}":
                    b_depth -= 1
                    if b_depth == 0:
                        body_end = pos + 1
                        while body_end < len(cleaned) and cleaned[body_end] == ";":
                            body_end += 1
                        break
            if body_end is None:
                raise ValueError(f"Single-pass drawShot_{shot_idx} has an unclosed function body")
            if shot_idx in shot_spans:
                raise ValueError(f"Single-pass film defined duplicate drawShot_{shot_idx}")

            raw_params = [p.strip().split("=")[0].strip() for p in raw_param_str.split(",") if p.strip()]
            body = cleaned[match.end():body_end].rstrip(";").rstrip()
            if body.endswith("}"):
                body = body[:-1].strip()
            expected_params = ("g", "t", "env", "absoluteTime")
            aliases = [
                f"const {actual} = {exp};"
                for exp, actual in zip(expected_params, raw_params)
                if actual and actual not in expected_params and re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", actual)
            ]
            if aliases:
                body = "\n".join(aliases) + "\n" + body
            shot_spans[shot_idx] = (match.start(), body_end, body)

        expected_indices = [scene["index"] for scene in scenes]
        missing = [idx for idx in expected_indices if idx not in shot_spans]
        if missing:
            raise ValueError(f"Single-pass film is missing drawShot functions for indices: {missing}")

        # Remove extracted drawShot_N declarations from shared_js in reverse span order.
        shared_js = cleaned
        for start, end, _body in sorted(shot_spans.values(), key=lambda item: item[0], reverse=True):
            shared_js = shared_js[:start] + shared_js[end:]
        shared_js = shared_js.strip()
        if len(shared_js) > MAX_SHARED_SOURCE:
            raise ValueError("Single-pass shared_js exceeds maximum source size")

        compiled_shots: list[dict[str, Any]] = []
        for scene in scenes:
            idx = scene["index"]
            body = shot_spans[idx][2]
            if not body or len(body) > MAX_SHOT_SOURCE:
                raise ValueError(f"Single-pass Shot {idx + 1} source length is outside allowed bounds")
            shot_ctx = cls._shot_visual_context(visual_bible, scene)
            compiled_shots.append({
                "index": idx,
                "start_frame": scene["start_frame"],
                "end_frame": scene["end_frame"],
                "name": str(scene.get("purpose", f"Shot {idx + 1}"))[:80],
                "draw_body": body,
                "mechanism_actions": scene.get("mechanism_actions", []),
                "mechanisms": shot_ctx.get("mechanisms", []),
                "transition_out": str(scene.get("transition_out", "cut")).lower(),
            })
        return shared_js, compiled_shots

    async def _find_syntax_broken_shot(self, compiled_shots: list[dict[str, Any]]) -> int | None:
        """Return the first shot position whose draw_body fails standalone JS syntax parsing."""
        if not self.node or not shutil.which(self.node):
            return None
        payload = json.dumps([
            f"function drawShot_{shot['index']}(g, t, env, absoluteTime) {{\n{shot['draw_body']}\n}}"
            for shot in compiled_shots
        ]).encode("utf-8")
        proc = await asyncio.create_subprocess_exec(
            self.node, "-e",
            "const fs=require('fs'),vm=require('vm');"
            "const arr=JSON.parse(fs.readFileSync(0,'utf8'));"
            "for(let i=0;i<arr.length;i++){try{new vm.Script(arr[i]);}catch(e){console.log(i);process.exit(0);}}",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate(payload)
        out = stdout.decode(errors="replace").strip()
        if out.isdigit():
            pos = int(out)
            if 0 <= pos < len(compiled_shots):
                return pos
        return None

    async def _is_shared_syntax_broken(self, shared_js: str) -> bool:
        """Return True if shared_js fails standalone JS syntax parsing."""
        if not self.node or not shutil.which(self.node):
            return False
        proc = await asyncio.create_subprocess_exec(
            self.node, "-e",
            "const fs=require('fs'),vm=require('vm');"
            "try{new vm.Script(fs.readFileSync(0,'utf8'));}catch(e){console.log('BROKEN');}",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate(shared_js.encode("utf-8"))
        return stdout.decode(errors="replace").strip() == "BROKEN"

    async def _repair_assembled_error(
        self,
        shared_js: str,
        compiled_shots: list[dict[str, Any]],
        error_report: str,
        duration: int,
        logical: list[int],
        style_id: str,
        visual_direction: dict[str, Any] | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Surgically fix a syntax, linker, or VM-preflight runtime error before returning the film."""
        assembled = self._assemble_film(
            shared_js, compiled_shots, duration, logical, style_id, visual_direction,
        )
        lines = assembled.splitlines()

        missing_draw_helpers = find_unresolved_film_draw_helpers(assembled)
        shots_calling_missing = sum(
            1 for shot in compiled_shots
            if any(re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", shot["draw_body"]) for name in missing_draw_helpers)
        )

        target_shot_pos: int | None = None
        is_syntax_error = "JavaScript syntax error" in error_report or "SyntaxError:" in error_report
        if is_syntax_error:
            # Always check shared_js and each drawShot_N in isolation FIRST! An unclosed backtick,
            # quote, comment, or brace in shot N leaks into shot N+1 and causes Node to report
            # a misleading line number inside the innocent downstream shot.
            if await self._is_shared_syntax_broken(shared_js):
                target_shot_pos = None
            else:
                target_shot_pos = await self._find_syntax_broken_shot(compiled_shots)

        if target_shot_pos is None and not is_syntax_error and not (missing_draw_helpers and shots_calling_missing >= 2):
            line_match = re.search(r"line\s+(\d+)|scene\.js:(\d+)|\((\d+):\d+\)", error_report)
            failing_line = (
                int(line_match.group(1) or line_match.group(2) or line_match.group(3))
                if line_match else None
            )
            if failing_line is not None and 1 <= failing_line <= len(lines):
                for idx in range(failing_line - 1, -1, -1):
                    shot_header = re.match(r"^function\s+drawShot_(\d+)\s*\(", lines[idx])
                    if shot_header:
                        shot_idx = int(shot_header.group(1))
                        for pos, shot in enumerate(compiled_shots):
                            if shot["index"] == shot_idx:
                                target_shot_pos = pos
                                break
                        break
                    if lines[idx].startswith("Motion.scene("):
                        break
            if target_shot_pos is None and failing_line is None:
                shot_idx_match = re.search(r'"shot_index"\s*:\s*(\d+)|drawShot_(\d+)', error_report)
                if shot_idx_match:
                    shot_idx = int(shot_idx_match.group(1) or shot_idx_match.group(2))
                    for pos, shot in enumerate(compiled_shots):
                        if shot["index"] == shot_idx:
                            target_shot_pos = pos
                            break
            if target_shot_pos is None:
                target_shot_pos = await self._find_syntax_broken_shot(compiled_shots)

        snippet_blocks: list[str] = []
        seen_lines: set[int] = set()
        for m in re.finditer(r"(?:scene\.js:|line\s+)(\d+)", error_report):
            ln = int(m.group(1))
            if ln in seen_lines or not (1 <= ln <= len(lines)):
                continue
            seen_lines.add(ln)
            lo = max(1, ln - 3)
            hi = min(len(lines), ln + 3)
            excerpt = "\n".join(
                f"{'>' if i == ln else ' '} {i:4d} | {lines[i - 1]}"
                for i in range(lo, hi + 1)
            )
            snippet_blocks.append(f"Context around scene.js:{ln}:\n{excerpt}")
            if len(snippet_blocks) >= 3:
                break
        enriched_error = (
            error_report + "\n\nFAILING SOURCE CONTEXT:\n" + "\n\n".join(snippet_blocks)
            if snippet_blocks else error_report
        )

        shared_sigs = extract_shared_function_signatures(shared_js)
        sig_block = "\n".join(
            f"- {item['signature']}" + (f"  // {item['doc']}" if item["doc"] else "")
            for item in shared_sigs
        ) or "(none)"
        shared_constants = self._extract_shared_constants(shared_js)
        constants_block = f"\nSHARED CONSTANTS:\n{shared_constants}\n" if shared_constants else ""

        if target_shot_pos is not None:
            shot = compiled_shots[target_shot_pos]
            repair_prompt = f"""
Fix the JavaScript error in drawShot_{shot['index']}.

ERROR TO FIX:
{enriched_error}

AVAILABLE SHARED FUNCTIONS:
{sig_block}
{constants_block}
{_TOOLKIT_REFERENCE}

CURRENT BROKEN BODY OF drawShot_{shot['index']}(g, t, env, absoluteTime):
{shot['draw_body']}

RULES:
- Return ONLY the fixed JavaScript statements for the body of drawShot_{shot['index']} (no outer function wrapper).
- Fix every syntax error, runtime TypeError/ReferenceError, or undefined identifier while preserving visual craft.
- Never use bare mix(); use Ease.lerp(a, b, u). Never use Math.random(), Date, fetch, eval, window, or document.
- Return raw JavaScript only.
""".strip()
            fixed_body = await self._code_completion(
                "You are a senior JavaScript Canvas 2D debugger. Return only fixed executable JS statements.",
                repair_prompt,
                min(self.max_output_tokens, 16384),
                label=f"Auto-repair drawShot_{shot['index']}",
                enable_thinking=self.enable_thinking,
            )
            fixed_body = self._unwrap_shot_body(fixed_body, shot["index"])
            if not isinstance(fixed_body, str) or len(fixed_body) > MAX_SHOT_SOURCE:
                raise ValueError(f"Auto-repaired Shot {shot['index'] + 1} source length is outside allowed bounds")
            updated_shots = copy.deepcopy(compiled_shots)
            updated_shots[target_shot_pos]["draw_body"] = fixed_body
            return shared_js, updated_shots

        missing_note = (
            f"\nMISSING HELPER FUNCTIONS REFERENCED BY SHOTS (implement these in shared_js): {', '.join(missing_draw_helpers)}\n"
            if missing_draw_helpers else ""
        )
        repair_prompt = f"""
Fix the JavaScript error in the shared drawing library.

ERROR TO FIX:
{enriched_error}
{missing_note}
{_TOOLKIT_REFERENCE}

CURRENT SHARED DRAWING LIBRARY:
{shared_js}

RULES:
- Return ONLY the complete fixed shared JavaScript drawing library.
- Fix every syntax error, runtime TypeError/ReferenceError, undefined variable, missing null/array guard, or missing helper function.
- Keep all existing working function names and signatures intact so shots can still call them.
- Never use bare mix(); use Ease.lerp(a, b, u). Never use Math.random(), Date, fetch, eval, window, or document.
- Return raw JavaScript only.
""".strip()
        fixed_shared = await self._code_completion(
            "You are a senior JavaScript Canvas 2D debugger. Return only fixed executable JS source.",
            repair_prompt,
            min(self.max_output_tokens, 32768),
            label="Auto-repair shared drawing library",
            enable_thinking=self.enable_thinking,
        )
        fixed_shared = self._strip_motion_scene_call(fixed_shared)
        if not isinstance(fixed_shared, str) or len(fixed_shared) > MAX_SHARED_SOURCE:
            raise ValueError("Auto-repaired shared library source length is outside allowed bounds")
        return fixed_shared, compiled_shots

    async def _compile_single_pass(
        self,
        *,
        scenes: list[dict[str, Any]],
        visual_bible: dict[str, Any],
        art_direction_instructions: str,
        duration: int,
        logical: list[int],
        aspect: str,
        style_id: str,
        visual_direction: dict[str, Any],
        shot_assets: dict[str, dict[str, Any]] | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Generate shared helpers + all drawShot_N functions in one cohesive context."""
        assets_map = shot_assets or {}
        shot_specs = []
        for s in scenes:
            idx_key = str(s["index"])
            asset_info = assets_map.get(idx_key) or assets_map.get(s["index"])
            has_img = isinstance(asset_info, dict) and bool(asset_info.get("object_name") or asset_info.get("visual_analysis"))
            spec = {
                "index": s["index"],
                "visual_mode": "image" if has_img else str(s.get("visual_mode") or "coded"),
                "has_image_asset": has_img,
                "start_s": round(s["start_frame"] / 30, 3),
                "end_s": round(s["end_frame"] / 30, 3),
                "duration_s": round((s["end_frame"] - s["start_frame"]) / 30, 3),
                "narration_beat": s.get("narration_beat", ""),
                "purpose": s.get("purpose", ""),
                "visual_description": s.get("visual_description", ""),
                "composition": s.get("composition", ""),
                "shot_scale": s.get("shot_scale", ""),
                "camera_angle": s.get("camera_angle", ""),
                "depth_layers": s.get("depth_layers", []),
                "focal_entity": s.get("focal_entity", ""),
                "internal_details": s.get("internal_details", []),
                "environment_motion": s.get("environment_motion", ""),
                "camera_motion": s.get("camera_motion", s.get("camera", "")),
                "subject_pose": s.get("subject_pose", ""),
                "subject_micro_motion": s.get("subject_micro_motion", ""),
                "visual_change": s.get("visual_change", ""),
                "visual_bridge": s.get("visual_bridge", ""),
                "continuity_note": s.get("continuity_note", ""),
                "camera": s.get("camera", ""),
                "characters": s.get("characters", []),
                "props": s.get("props", []),
                "environment": s.get("environment", ""),
                "transition_out": s.get("transition_out", "cut"),
            }
            if has_img and isinstance(asset_info.get("visual_analysis"), dict):
                spec["visual_analysis"] = asset_info["visual_analysis"]
            shot_specs.append(spec)
        safe_caption_note = (
            f"Keep primary subjects/faces above y = {round(logical[1] * 0.72)} so lower-third captions stay clear."
            if aspect == "9:16" else
            f"Keep key subjects/faces above y = {round(logical[1] * 0.74)} for clean framing."
        )
        # Keep system_prompt 100% static across calls so DeepSeek prefix caching hits cleanly.
        system_prompt = f"""
ROLE
You are a senior Motion-Graphics Director and Canvas 2D Engineer writing ONE cohesive, studio-grade
HYBRID animated short film in pure deterministic JavaScript (30 FPS).

HOW THIS HYBRID FILM WORKS
- Shots with `has_image_asset: true` have full 2.5D Vision-analyzed `visual_analysis` (`focal_point`, `secondary_focus`,
  `horizon_y`, `light_source`, `subject_boxes`, `background_regions`, `characters`, `objects`,
  `depth_estimates`, `occlusion_relationships`, `animation_anchors`, `safe_overlay_zone`, `recommended_camera`, `recommended_fx`).
  Animate those shots in pure layered Canvas 2D using `visual_analysis` coordinates, depth speeds, occlusion order, and
  `ShortcliprStyles.drawImageAtmosphere(g, env, t, visualAnalysis)`.
- Shots with `has_image_asset: false` (`visual_mode: "coded"`) are pure vector Canvas 2D shots (charts, diagrams,
  comparisons, timelines, UI cards, or custom vector visuals) rendered with crisp studio geometry.

OUTPUT STRUCTURE (EXACT)
Write pure JavaScript containing:
1. Top-level `const PALETTE = ...; const STAGE = {{ ... }};` and ONLY the lightweight shared helpers actually used
   (e.g. a sleek kinetic callout/badge overlay helper, plus vector drawing helpers for any `coded` shots).
2. One top-level function for EVERY shot in order:
   `function drawShot_0(g, t, env, absoluteTime) {{ ... }}` ... through the final shot,
   where `t` is local shot time in seconds (starts at 0), `absoluteTime` is film time in seconds,
   and `env` has `{{ W, H, fps: 30, duration, k }}`.
3. Do NOT call `Motion.scene(...)` — the compiler assembles the scene wrapper automatically.
4. Keep JavaScript clean, concise, modular, and fast at 30 FPS.
5. Return raw JavaScript only (no Markdown explanations, no JSON wrapper).

{_TOOLKIT_REFERENCE}

{_CRAFT_REFERENCE_SNIPPET}
""".strip()

        user_prompt = f"""
FILM SPECS:
{json.dumps({"duration_s": duration, "logical_canvas": logical, "aspect": aspect, "style_id": style_id, "shot_count": len(scenes), "caption_safe_note": safe_caption_note}, ensure_ascii=False, separators=(",", ":"))}

ART DIRECTION:
{art_direction_instructions}

VISUAL BIBLE:
{json.dumps(visual_bible, ensure_ascii=False, separators=(",", ":"))}

SHOTS TO IMPLEMENT (0 through {len(scenes) - 1}):
{json.dumps(shot_specs, ensure_ascii=False, separators=(",", ":"))}

Write the complete shared constants, custom drawing/motion helpers, and all {len(scenes)} `drawShot_N(g, t, env, absoluteTime)` functions now.
""".strip()

        raw_js = await self._code_completion(
            system_prompt,
            user_prompt,
            min(self.max_output_tokens, 65536),
            label="Cohesive single-pass film",
            enable_thinking=self.enable_thinking,
        )
        return self._split_single_pass_film(raw_js, scenes, visual_bible)

    @staticmethod
    def _extract_top_level_js_functions(source: str) -> dict[str, str]:
        """Extract brace-balanced `function name(...) { ... }` definitions from a JS shot body."""
        found: dict[str, str] = {}
        if not source:
            return found
        for match in re.finditer(r"(?:^|\n)[ \t]*(function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\([^)]*\)\s*\{)", source):
            name = match.group(2)
            start = match.start(1)
            brace_pos = source.find("{", match.start(1))
            if brace_pos < 0:
                continue
            depth = 0
            in_str: str | None = None
            escaped = False
            end = -1
            for i in range(brace_pos, len(source)):
                ch = source[i]
                if in_str is not None:
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == in_str:
                        in_str = None
                    continue
                if ch in ("'", '"', "`"):
                    in_str = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            if end > start:
                found[name] = source[start:end].strip()
        return found

    @classmethod
    def _ensure_pass1_helpers_preserved(cls, static_body: str, animated_body: str) -> str:
        """If Pass 3 called Pass 1 local helper functions without re-declaring them, restore them deterministically."""
        if not static_body or not animated_body:
            return animated_body
        pass1_fns = cls._extract_top_level_js_functions(static_body)
        if not pass1_fns:
            return animated_body
        missing_blocks: list[str] = []
        for fn_name, fn_src in pass1_fns.items():
            called = bool(re.search(rf"\b{re.escape(fn_name)}\s*\(", animated_body))
            declared = bool(re.search(rf"(?:\bfunction\s+{re.escape(fn_name)}\b|\b(?:const|let|var)\s+{re.escape(fn_name)}\s*=)", animated_body))
            if called and not declared:
                missing_blocks.append(fn_src)
        if not missing_blocks:
            return animated_body
        logger.warning(
            "deepseek.animation.pass3_restored_missing_pass1_helpers",
            extra={"restored_count": len(missing_blocks)},
        )
        return "\n\n".join(missing_blocks) + "\n\n" + animated_body

    @staticmethod
    def _compact_scene_for_prompt(scene: dict[str, Any]) -> dict[str, Any]:
        """Strip empty/redundant fields from scene dicts to minimize prompt tokens."""
        drop = {"image_prompt", "start_frame", "end_frame", "visual_mode", "index", "speech_words"}
        out: dict[str, Any] = {}
        for k, v in scene.items():
            if k in drop or v is None or v == "" or v == [] or v == {}:
                continue
            out[k] = v
        return out

    @staticmethod
    def _audit_master_char(code: str, fn_name: str) -> list[str]:
        """Fast compile-time structural audit for master character rigs."""
        issues: list[str] = []
        masked = _mask_js_comments_and_strings(code)
        if re.search(r"\bComicRig\.(?:drawCharacter|drawPet)\s*\(", code):
            if re.search(r"\.\s*clip\s*\(", masked):
                issues.append("Remove g.clip() calls around ComicRig.")
            return issues
        if re.search(r"\.\s*clip\s*\(", masked):
            issues.append(
                "Calls g.clip() inside character rig (causes sliced face/hair artifacts). "
                "Remove ALL g.clip() calls and draw cel-shading in painter's order."
            )
        expr_groups = [
            ("shock/panic", r"\b(?:shock|panic|surprised|wild)\b"),
            ("happy/smile", r"\b(?:happy|grin|smile|laugh|joy)\b"),
            ("rage/angry", r"\b(?:rage|angry|mad|furious)\b"),
            ("sad/worried", r"\b(?:sad|worried|guilty|scared|nervous|cry)\b"),
        ]
        found_exprs = sum(1 for _, pat in expr_groups if re.search(pat, code, re.IGNORECASE))
        if found_exprs < 3:
            issues.append(
                f"Character {fn_name} implements only {found_exprs}/4 facial emotion branches. "
                "Implement distinct EXPRS states (neutral, happy, shock, panic, rage, smug, sad, determined) "
                "driving eyeScale, pinpoint pupilScale, sclera stress lines, browTilt, sculpted teeth/tongue mouth, and blush/sweat FX."
            )
        if "mouthOpen" not in code and "jawDrop" not in code:
            issues.append("Missing dynamic talking/screaming mouth parameters (`mouthOpen`, `jawDrop`).")
        if "drawHandProp" not in code:
            issues.append(
                "Missing `acting.drawHandProp(g)` palm hook inside the right hand transform so held props stay locked in the hand."
            )
        if not re.search(r"\b(?:hands_on_head|hold_prop|hands_up)\b", code):
            issues.append(
                "Missing semantic `pose` presets (`idle`, `hold_prop`, `hands_on_head`, `point`, `hands_up`, `hands_on_hips`, `walk`, `recoil`)."
            )
        return issues

    @staticmethod
    def _audit_shot_code(
        body: str,
        scene: dict[str, Any],
        logical: list[int],
        char_fn_names: list[str],
    ) -> list[str]:
        """Fast compile-time grounding, framing, and acting audit for pure-coded shots."""
        issues: list[str] = []
        if not char_fn_names:
            return issues
        h = int(logical[1])
        shot_scale = str(scene.get("shot_scale") or "medium").strip().lower()
        uses_stage_geo = "STAGE_GEO.frameChar" in body

        for fn_name in char_fn_names:
            # Find calls like drawChar_char_nora(g, <x>, <y>, ...)
            pattern = re.compile(
                rf"\b{re.escape(fn_name)}\s*\(\s*[^,]+,\s*([^,]+),\s*([^,\)]+)",
            )
            for match in pattern.finditer(body):
                y_expr = match.group(2).strip()
                # Check literal numeric y placed floating high in air (e.g. y=650 on 1600px canvas)
                num_m = re.fullmatch(r"(\d+(?:\.\d+)?)", y_expr)
                if num_m:
                    y_val = float(num_m.group(1))
                    if y_val < h * 0.68:
                        issues.append(
                            f"`{fn_name}` placed floating in air at hardcoded y={y_val:.0f} (above floorTopY={round(h * 0.65)} on {logical[0]}x{h} canvas!). "
                            f"Use `const f = STAGE_GEO.frameChar('{shot_scale}');` and pass `f.y`, `scale: f.scale`, `showShadow: f.showShadow`."
                        )
                # Check H * 0.45 style floating expressions
                mul_m = re.search(r"\b(?:H|env\.H|STAGE\.H|STAGE_GEO\.H)\s*\*\s*(0?\.\d+)", y_expr)
                if mul_m:
                    ratio = float(mul_m.group(1))
                    if ratio < 0.68:
                        issues.append(
                            f"`{fn_name}` placed floating in air at y={y_expr} ({ratio:.2f}*H < 0.68*H). "
                            f"Use `const f = STAGE_GEO.frameChar('{shot_scale}');`."
                        )

        called_any_char = any(f"{fn}(" in body for fn in char_fn_names)
        if called_any_char:
            if not uses_stage_geo and shot_scale in {"close_up", "extreme_closeup", "macro_closeup"}:
                scale_nums = [float(m.group(1)) for m in re.finditer(r"\bscale\s*:\s*(\d+(?:\.\d+)?)", body)]
                if not scale_nums or max(scale_nums) < 1.65:
                    issues.append(
                        f"Shot has `shot_scale='{shot_scale}'` but does NOT use `STAGE_GEO.frameChar('{shot_scale}')` and has no close-up scale >= 1.7. "
                        f"Use `const f = STAGE_GEO.frameChar('{shot_scale}');` and remove full-room floor/wall elevation."
                    )
            if "expr" not in body:
                issues.append("Character call(s) do not pass an `expr` facial expression (`happy`, `shock`, `panic`, `rage`, `smug`, `sad`, `determined`).")
            if "pose" not in body:
                issues.append("Character call(s) do not pass a semantic `pose` (`idle`, `hold_prop`, `hands_on_head`, `point`, `hands_up`, `hands_on_hips`, `walk`, `recoil`).")
        return issues

    @staticmethod
    def _character_shot_guide(
        scene: dict[str, Any],
        chars: list[dict[str, Any]],
        shot_dur: float,
        trigger_t: float,
        W: int,
        H: int,
        prop_fns: dict[str, str] | None = None,
    ) -> str:
        """Tell a shot exactly how to place and animate its shared character rigs."""
        prop_fns = prop_fns or {}
        entry_anchors = scene.get("entry_anchors") if isinstance(scene.get("entry_anchors"), dict) else {}
        exit_anchors = scene.get("exit_anchors") if isinstance(scene.get("exit_anchors"), dict) else {}

        def _anchor_x(anchors: dict[str, Any], cid: str) -> int | None:
            spec = anchors.get(cid)
            if not isinstance(spec, dict) or not isinstance(spec.get("x"), (int, float)):
                return None
            return round(W * max(0.18, min(0.82, float(spec["x"]))))
        ids = [c["id"] for c in chars]
        acting = normalize_acting(scene.get("character_acting"), ids)
        speaker = str(scene.get("speaking_character") or "").strip()
        shot_scale = str(scene.get("shot_scale") or "medium").strip().lower()
        if shot_scale not in {"wide", "extreme_wide", "medium", "close_up", "extreme_closeup", "extreme_close_up"}:
            shot_scale = "medium"
        if shot_scale == "extreme_wide":
            shot_scale = "wide"
        if len(chars) > 1 and "close" in shot_scale:
            shot_scale = "medium"
        action_u = round(max(0.2, min(0.8, trigger_t / max(shot_dur, 0.2))), 2)
        lines = [
            "CHARACTER DIRECTION:",
            f"- Ground every character with `const f = STAGE_GEO.frameChar('{shot_scale}');` and draw at `f.y` with `scale: f.scale` and `showShadow: f.showShadow`. "
            "Use anchor x positions only; keep feet on `f.y`.",
            f"- A character is about `460 * scale` px tall and `200 * scale` px wide above `(x, y)`. Keep that area clear: "
            "draw scenery behind characters and put other objects beside them. Never draw lenses, cards, circles, or text over a character.",
        ]
        count = len(chars)
        for idx, entry in enumerate(chars):
            cid, fn = entry["id"], entry["fn_name"]
            act = acting.get(cid) or {}
            start = act.get("start") or {"pose": "talk" if cid == speaker else "idle", "expr": "neutral"}
            end = act.get("end") or {"pose": "talk" if cid == speaker else "reach", "expr": "curious"}
            facing = act.get("facing") or ("left" if count > 1 and idx >= count / 2 else "right")
            speaking = "true" if cid == speaker else "false"
            if start["pose"] in {"pick_up", "put_down", "jump", "throw"}:
                if end["pose"] == start["pose"] or end["pose"] == "idle":
                    end = {**end, "pose": start["pose"]}
                start = {**start, "pose": "hold_prop" if start["pose"] in {"put_down", "throw"} else "idle"}
            held_ids = {a.get("holds") for a in acting.values()}
            free_props = [pid for pid in scene.get("props") or [] if pid not in held_ids]
            solo_x = 0.3 if str(scene.get("layout_type") or "") == "character_explainer" or free_props else 0.5
            x = round(W * (solo_x if count == 1 else 0.28 + 0.44 * idx / (count - 1)))
            x_in, x_out = _anchor_x(entry_anchors, cid), _anchor_x(exit_anchors, cid)
            x_expr = str(x_in if x_in is not None else x)
            if x_in is not None and x_out is not None and abs(x_out - x_in) > W * 0.04:
                x_expr = f"Ease.lerp({x_in}, {x_out}, Ease.inOut(Ease.seg(t, {shot_dur*0.15:.2f}, {shot_dur*0.75:.2f})))"
                if "walk" not in (start["pose"], end["pose"]) and "run" not in (start["pose"], end["pose"]):
                    x_expr = str(x_in)
            elif x_in is None and x_out is not None:
                x_expr = str(x_out)
            kind = character_kind(entry["spec"])
            scale_expr = "f.scale" if count == 1 else f"f.scale * {0.82 if count == 2 else 0.7}"
            if kind == "pet":
                scale_expr = f"{scale_expr} * 1.1"
            var = f"a{idx}"
            held = act.get("holds")
            hold_note = ""
            if end["pose"] in {"pick_up", "put_down", "carry", "give", "throw"} and not held:
                hold_note = f" Give `{var}.drawHandProp` the object this action uses before drawing."
            if held in prop_fns and kind == "human":
                state = (scene.get("prop_states") or {}).get(held) or {}
                p0, p1 = state.get("start", 0), state.get("end", 0)
                hold_note = (
                    f" Holds '{held}': before drawing, set `{var}.drawHandProp = (hg) => {prop_fns[held]}(hg, 0, -30, "
                    f"{{ scale: 0.2, t, progress: Ease.lerp({p0}, {p1}, Ease.inOut(Ease.seg(t, {min(float(trigger_t), shot_dur*0.7):.2f}, {shot_dur*0.8:.2f}))) }});` "
                    "and do not draw that prop again elsewhere."
                )
            elif held and held not in prop_fns:
                hold_note = f" Holds: {held} — draw it with `{var}.drawHandProp = (g) => {{ ... }}` around (0, 0)."
            lines.append(
                f"- {cid}: `const {var} = Object.assign(ComicRig.act(t, {shot_dur:.2f}, {{ "
                f"setup: {{ pose: '{start['pose']}', expr: '{start['expr']}', speaking: {speaking}, facing: {-1 if facing == 'left' else 1} }}, "
                f"action: {{ u: {action_u}, pose: '{end['pose']}', expr: '{end['expr']}' }} }}), "
                f"{{ scale: {scale_expr}, showShadow: f.showShadow }}); {fn}(g, {x_expr}, f.y, {var});`"
                + hold_note
            )
        lines.append(
            "- Keep these x positions and poses so the character matches the neighboring shots. You may add `lookX`, `lean`, `headTilt`, or `jumpY`. "
            "Always keep `t` in the acting state. Speech bubbles, if any, go above the head."
        )
        return "\n".join(lines)

    async def _compile_two_stage(
        self,
        *,
        scenes: list[dict[str, Any]],
        visual_bible: dict[str, Any],
        art_direction_instructions: str,
        duration: int,
        logical: list[int],
        aspect: str,
        style_id: str,
        visual_direction: dict[str, Any],
        shot_assets: dict[str, dict[str, Any]] | None = None,
        shot_image_bytes: dict[int, tuple[bytes, str]] | None = None,
        image_analyzer: Any = None,
        topic: str = "",
        room_theme: str | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Unified Asset-First + Kinetic Shot Choreography compiler for studio-grade Canvas 2D animation."""
        del shot_assets, shot_image_bytes, image_analyzer  # Legacy hybrid-image hooks unused in pure codegen
        W, H = int(logical[0]), int(logical[1])
        safe_caption_y = round(H * (0.72 if aspect == "9:16" else 0.74))
        vd_json = json.dumps(visual_direction, ensure_ascii=False, separators=(",", ":"))
        motion_personality = visual_bible.get("motion_personality") if isinstance(visual_bible.get("motion_personality"), dict) else {}
        visual_metaphor = str(visual_bible.get("visual_metaphor") or "").strip()
        content_mode = normalize_content_mode(visual_bible.get("content_mode"))
        film_subject = str(topic or visual_bible.get("core_premise") or visual_metaphor or "").strip()
        lang_match = re.search(r"ACTIVE VISUAL LANGUAGE: `([a-z_]+)`", art_direction_instructions or "")
        visual_language = normalize_visual_language(
            visual_bible.get("visual_language") or (lang_match.group(1) if lang_match else None),
            default=infer_visual_language_from_topic(
                film_subject,
                default="cartoon_world" if style_id == "comic" else "editorial",
            ),
        )
        room = str(room_theme or visual_bible.get("room_theme") or "cozy_living_room").strip() or "cozy_living_room"
        if visual_language == "cartoon_world":
            backdrop_call = f"StudioKit.roomBackdrop(g, env, t, '{room}')"
        else:
            backdrop_call = f"StudioKit.backdrop(g, env, t, '{visual_language}', PALETTE)"

        def _safe_fn(prefix: str, raw_id: str) -> str:
            cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", str(raw_id or "").strip()).strip("_") or "item"
            return f"{prefix}_{cleaned[:28]}"

        # ── 1. Shared Foundation (PALETTE, STAGE, subtle shading/lighting helpers) ──
        shared_prompt = (
            f"Write a concise shared Canvas 2D JS foundation for a {W}x{H} ({aspect}) `{style_id}` animated film.\n"
            "Define:\n"
            f"1. `const PALETTE = ...;` (from VISUAL DIRECTION palette) and `const STAGE = {{ W:{W}, H:{H}, safeCaptionY:{safe_caption_y} }};`\n"
            "2. 2-3 lightweight reusable atmospheric/shading/rim-light helpers tailored to this film's aesthetic (each with a 1-line `//` comment above it).\n"
            "3. Do NOT call `Motion.scene(...)`. Return raw executable JavaScript only.\n\n"
            f"CONTENT MODE: {content_mode} | VISUAL LANGUAGE: {visual_language}\n"
            f"TOPIC: {film_subject or 'the film subject'}\n"
            f"VISUAL METAPHOR: {visual_metaphor or 'topic-native animated world'}\n"
            f"MOTION PERSONALITY: {json.dumps(motion_personality, ensure_ascii=False, separators=(',', ':'))}\n"
            f"VISUAL DIRECTION: {vd_json}\n"
            f"{_TOOLKIT_REFERENCE}"
        )

        shared_js = await self._code_completion(
            "You are a senior Canvas 2D visual engineer. Return concise, clean, executable JavaScript only.",
            shared_prompt,
            min(self.max_output_tokens, 6144),
            label="Shared visual kit",
            enable_thinking=self.enable_thinking,
        )
        shared_js = self._strip_motion_scene_call(shared_js)
        if not isinstance(shared_js, str) or len(shared_js) > MAX_SHARED_SOURCE:
            raise ValueError("Shared visual kit source length is outside allowed bounds")

        link_scene_sequence(scenes, visual_bible)

        # ── 2. Parallel Reusable Asset Library: Environments + Hero Props + Characters ──
        # Every recurring world, hero object/mechanism, and character gets its OWN dedicated
        # Canvas 2D rig so visuals are richly sculpted and 100% consistent across shots.
        env_counts: dict[str, int] = {}
        prop_appearances: dict[str, list[int]] = {}
        char_appearances: dict[str, list[int]] = {}
        for sc in scenes:
            s_idx = int(sc["index"])
            eid = str(sc.get("environment") or "").strip()
            if eid:
                env_counts[eid] = env_counts.get(eid, 0) + 1
            for pid in sc.get("props") or []:
                clean_p = str(pid or "").strip()
                if clean_p:
                    prop_appearances.setdefault(clean_p, []).append(s_idx)
            for cid in sc.get("characters") or []:
                clean_c = str(cid or "").strip()
                if clean_c:
                    char_appearances.setdefault(clean_c, []).append(s_idx)

        envs_by_id = {str(e.get("id")).strip(): e for e in (visual_bible.get("environments") or []) if isinstance(e, dict) and e.get("id")}
        props_by_id = {str(p.get("id")).strip(): p for p in (visual_bible.get("props") or []) if isinstance(p, dict) and p.get("id")}
        chars_by_id = {str(c.get("id")).strip(): c for c in (visual_bible.get("characters") or []) if isinstance(c, dict) and c.get("id")}

        # Select up to 3 distinct receded world backdrops and up to 3 characters (ONLY when topic needs characters).
        reusable_envs: dict[str, dict[str, Any]] = {}
        for eid, _cnt in sorted(env_counts.items(), key=lambda kv: -kv[1])[:3]:
            if eid in envs_by_id:
                reusable_envs[eid] = {"id": eid, "fn_name": _safe_fn("drawEnv", eid), "spec": envs_by_id[eid]}

        # Recurring objects are drawn once so they look identical in every shot.
        reusable_props: dict[str, dict[str, Any]] = {}
        for pid, shots_used in sorted(prop_appearances.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            if len(reusable_props) >= 3:
                break
            if pid in props_by_id and len(shots_used) >= 2:
                reusable_props[pid] = {
                    "id": pid,
                    "fn_name": _safe_fn("drawProp", pid),
                    "shots": shots_used,
                    "spec": props_by_id[pid],
                }

        reusable_chars: dict[str, dict[str, Any]] = {}
        for cid, shots_used in sorted(char_appearances.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:3]:
            if cid in chars_by_id:
                reusable_chars[cid] = {
                    "id": cid,
                    "fn_name": _safe_fn("drawChar", cid),
                    "shots": shots_used,
                    "spec": chars_by_id[cid],
                }

        semaphore = asyncio.Semaphore(self.max_parallel_shots)
        shared_constants_seed = self._extract_shared_constants(shared_js)
        seed_const_block = f"\nSHARED CONSTANTS ALREADY DEFINED:\n{shared_constants_seed}\n" if shared_constants_seed else ""

        env_system_prompt = (
            f"ROLE: Lead 2D Environment & Lighting Artist writing ONE lush, atmospheric Canvas 2D backdrop function for a {W}x{H} `{style_id}` film.\n"
            f"ART DIRECTION:\n{art_direction_instructions}\n"
            f"VISUAL DIRECTION: {vd_json}{seed_const_block}\n"
            "ENVIRONMENT CRAFT RULES (NEVER FLAT MUDDY RECTANGLES!):\n"
            "1. Signature: `function drawEnv_<id>(g, t, env, opts = {}) { ... }` with a 1-line `//` comment above it.\n"
            f"2. RICH 3-PLANE DEPTH + STUDIOKIT BASE: Start with `{backdrop_call}`, then build 3 distinct parallax depth planes driven by `opts.panX || 0` and `opts.panY || 0`: "
            "(a) a far sky, wall, or atmosphere that belongs to THIS place, "
            "(b) sculpted curved midground landmarks, terrain, architecture, or structural silhouettes matching the topic (NEVER crude flat rectangles!), "
            "(c) near framing silhouettes at the frame edges, kept clear of the hero's standing area. "
            "Add `ShortcliprStyles.lightBeam` or `ShortcliprStyles.particles` only when they belong in this place. "
            "The backdrop must read as this place even before the hero is drawn. A flat gradient, a few dots, an empty fog, or a starfield on a non-space topic is not enough. "
            "Leave the hero stage readable: do not cover the center of the frame with decoration.\n"
            "3. LUMINOUS READABILITY & PERFORMANCE: Cache static custom layers with `Motion.sprite('env_<id>_static', { x: 0, y: 0, w: env.W, h: env.H }, env.k, (sg) => { ... }).draw(g)` "
            "and animate living light/particles live on top! Keep high figure-ground contrast so foreground subjects pop vividly.\n"
            "4. PURE BACKDROP ONLY: NEVER call `StudioKit.titleBanner`, `StudioKit.studioCard`, `calloutLabel`, `cutawayLens`, `compareBars`, `flowNode`, or `fillText` inside `drawEnv_*`, and do not draw characters, symbols, or the film's recurring props there.\n"
            f"   When this film has characters, paint a clear ground plane starting near `y = {round(H*0.72)}` so they have somewhere to stand.\n"
            "5. Never call `Motion.scene`, `Math.random`, `g.filter`, or `mix()`. Always pair `g.save()`/`g.restore()`. Return raw executable JS only (~80-160 lines).\n\n"
            f"{_TOOLKIT_REFERENCE}"
        )

        prop_system_prompt = (
            f"ROLE: Lead 2D Object Illustrator writing ONE reusable Canvas 2D object for a `{style_id}` film in the `{visual_language}` visual language.\n"
            f"ART DIRECTION:\n{art_direction_instructions}\n"
            f"VISUAL DIRECTION: {vd_json}{seed_const_block}\n"
            "OBJECT CRAFT RULES:\n"
            "1. Signature: `function drawProp_<id>(g, x, y, state = {}) { ... }` with a 1-line `//` comment above it. "
            "Wrap the body in `g.save(); g.translate(x, y); g.rotate(state.rot || 0); const s = Number.isFinite(state.scale) ? state.scale : 1; g.scale(s, s); ... g.restore();`. "
            "Draw centered on local `(0, 0)`, about 400px across at `scale = 1`, within ±220px.\n"
            "2. Draw the real object described in the spec with its authentic silhouette, materials, and parts. "
            "Use the spec's own colors. Do not add rings, glows, dials, charts, cards, text, or symbols the object does not physically have.\n"
            "3. Support `state.t` (seconds, for subtle living motion) and `state.progress` (0..1, default 0). "
            "At `progress = 0` the object matches `state_start`; at `progress = 1` it matches `state_end`. Interpolate smoothly between them.\n"
            "4. Never call `Motion.scene`, `Math.random`, `g.filter`, or `mix()`. Always pair `g.save()`/`g.restore()`. Return raw executable JS only (~60-140 lines).\n\n"
            f"{_TOOLKIT_REFERENCE}"
        )

        char_system_prompt = (
            f"ROLE: Lead 2D Character Illustrator writing ONE reusable, expressive Canvas 2D character rig tailored specifically to this `{style_id}` film.\n"
            f"ART DIRECTION:\n{art_direction_instructions}\n"
            f"VISUAL DIRECTION: {vd_json}{seed_const_block}\n"
            "BESPOKE CHARACTER CRAFT RULES:\n"
            "1. Signature: `function drawChar_<id>(g, x, y, acting = {}) { ... }` where `(x, y)` is the grounded base/feet at `scale = 1` (~360-460px tall for bipeds), with a 1-line `//` comment above it.\n"
            "2. LANGUAGE-NATIVE CHARACTER RIGS (NEVER STICK FIGURES!):\n"
            "   - For a person or humanoid in any visual language except `retro_pixel_arcade`: call `ComicRig.drawCharacter(g, x, y, spec, acting)` directly with a unique `spec` and pass `acting` through unchanged. Do not translate or scale `g` around that call.\n"
            "   - For a dog, cat, fox, or wolf: call `ComicRig.drawPet(g, x, y, spec, acting)`.\n"
            "   - For `retro_pixel_arcade`: use `StudioKit.pixelSprite(...)` and honor `acting.scale`, `acting.facing`, and `acting.t`.\n"
            "   - For other creatures: sculpt bold connected body parts with `StudioKit.styledPath(g, svgD, ...)` or bezier contours, overlapping each joint so limbs stay attached.\n"
            "3. ACTING PARAMETERS: Support `acting = { scale=1, facing=1, t=0, pose='idle', expr='neutral', speaking=false, lean=0, headTilt=0, squash=0, mouthOpen=0, showShadow=true, drawHandProp=null }`.\n"
            f"   Poses: {'|'.join(RIG_POSES)}. Expressions: {'|'.join(RIG_EXPRS)}.\n"
            "4. Never call `Motion.scene`, `Math.random`, `g.filter`, `g.clip()`, or `mix()`. Always pair `g.save()`/`g.restore()`. Return raw executable JS only (~60-180 lines).\n\n"
            f"{_TOOLKIT_REFERENCE}"
        )

        async def _compile_asset(kind: str, entry: dict[str, Any]) -> tuple[str, str, str]:
            fn_name = entry["fn_name"]
            if kind == "env":
                sys_p = env_system_prompt
                usr_p = (
                    f"Write `function {fn_name}(g, t, env, opts = {{}})` for environment `{entry['id']}`.\n"
                    f"TOPIC: {film_subject or 'the film subject'}\n"
                    f"VISUAL LANGUAGE: {visual_language}\n"
                    f"ENVIRONMENT SPEC: {json.dumps(entry['spec'], ensure_ascii=False, separators=(',', ':'))}"
                )
            elif kind == "prop":
                sys_p = prop_system_prompt
                usr_p = (
                    f"Write `function {fn_name}(g, x, y, state = {{}})` for hero object `{entry['id']}` "
                    f"(appears in shots {', '.join(str(s + 1) for s in entry['shots'])}).\n"
                    f"OBJECT SPEC: {json.dumps(entry['spec'], ensure_ascii=False, separators=(',', ':'))}\n"
                    f"HOW SHOTS USE IT: {json.dumps([str((sc.get('prop_states') or {}).get(entry['id'], {}).get('note') or sc.get('visual_change') or '')[:140] for sc in scenes if entry['id'] in (sc.get('props') or [])][:6], ensure_ascii=False)}"
                )
            else:
                rig_code = None if visual_language == "retro_pixel_arcade" else build_rig_function(fn_name, entry["spec"], visual_language)
                if rig_code:
                    return kind, entry["id"], rig_code
                sys_p = char_system_prompt
                usr_p = (
                    f"Write `function {fn_name}(g, x, y, acting = {{}})` for character `{entry['id']}` "
                    f"(appears in shots {', '.join(str(s + 1) for s in entry['shots'])}).\n"
                    f"CHARACTER SPEC: {json.dumps(entry['spec'], ensure_ascii=False, separators=(',', ':'))}"
                )
            last_error = ""
            for attempt in range(2):
                async with semaphore:
                    try:
                        code = await self._code_completion(
                            sys_p,
                            usr_p,
                            min(self.max_output_tokens, 10240),
                            label=f"Asset {fn_name}",
                            enable_thinking=self.enable_thinking,
                        )
                    except Exception as err:
                        if "OPENAI_API_KEY" in str(err):
                            raise
                        last_error = str(err)[:300]
                        logger.warning(
                            "deepseek.animation.asset_compile_failed",
                            extra={"fn_name": fn_name, "kind": kind, "attempt": attempt + 1, "error": last_error},
                        )
                        continue
                code = self._strip_motion_scene_call(code)
                if f"function {fn_name}" in code:
                    return kind, entry["id"], code.strip()
                last_error = "missing function"
                logger.warning(
                    "deepseek.animation.asset_missing_fn",
                    extra={"expected_fn": fn_name, "kind": kind, "attempt": attempt + 1},
                )
            raise ValueError(
                f"Could not compile reusable {kind} `{entry['id']}` needed to show the subject ({last_error or 'unknown error'})"
            )

        asset_jobs: list[tuple[str, dict[str, Any]]] = (
            [("env", e) for e in reusable_envs.values()]
            + [("prop", p) for p in reusable_props.values()]
            + [("char", c) for c in reusable_chars.values()]
        )
        if asset_jobs:
            asset_results = await _gather_cancel_on_error(
                *(_compile_asset(kind, entry) for kind, entry in asset_jobs)
            )
            valid_blocks: list[str] = []
            for kind, eid, code in asset_results:
                if not code:
                    raise ValueError(f"Reusable {kind} `{eid}` compiled empty, so the shot would lose its subject")
                valid_blocks.append(code)
            if valid_blocks:
                combined_shared = shared_js + "\n\n// ── Reusable Animated Asset Library ──\n" + "\n\n".join(valid_blocks)
                if len(combined_shared) <= MAX_SHARED_SOURCE:
                    shared_js = combined_shared
                else:
                    # Keep as many assets as fit, characters first.
                    libraries = {"char": reusable_chars, "env": reusable_envs, "prop": reusable_props}
                    kept: list[str] = []
                    budget = MAX_SHARED_SOURCE - len(shared_js) - 64
                    for kind, eid, code in sorted(asset_results, key=lambda item: ("char", "env", "prop").index(item[0])):
                        if not code:
                            continue
                        if len(code) + 2 <= budget:
                            kept.append(code)
                            budget -= len(code) + 2
                        elif kind in {"char", "env"}:
                            raise ValueError(
                                f"Reusable {kind} `{eid}` does not fit in the shared drawing kit, so the subject would disappear"
                            )
                        else:
                            libraries[kind].pop(eid, None)
                    if kept:
                        shared_js = shared_js + "\n\n// ── Reusable Animated Asset Library ──\n" + "\n\n".join(kept)

        shared_signatures = extract_shared_function_signatures(shared_js)
        shared_api_doc = "\n".join(
            f"- {item['signature']}" + (f" // {item['doc']}" if item["doc"] else "")
            for item in shared_signatures
        ) or "(Draw directly with Canvas 2D + MotionFX + ShortcliprStyles.)"
        shared_constants = self._extract_shared_constants(shared_js)
        constants_block = f"\nSHARED CONSTANTS:\n{shared_constants}\n" if shared_constants else ""

        # ── 3. Parallel Shot Choreographers (Self-Contained Explanatory Visuals & Snappy Word Sync) ──
        shot_system_prompt = (
            f"ROLE: Lead 2D Animation Director writing ONE complete, clear animated shot ({W}x{H}, 30 FPS, `{style_id}`, content mode `{content_mode}`).\n"
            f"VISUAL PROGRESSION: {visual_metaphor or 'clear visual progression'}\n"
            f"MOTION PERSONALITY: {json.dumps(motion_personality, ensure_ascii=False, separators=(',', ':'))}\n"
            f"VISUAL DIRECTION: {vd_json}\n"
            f"ART DIRECTION:\n{art_direction_instructions}\n\n"
            "SHOT CHOREOGRAPHY RULES:\n"
            "0. ONE FILM, NOT A SLIDESHOW: This shot is one link in a sequence. Begin on `START STATE`, perform the single `visual_change`, and finish on `END STATE`. "
            "Use the shared `drawEnv_*`, `drawChar_*`, and `drawProp_*` functions given for this shot exactly as directed, and never redraw those subjects yourself.\n"
            "1. DRAW WHAT THE LINE IS ABOUT: Start with `drawEnv_<id>`, then draw the specific subjects and physical objects from `VISUAL_PROOF` and `SCENE_OBJECTS`. "
            "The subject of the spoken line must be large, recognizable, and doing the action. A backdrop, empty landscape, decorative frame, or tiny distant symbol is a failed shot. "
            "Follow the `LAYOUT RECIPE` given for this shot. Do not add diagram widgets, lenses, cards, arrows, or icons that neither the recipe nor a table, list, chart, map, or process line asks for.\n"
            "   - FULL FRAME: After the backdrop, the place must still be readable on scene layouts. Draw the listed scene objects and supporting props so the hero is not alone. "
            "On scene layouts, a near edge may overlap the frame corners. On diagram, table, list, chart, map, and shape layouts, fill the frame with that structure and keep labels, chart edges, and panel borders fully clear. "
            "A close-up, extreme close-up, or macro fills the frame with the subject. Keep faces and the hero unobstructed. Do not fill the quiet center with decoration.\n"
            "   - UNIVERSAL VISUAL COMPOSITION: When the line is a table, list, comparison, timeline, map, process, or shape idea, draw and animate that structure large enough to read on a phone. "
            "Use `StudioKit.studioCard` for list or table rows, `StudioKit.compareBars` or `StudioKit.lineChart` for quantities, `StudioKit.flowNode` and `StudioKit.flowArrow` for processes, and Canvas paths for maps and shapes. "
            "Build the structure on, then move, fill, highlight, or reveal it on `TRIGGER_T`. Do not add a person, presenter, or mascot to stand beside it.\n"
            "   - Represent ideas with recognizable things: objects, places, bodies, tools, nature, machines, tables, lists, and shapes. Add a person only when this shot lists one. "
            "NEVER use generic symbols (check marks, crosses, equals signs, question marks, floating arrows, empty circles or rings) as the main visual or as decoration.\n"
            "2. FRAMING:\n"
            f"   - **Top headline (y = {round(H*0.09)}..{round(H*0.15)}):** Draw `StudioKit.titleBanner(g, env, punchyTitle, shortKicker, {{ y: {round(H*0.11)} }})` **ONLY when `SHOW_TITLE = true`**.\n"
            f"   - **Hero stage (x = {round(W*0.12)}..{round(W*0.88)}, y = {round(H*0.22)}..{round(H*0.72)}):** Keep subjects and faces here, below the title and above captions. Keep `StudioCam` zoom at `1.0..1.16`. "
            "Derive connected parts from ONE shared anchor so they touch cleanly. In portrait frames, arrange 2+ separate objects vertically or diagonally. Keep >= 36px between separate labels/cards.\n"
            f"   - **Captions sit at y = {round(H*0.78)}.** Keep text, cards, and faces out of y = {round(H*0.73)}..{round(H*0.86)}. Character feet may stand there.\n"
            "   - Motion must be motivated: move the subject that the line is about. Do not add `popIn`, `slamIn`, `shockwave`, `focusDim`, `impactFlash`, speed lines, or bursts unless the action needs them. "
            "Use `slamIn`, `shockwave`, and `impactFlash` only when `IS_PEAK_ACCENT = true`.\n"
            "3. VECTOR CRAFT:\n"
            "   - Build real objects from multi-point `moveTo`/`lineTo`/`bezierCurveTo`/`quadraticCurveTo` contours that match their actual shape, and animate their real moving parts with `t`.\n"
            "   - Shade with multi-stop gradients, layered shadows, and fine rim highlights. Match the line weight of the active visual language.\n"
            "4. 3-STEP TIMING — **ZERO BLANK OPENING FRAMES** (fractions of the shot duration):\n"
            "   - `0.00..0.22`: The main subject is visible from `t = 0`. NEVER gate the entire shot's `globalAlpha` on `t >= TRIGGER_T`!\n"
            "   - `0.22..0.72`: Change the already-visible subject on `TRIGGER_T`.\n"
            "   - `0.72..1.00`: Hold the result with subtle living motion.\n"
            "   - The change on `TRIGGER_T` must be obvious to a muted viewer on a phone: something large moves, transforms, grows, breaks, or is revealed. A small wobble or fade is not enough.\n"
            "   - Draw the shot's main subject large and detailed enough to be the clear focus, and let it act. Do not add people, presenters, or mascots that the shot plan does not list.\n"
            "   - Draw a tagged accent only when that tagged SCENE_OBJECT is present on this shot: `popup:` → `StudioKit.messagePopup`, `chat:` → `StudioKit.chatBubble`, `notify:` → `StudioKit.notifyChip`, `color:` → `StudioKit.colorCallout`. Draw them large enough to read, without covering the subject or the caption area. Do not add a chat bubble, popup, chip, or callout just because the kit function exists. Untagged objects stay ordinary drawings.\n"
            "5. TECHNICAL: Draw `titleBanner`, `studioCard`, `compareBars`, `flowNode`, `calloutLabel`, `messagePopup`, `chatBubble`, `notifyChip`, and `colorCallout` OUTSIDE camera transforms (`StudioCam.apply` / `cameraRig`). "
            "NEVER wrap `StudioKit.cutawayLens`, `compareBars`, `flowNode`, or `studioCard` inside `MotionFX.popIn` (use their `{ progress }` option). "
            "Inside `MotionFX.popIn`/`slamIn` callbacks draw custom shapes centered at `(0, 0)`. Pair every `g.save()`/`g.restore()`. NEVER use `Math.random`, `g.filter`, `drawShotImage`, `mix()`, or `Motion.scene`.\n"
            "6. Return ONLY raw executable JS statements for the body of `drawShot_N(g, t, env, absoluteTime)` (no function wrapper, no markdown).\n\n"
            f"SHARED HELPERS:\n{shared_api_doc}{constants_block}\n{_TOOLKIT_REFERENCE}\n\n{_CRAFT_REFERENCE_SNIPPET}"
        )

        layout_recipes = {
            "story_scene": "Stage a film scene: the listed subjects act in this place with the physical objects the story needs. Draw a character only when this shot lists one. Show the ground, a landmark behind them, and a near framing edge. No diagram widgets, lenses, cards, or symbols unless the line is a table or list.",
            "character_moment": "Focus on the character's reaction or exchange. Add the physical objects that belong in the moment, and keep the place visible behind them. No diagram widgets, lenses, cards, or symbols.",
            "illustrated_scene": "Illustrate the concrete scene or physical process itself with detailed objects in a real place: far plane, the process in the middle, and a near edge. No diagram widgets or lenses.",
            "object_showcase": "Draw one large, detailed physical object and animate its real parts, sitting in its place with a ground or surface and something behind it. A `calloutLabel` is allowed only for ON_SCREEN_LABELS.",
            "character_explainer": "Place the character on one side and one concrete explanatory object beside them, with clear space between. Nothing may overlap the character.",
            "labeled_cutaway": f"Show the inside of a physical thing with `StudioKit.cutawayLens(g, {round(W*0.5)}, {round(H*0.47)}, {round(min(W, H)*0.32)}, (g, R) => {{ ... }}, {{ rimColor, bg, label, progress }})`. Inside the callback `(0, 0)` is the lens center; fit the interior within `±0.86 * R`. Place optional `calloutLabel` badges beside it.",
            "zoom_reveal": f"Show the whole object and a magnified `StudioKit.cutawayLens(g, x, y, {round(min(W, H)*0.22)}, (g, R) => {{ ... }}, {{ rimColor, bg, progress }})` beside it without covering it.",
            "cause_effect_flow": "Show the steps as concrete objects linked by `StudioKit.flowArrow`, or 2-3 `StudioKit.flowNode(...)` cards stacked vertically.",
            "scale_comparison": f"Compare real quantities with `StudioKit.compareBars(g, {round(W*0.5)}, {round(H*0.50)}, {round(W*0.82)}, {round(H*0.30)}, items, barP)` or with the real objects drawn to scale.",
            "split_contrast": "Show two concrete scenes in separate panels. Do not label them with check marks or crosses.",
        }

        def _anchors_to_pixels(raw_anchors: Any) -> dict[str, dict[str, Any]]:
            if not isinstance(raw_anchors, dict):
                return {}
            out: dict[str, dict[str, Any]] = {}
            for eid, spec in raw_anchors.items():
                if not isinstance(spec, dict):
                    continue
                out[str(eid)] = {
                    "x": round(float(spec.get("x", 0.5)) * W),
                    "y": round(float(spec.get("y", 0.45)) * H),
                    "scale": round(float(spec.get("scale", 1.0)), 3),
                    "rot": round(float(spec.get("rot", 0.0)), 3),
                }
            return out

        prop_fns = {pid: entry["fn_name"] for pid, entry in reusable_props.items()}
        scene_positions = {int(sc["index"]): pos for pos, sc in enumerate(scenes)}

        def _prop_shot_guide(scene: dict[str, Any], shot_dur: float, trigger_t: float) -> list[str]:
            shot_props = [pid for pid in scene.get("props") or [] if pid in props_by_id]
            held = {
                act.get("holds") for cid, act in (scene.get("character_acting") or {}).items()
                if isinstance(act, dict) and cid in reusable_chars and act.get("holds") in prop_fns
                and character_kind(reusable_chars[cid]["spec"]) == "human"
            }
            has_chars = bool(scene.get("characters"))
            free = [pid for pid in shot_props if pid not in held]
            lines: list[str] = []
            entries = scene.get("entry_anchors") if isinstance(scene.get("entry_anchors"), dict) else {}
            exits = scene.get("exit_anchors") if isinstance(scene.get("exit_anchors"), dict) else {}
            base = min(W, H) / 900
            for n, pid in enumerate(free):
                spec = props_by_id[pid]
                state = (scene.get("prop_states") or {}).get(pid) or {"start": 0, "end": 0}
                size = prop_size_factor(spec) * base * (0.62 if has_chars or len(free) > 1 else 1.0)
                n_chars = len(scene.get("characters") or [])
                if n_chars == 1:
                    default_x, default_y = 0.72, 0.6
                    char_anchor = entries.get(scene["characters"][0])
                    if isinstance(char_anchor, dict) and float(char_anchor.get("x", 0.3)) > 0.5:
                        default_x = 0.28
                    if len(free) > 1:
                        default_y = 0.4 + 0.25 * n / (len(free) - 1)
                elif n_chars > 1:
                    default_x = 0.5 if len(free) == 1 else 0.42 + 0.16 * n / (len(free) - 1)
                    default_y = 0.7
                    size *= 0.7
                else:
                    default_x = 0.5 if len(free) == 1 else 0.3 + 0.4 * n / (len(free) - 1)
                    default_y = 0.46
                a0 = entries.get(pid) if isinstance(entries.get(pid), dict) else {}
                a1 = exits.get(pid) if isinstance(exits.get(pid), dict) else a0

                def _kf(a: dict[str, Any]) -> str:
                    px = round(W * max(0.15, min(0.85, float(a.get("x", default_x)))))
                    py = round(H * max(0.24, min(0.7, float(a.get("y", default_y)))))
                    sc_ = round(size * max(0.5, min(1.5, float(a.get("scale", 1.0)))), 2)
                    return f"{px}, {py}, {sc_}, {round(float(a.get('rot', 0.0)), 2)}"

                t0 = max(0.0, min(trigger_t, shot_dur * 0.7))
                t1 = max(t0 + 0.1, shot_dur * 0.8)
                prog = f"Ease.lerp({state.get('start', 0)}, {state.get('end', 0)}, Ease.inOut(Ease.seg(t, {t0:.2f}, {t1:.2f})))"
                note = f" Action: {state['note']}." if state.get("note") else ""
                if pid in prop_fns:
                    lines.append(
                        f"- {pid}: `const pp{n} = MotionFX.glide(t, [[0, {_kf(a0 or a1)}], [{t0:.2f}, {_kf(a0 or a1)}], [{t1:.2f}, {_kf(a1 or a0)}]]); "
                        f"{prop_fns[pid]}(g, pp{n}.x, pp{n}.y, {{ scale: pp{n}.scale, rot: pp{n}.rot, t, progress: {prog} }});`{note}"
                    )
                else:
                    lines.append(f"- {pid}: draw this object from its REFS entry near ({_kf(a0 or a1).rsplit(',', 2)[0]}), with change progress `{prog}`.{note}")
            if not lines:
                return []
            return ["PROP DIRECTION (keep these positions and states so the object matches neighboring shots):", *lines]

        async def compile_one(scene: dict[str, Any]) -> dict[str, Any]:
            start_s = scene["start_frame"] / 30
            end_s = scene["end_frame"] / 30
            shot_dur = max(0.2, end_s - start_s)
            shot_idx = int(scene["index"])
            scene["scene_objects"] = drop_unsupported_accents(
                list(scene.get("scene_objects") or []),
                scene.get("narration_beat") or "",
            )
            shot_visual_context = self._shot_visual_context(visual_bible, scene)
            compact_scene = self._compact_scene_for_prompt(scene)
            compact_scene.pop("character_acting", None)
            compact_scene.pop("layout_type", None)
            for key in ("prop_states", "scene_objects", "sequence_link", "start_state", "end_state"):
                compact_scene.pop(key, None)

            trigger_t = scene.get("trigger_t")
            if not isinstance(trigger_t, (int, float)) or isinstance(trigger_t, bool):
                trigger_t = round(shot_dur * 0.34, 3)
            trigger_word = str(scene.get("trigger_word") or "").strip()
            is_peak = bool(scene.get("is_peak_accent", False))

            reuse_lines: list[str] = []
            eid = str(scene.get("environment") or "").strip()
            if eid in reusable_envs:
                reuse_lines.append(
                    f"ENVIRONMENT: `{reusable_envs[eid]['fn_name']}(g, absoluteTime, env, {{ panX: 0, panY: 0 }})` "
                    "(use `absoluteTime` so the background keeps moving across cuts; keep `panX`/`panY` within ±30)"
                )
            shot_chars = [str(c).strip() for c in (scene.get("characters") or []) if str(c).strip()]
            char_calls = [f"`{reusable_chars[c]['fn_name']}(g, x, y, acting)` (for '{c}')" for c in shot_chars if c in reusable_chars]
            if char_calls:
                reuse_lines.append("CHARACTERS TO REUSE: " + ", ".join(char_calls))
                reuse_lines.append(self._character_shot_guide(
                    {**scene, "layout_type": normalize_layout_type(scene.get("layout_type"), content_mode, True)}, [reusable_chars[c] for c in shot_chars if c in reusable_chars],
                    shot_dur, float(trigger_t), W, H, prop_fns,
                ))
            reuse_lines.extend(_prop_shot_guide(scene, shot_dur, float(trigger_t)))
            for c in shot_chars:
                if c in reusable_chars or c not in chars_by_id:
                    continue
                spec = None if visual_language == "retro_pixel_arcade" else normalize_rig(chars_by_id[c], visual_language)
                if spec:
                    call = "drawPet" if character_kind(chars_by_id[c]) == "pet" else "drawCharacter"
                    reuse_lines.append(
                        f"EXTRA CHARACTER '{c}': `ComicRig.{call}(g, x, y, {json.dumps(spec, separators=(',', ':'))}, acting)`"
                    )
                else:
                    reuse_lines.append(f"EXTRA CHARACTER '{c}': draw it in this shot from its REFS entry.")
            reuse_block = ("\n" + "\n".join(reuse_lines) + "\n") if reuse_lines else ""

            entry_px = _anchors_to_pixels(scene.get("entry_anchors"))
            exit_px = _anchors_to_pixels(scene.get("exit_anchors"))
            anchors_block = ""
            if entry_px or exit_px:
                anchors_block = (
                    f"\nMAGIC MOVE PIXEL ANCHORS (logical {W}x{H}):\n"
                    f"  ENTRY_ANCHORS: {json.dumps(entry_px, separators=(',', ':'))}\n"
                    f"  EXIT_ANCHORS:  {json.dumps(exit_px, separators=(',', ':'))}\n"
                )

            mechanism_rules = ""
            if scene.get("mechanism_actions"):
                mechanism_rules = (
                    f"\nMECHANISMS: `mechanismActions`/`mechanisms` injected; use `const rawP = Ease.clamp(Ease.seg(t, 0, {shot_dur:.3f}));`.\n"
                )

            spoken_line = str(scene.get("narration_beat") or "").strip()
            layout_type = normalize_layout_type(scene.get("layout_type"), content_mode, bool(shot_chars))
            visual_proof = str(scene.get("visual_proof") or scene.get("visual_description") or "").strip()
            on_screen_labels = scene.get("on_screen_labels") or []
            show_title = bool(scene.get("show_title", shot_idx == 0))

            required_helpers = required_shot_helpers(scene, reusable_envs, reusable_chars, reusable_props)
            required_line = ", ".join(f"`{fn}(...)`" for _kind, _id, fn in required_helpers) or "the subjects named in VISUAL_PROOF"
            shot_user_prompt = (
                f"Write `drawShot_{shot_idx}` ({start_s:.2f}s-{end_s:.2f}s, local duration `t` in 0..{shot_dur:.2f}s).\n"
                f"TOPIC: {film_subject or 'the film subject'}\n"
                f"SPOKEN_LINE: \"{spoken_line}\"\n"
                f"REQUIRED DRAWINGS (call every one; do not replace them with a backdrop-only frame): {required_line}\n"
                "COMPOSITION: Place the main subject in the hero stage, large enough to recognize on a phone, and animate the action of this line. Keep faces and the hero clear of decoration and captions.\n"
                f"LAYOUT_TYPE = '{layout_type}' | SHOW_TITLE = {str(show_title).lower()} | SHOT_SCALE = '{scene.get('shot_scale', 'medium')}' | TRANSITION_OUT = '{scene.get('transition_out', 'cut')}'\n"
                f"LAYOUT RECIPE: {layout_recipes[layout_type]}\n"
                f"TIMING (seconds): setup 0..{shot_dur*0.22:.2f}, action {shot_dur*0.22:.2f}..{shot_dur*0.72:.2f}, settle {shot_dur*0.72:.2f}..{shot_dur:.2f}\n"
                f"VISUAL_PROOF: {visual_proof}\n"
                f"SCENE_OBJECTS (draw and animate these one-off tables, lists, shapes, or objects; [] means none): {json.dumps(scene.get('scene_objects') or [], ensure_ascii=False)}\n"
                f"{frame_accent_prompt(scene.get('scene_objects'))}"
                f"{sequence_prompt(scenes, scene_positions[shot_idx])}\n"
                f"ON_SCREEN_LABELS (draw ONLY these if non-empty; [] means pure visual with ZERO label badges): {json.dumps(on_screen_labels, ensure_ascii=False)}\n"
                f"TRIGGER_T = {trigger_t:.2f}s (spoken trigger word: '{trigger_word or 'key reveal'}') | IS_PEAK_ACCENT = {str(is_peak).lower()}"
                f"{reuse_block}{anchors_block}{mechanism_rules}\n"
                f"REFS: {json.dumps(shot_visual_context, ensure_ascii=False, separators=(',', ':'))}\n"
                f"SHOT BLUEPRINT: {json.dumps(compact_scene, ensure_ascii=False, separators=(',', ':'))}"
            )

            async with semaphore:
                body = await self._code_completion(
                    shot_system_prompt,
                    shot_user_prompt,
                    min(self.max_output_tokens, 12288),
                    label=f"Shot {shot_idx + 1} choreography",
                    enable_thinking=self.enable_thinking,
                )
                body = self._unwrap_shot_body(body, shot_idx)
                if not isinstance(body, str) or len(body) > MAX_SHOT_SOURCE:
                    raise ValueError(f"Shot {shot_idx + 1} source length is outside allowed bounds")
                body = ensure_shot_draws_subjects(body, scene, required_helpers, W, H)
                if len(body) > MAX_SHOT_SOURCE:
                    raise ValueError(f"Shot {shot_idx + 1} source length is outside allowed bounds")

            speaker = str(scene.get("speaking_character") or "").strip()
            return {
                "speech": speech_track(scene) if speaker and speaker in shot_chars else [],
                "index": scene["index"],
                "start_frame": scene["start_frame"],
                "end_frame": scene["end_frame"],
                "name": str(scene.get("purpose", f"Shot {scene['index'] + 1}"))[:80],
                "draw_body": body,
                "mechanism_actions": scene.get("mechanism_actions", []),
                "mechanisms": shot_visual_context.get("mechanisms", []),
                "transition_out": str(scene.get("transition_out", "cut")).lower(),
            }

        compiled = await _gather_cancel_on_error(*(compile_one(scene) for scene in scenes))
        return shared_js, compiled

    async def compile(
        self,
        project: dict[str, Any],
        plan: dict[str, Any],
        format_overrides: dict[str, dict[str, Any]] | None = None,
        shot_assets: dict[str, dict[str, Any]] | None = None,
        shot_image_bytes: dict[int, tuple[bytes, str]] | None = None,
        image_analyzer: Any = None,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        resolved_shot_assets: dict[str, dict[str, Any]] = {}
        raw_assets = shot_assets if shot_assets is not None else plan.get("shot_assets")
        if isinstance(raw_assets, dict):
            for k, v in raw_assets.items():
                if isinstance(v, dict):
                    resolved_shot_assets[str(k)] = v
        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        aspect = str(project["aspect_ratio"])
        logical = ASPECT_LOGICAL.get(aspect)
        if logical is None:
            raise ValueError(f"Unsupported aspect ratio: {aspect}")

        visual_bible = validate_visual_bible(plan.get("visual_bible"))
        visual_continuity_contract = build_visual_continuity_contract(visual_bible)
        scenes = validate_scene_plan(plan.get("scenes"), total_frames)
        motion_diagnostics = analyze_mechanism_motion(visual_bible, scenes)

        style_id = visual_bible["style_id"]
        visual_direction = dict(visual_bible.get("visual_direction") or {})
        caption_style = extract_caption_style(
            visual_bible.get("caption_style") or project.get("visual_style") or ""
        )
        visual_direction["caption_style"] = caption_style
        art_direction_value = plan.get("art_direction")
        if art_direction_value is None:
            art_direction = build_art_direction(
                style_id,
                requested_style=None,
                style_notes=str(visual_bible.get("style_notes", "")),
            )
        else:
            art_direction = validate_art_direction(art_direction_value, style_id)
        format_profile = resolve_video_format(
            clip_type=str(visual_bible.get("video_format") or project.get("clip_type") or ""),
            brief=str(project.get("brief") or ""),
            visual_style=str(project.get("visual_style") or style_id),
        )
        format_profile = apply_format_prompt_override(
            format_profile,
            format_overrides,
            project=project,
            caption_style=caption_style,
        )
        coder_addon = (
            f"\n\nADMIN CUSTOM FORMAT CODER DIRECTIVE:\n{format_profile['coder_prompt_addon']}"
            if format_profile.get("coder_prompt_addon") else ""
        )
        topic = film_topic(str(project.get("brief") or "")) or str(project.get("brief") or "")
        visual_language = normalize_visual_language(
            plan.get("visual_language") or visual_bible.get("visual_language"),
            default=infer_visual_language_from_topic(topic),
        )
        # One visual language for the whole film keeps independently compiled shots consistent.
        visual_language_pack = build_language_prompt_pack(
            visual_language,
            room_theme=plan.get("room_theme"),
        )
        art_direction_instructions = (
            visual_language_pack
            + "\n\n"
            + format_art_direction(art_direction)
            + "\n\nVISUAL FORMAT AESTHETIC:\n"
            + format_profile["aesthetic_direction"]
            + coder_addon
        )

        # Always use the two-stage compiler (Shared Visual Kit + Dedicated Master Character Rigs +
        # Parallel Per-Shot Codegen) so every character and every shot gets its own full token budget
        # for studio-grade sculpted comic/anime illustration craft and rich layered environments.
        shared_js, compiled = await self._compile_two_stage(
            scenes=scenes,
            visual_bible=visual_bible,
            art_direction_instructions=art_direction_instructions,
            duration=duration,
            logical=logical,
            aspect=aspect,
            style_id=style_id,
            visual_direction=visual_direction,
            shot_assets=resolved_shot_assets,
            shot_image_bytes=shot_image_bytes,
            image_analyzer=image_analyzer,
            topic=topic,
            room_theme=plan.get("room_theme"),
        )

        # Stage 3: Assemble + Syntax / AST Linker / VM-Preflight Auto-Repair Loop
        max_auto_repairs = 3
        source = ""
        for repair_attempt in range(max_auto_repairs + 1):
            source = self._assemble_film(
                shared_js, compiled, duration, logical, style_id, visual_direction,
            )
            error_report: str | None = None
            try:
                if len(source) > MAX_FILM_SOURCE:
                    raise ValueError("Assembled animation program exceeds maximum source size")
                self.validate_source(source, duration, logical)
            except ValueError as err:
                error_report = str(err)

            if error_report is None:
                if self.node and shutil.which(self.node):
                    error_report = await self._run_local_js_validation(source)
                else:
                    unresolved = find_unresolved_film_draw_helpers(source)
                    if unresolved:
                        error_report = "Unresolved drawing helper calls: " + ", ".join(unresolved)

            if error_report is None:
                break

            if repair_attempt >= max_auto_repairs:
                raise ValueError(
                    f"Compiled animation failed validation after {max_auto_repairs} auto-repair(s): {error_report}"
                )

            logger.warning(
                "deepseek.animation.auto_repair",
                extra={
                    "attempt": repair_attempt + 1,
                    "max_attempts": max_auto_repairs,
                    "error": error_report[:500],
                },
            )
            shared_js, compiled = await self._repair_assembled_error(
                shared_js, compiled, error_report, duration, logical, style_id, visual_direction,
            )

        final_signatures = extract_shared_function_signatures(shared_js)
        function_specs, function_registry = self._build_function_metadata(final_signatures, compiled)

        result = {
            "compiler_version": "unified-motionfx-studio-v6",
            "runtime_contract_version": 2,
            "scene_js": source,
            "style": style_id,
            "visual_language": visual_language,
            "secondary_visual_language": plan.get("secondary_visual_language"),
            "caption_style": caption_style,
            "model": self.model,
            "shot_count": len(compiled),
            "image_shot_count": len(resolved_shot_assets),
            "shot_assets": resolved_shot_assets,
            "shared_source_chars": len(shared_js),
            "shot_source_chars": sum(len(x["draw_body"]) for x in compiled),
            "motion_diagnostics": motion_diagnostics,
            "visual_qa_context": self._visual_qa_context(
                visual_bible, scenes, function_specs, function_registry,
            ),
            "function_specs": function_specs,
            "function_registry": function_registry,
            "repair_bundle": {
                "schema_version": 2,
                "duration": duration,
                "logical": logical,
                "style_id": style_id,
                "art_direction": art_direction,
                "art_direction_instructions": art_direction_instructions,
                "visual_bible": visual_bible,
                "visual_continuity_contract": visual_continuity_contract,
                "shot_assets": resolved_shot_assets,
                "scenes": scenes,
                "shared_js": shared_js,
                "function_specs": function_specs,
                "function_registry": function_registry,
                "shots": compiled,
            },
            "shot_manifest": [
                {
                    "index": shot["index"],
                    "start_frame": shot["start_frame"],
                    "end_frame": shot["end_frame"],
                    "name": shot["name"],
                    "mechanism_ids": sorted({
                        action["mechanism_id"]
                        for action in shot.get("mechanism_actions", [])
                    }),
                    "transition_out": shot.get("transition_out", "cut"),
                }
                for shot in compiled
            ],
        }
        self.validate_compiled_program(result)
        return result

    async def repair_runtime_error(
        self,
        repair_bundle: dict[str, Any],
        error_report: str,
    ) -> dict[str, Any]:
        """Surgically fix a Chromium runtime_preflight error (e.g. TypeError/ReferenceError) using the stack trace."""
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        if not isinstance(repair_bundle, dict):
            raise ValueError("Missing repair_bundle for runtime error repair")
        shared_js = repair_bundle.get("shared_js")
        shots = repair_bundle.get("shots")
        duration = repair_bundle.get("duration")
        logical = repair_bundle.get("logical")
        style_id = repair_bundle.get("style_id")
        if (
            not isinstance(shared_js, str)
            or not isinstance(shots, list)
            or not shots
            or isinstance(duration, bool)
            or not isinstance(duration, int)
            or not isinstance(logical, list)
            or len(logical) != 2
            or not isinstance(style_id, str)
        ):
            raise ValueError("Incomplete repair_bundle for runtime error repair")

        visual_direction = (repair_bundle.get("visual_bible") or {}).get("visual_direction")
        fixed_shared, fixed_shots = await self._repair_assembled_error(
            shared_js, shots, error_report, duration, logical, style_id, visual_direction,
        )
        source = self._assemble_film(
            fixed_shared, fixed_shots, duration, logical, style_id, visual_direction,
        )
        self.validate_source(source, duration, logical)
        updated_bundle = copy.deepcopy(repair_bundle)
        updated_bundle["shared_js"] = fixed_shared
        updated_bundle["shots"] = fixed_shots
        return {"scene_js": source, "repair_bundle": updated_bundle}

    async def repair_shared_helpers(
        self,
        repair_bundle: dict[str, Any],
        helper_names: list[str],
        findings: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Repair identified shared drawing helpers from Vision QA findings."""
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        if not isinstance(repair_bundle, dict) or repair_bundle.get("schema_version") not in {1, 2}:
            raise ValueError("Unsupported or missing shared-helper repair bundle")
        if not isinstance(helper_names, list) or not 1 <= len(helper_names) <= 3:
            raise ValueError("Shared-helper repair requires 1â€“3 helper names")
        if not isinstance(findings, list) or not findings:
            raise ValueError("At least one visual QA finding is required")

        shared_js = repair_bundle.get("shared_js")
        shots = repair_bundle.get("shots")
        if not isinstance(shared_js, str) or not isinstance(shots, list):
            raise ValueError("Repair bundle lacks shared source or shots")

        original_helpers = extract_shared_draw_helpers(shared_js, helper_names)
        prompt = f"""
Repair the following shared Canvas 2D drawing function(s) based on visual QA findings.
Return ONLY the complete repaired function declarations (no JSON, no Markdown prose).

VISUAL QA FINDINGS:
{json.dumps(findings[:8], ensure_ascii=False)}

EXISTING IMPLEMENTATIONS:
{json.dumps(original_helpers, ensure_ascii=False)}

ART DIRECTION:
{repair_bundle.get("art_direction_instructions", "")}

{_TOOLKIT_REFERENCE}

RULES:
- Preserve exact function names and parameter contracts.
- Fix the visible visual defects while keeping code deterministic and self-contained.
""".strip()

        generated = await self._code_completion(
            "You are a senior Canvas 2D engineer. Return only executable function declarations.",
            prompt,
            min(self.max_output_tokens, 12000),
            label="Visual-QA shared helper repair",
            enable_thinking=self.enable_thinking,
        )
        generated = validate_generated_fragment(generated, "Visual-QA shared helper repair", MAX_SHARED_SOURCE)
        updated_shared = replace_shared_draw_helpers(shared_js, generated, helper_names)
        if len(updated_shared) > MAX_SHARED_SOURCE:
            raise ValueError("Repaired shared drawing library exceeds maximum source size")

        updated_bundle = copy.deepcopy(repair_bundle)
        updated_bundle["shared_js"] = updated_shared
        duration = repair_bundle["duration"]
        logical = repair_bundle["logical"]
        style_id = repair_bundle["style_id"]
        visual_direction = (repair_bundle.get("visual_bible") or {}).get("visual_direction")
        source = self._assemble_film(
            updated_shared, shots, duration, logical, style_id, visual_direction,
        )
        self.validate_source(source, duration, logical)

        repaired_program = {"scene_js": source, "repair_bundle": updated_bundle}
        self.validate_compiled_program(repaired_program)
        return {
            **repaired_program,
            "repaired_function_names": helper_names,
            "original_shared_source_chars": len(shared_js),
            "repaired_shared_source_chars": len(updated_shared),
            "unchanged_shot_indices": [shot.get("index") for shot in shots],
        }

    async def repair_shot(
        self,
        repair_bundle: dict[str, Any],
        shot_index: int,
        findings: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Regenerate one shot body from Vision QA findings while keeping all other code stable."""
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        if not isinstance(repair_bundle, dict) or repair_bundle.get("schema_version") not in {1, 2}:
            raise ValueError("Unsupported or missing shot repair bundle")
        shots = repair_bundle.get("shots")
        scenes = repair_bundle.get("scenes")
        shared_js = repair_bundle.get("shared_js")
        if not isinstance(shots, list) or not isinstance(scenes, list) or not isinstance(shared_js, str):
            raise ValueError("Shot repair bundle is incomplete")

        position = next((i for i, s in enumerate(shots) if s.get("index") == shot_index), None)
        if position is None:
            raise ValueError("Target shot not found in repair bundle")

        original_shot = shots[position]
        scene = scenes[position]
        original_body = original_shot.get("draw_body", "")
        shared_sigs = extract_shared_function_signatures(shared_js)
        sig_block = "\n".join(f"- {item['signature']}" for item in shared_sigs)

        prompt = f"""
Repair ONLY shot {shot_index} based on the Visual QA findings below.
Return ONLY the replacement JavaScript statements for `drawShot_{shot_index}(g, t, env, absoluteTime)`.

VISUAL QA FINDINGS:
{json.dumps(findings[:8], ensure_ascii=False)}

STORYBOARD:
{json.dumps(scene, ensure_ascii=False)}

AVAILABLE SHARED FUNCTIONS:
{sig_block}

ART DIRECTION:
{repair_bundle.get("art_direction_instructions", "")}

{_TOOLKIT_REFERENCE}

ORIGINAL SHOT BODY:
{original_body}

RULES:
- Fix the visible defects while preserving shot timing, style, and working elements.
- Never call undefined functions, bare mix(), Math.random(), Date, or DOM/network APIs.
- Return raw JavaScript statements only.
""".strip()

        replacement_body = await self._code_completion(
            "You are a senior Canvas 2D animation programmer. Return only executable JavaScript statements.",
            prompt,
            min(self.max_output_tokens, 12000),
            label=f"Targeted repair for shot {shot_index + 1}",
            enable_thinking=self.enable_thinking,
        )
        replacement_body = self._unwrap_shot_body(replacement_body, shot_index)
        replacement_body = validate_generated_fragment(
            replacement_body, f"Targeted repair for shot {shot_index + 1}", MAX_SHOT_SOURCE,
        )

        updated_bundle = copy.deepcopy(repair_bundle)
        updated_bundle["shots"][position]["draw_body"] = replacement_body
        duration = repair_bundle["duration"]
        logical = repair_bundle["logical"]
        style_id = repair_bundle["style_id"]
        visual_direction = (repair_bundle.get("visual_bible") or {}).get("visual_direction")
        source = self._assemble_film(
            shared_js, updated_bundle["shots"], duration, logical, style_id, visual_direction,
        )
        self.validate_source(source, duration, logical)

        repaired_program = {"scene_js": source, "repair_bundle": updated_bundle}
        self.validate_compiled_program(repaired_program)
        return {
            **repaired_program,
            "repaired_shot_index": shot_index,
            "original_body_chars": len(original_body),
            "replacement_body_chars": len(replacement_body),
            "unchanged_shot_indices": [s["index"] for s in shots if s["index"] != shot_index],
        }

    @staticmethod
    def _assemble_film(
        shared_js: str,
        shots: list[dict[str, Any]],
        duration: int,
        logical: list[int],
        style_id: str,
        visual_direction: dict[str, Any] | None = None,
    ) -> str:
        style_id_json = json.dumps(style_id)
        functions, ranges, dispatch = [], [], []
        for idx, shot in enumerate(shots):
            index = shot["index"]
            start, end = shot["start_frame"] / 30, shot["end_frame"] / 30
            mechanism_actions_js = json.dumps(shot.get("mechanism_actions", []), ensure_ascii=False, separators=(",", ":"))
            mechanisms_js = json.dumps(shot.get("mechanisms", []), ensure_ascii=False, separators=(",", ":"))
            speech = shot.get("speech") if isinstance(shot.get("speech"), list) else []
            speech_js = json.dumps(speech, ensure_ascii=True, separators=(",", ":")) if speech else "null"
            functions.append(
                f"function drawShot_{index}(g,t,env,absoluteTime) {{\n"
                f"if (typeof ComicRig !== 'undefined' && ComicRig.setSpeech) ComicRig.setSpeech({speech_js}, t);\n"
                f"const mechanismActions = {mechanism_actions_js};\n"
                f"const mechanisms = {mechanisms_js};\n"
                f"__shortcliprBaseBackdrop(g, env, absoluteTime);\n"
                f"{shot['draw_body']}\n}}"
            )
            name = re.sub(r"[^a-zA-Z0-9 _-]", "", shot["name"]).replace("'", "")[:60]
            ranges.append(f"[{start:.6f},{end:.6f},'{name}']")
            raw_transition = str(shot.get("transition_out") or "cut").strip().lower()
            transition_aliases = {
                "zoom_through": ("zoom", 0.36),
                "whip_pan": ("whip", 0.32),
                "crossfade": ("fade", 0.38),
                "match_glide": ("fade", 0.18),
            }
            if raw_transition in transition_aliases:
                transition, trans_dur = transition_aliases[raw_transition]
            elif raw_transition in {"cut", "wipe", "iris", "paper", "fade", "zoom", "whip"}:
                transition, trans_dur = raw_transition, 0.40
            else:
                transition, trans_dur = "cut", 0.0
            is_last = idx == len(shots) - 1
            cond = f"t >= {start:.6f}" if is_last else f"t >= {start:.6f} && t < {end:.6f}"
            block = f"if ({cond}) {{ const local=Math.max(0,t-{start:.6f}); drawShot_{index}(g,local,env,t); "
            if not is_last and transition != "cut" and trans_dur > 0:
                eff_dur = min(trans_dur, max(0.08, (end - start) * 0.35))
                transition_start = max(0.0, end - start - eff_dur)
                next_index = shots[idx + 1]["index"]
                block += (
                    f"if(local>{transition_start:.6f}){{const p=Ease.seg(local,{transition_start:.6f},{end-start:.6f});"
                    f"const next=Motion.layer(env,'transition-{index}',(ng)=>drawShot_{next_index}(ng,0,env,t));"
                    f"ShortcliprStyles.transition(g,env,next,p,'{transition}');}}"
                )
            dispatch.append(block + "return; }")

        function_source = "\n".join(functions)
        palette_setup = ""
        caption_style = "hormozi_gold"
        if isinstance(visual_direction, dict):
            if isinstance(visual_direction.get("caption_style"), str) and visual_direction["caption_style"].strip():
                caption_style = visual_direction["caption_style"].strip().lower()
            if isinstance(visual_direction.get("palette"), dict):
                pal_json = json.dumps(visual_direction["palette"], ensure_ascii=False, separators=(",", ":"))
                mood_json = json.dumps(str(visual_direction.get("lighting_mood") or ""), ensure_ascii=False)
                palette_setup = f"if (ShortcliprStyles.setCustomPalette) ShortcliprStyles.setCustomPalette({pal_json}, {mood_json});\n"
        caption_style_json = json.dumps(caption_style)

        shared_declared = {item["name"] for item in extract_shared_function_signatures(shared_js)}
        masked_shared = _mask_js_comments_and_strings(shared_js)
        depth = 0
        brace_depth = [0] * (len(masked_shared) + 1)
        for index, char in enumerate(masked_shared):
            brace_depth[index] = depth
            if char == "{":
                depth += 1
            elif char == "}":
                depth = max(0, depth - 1)
        for match in re.finditer(r"\b(?:const|let|var|function|class)\s+([A-Za-z_$][A-Za-z0-9_$]*)\b", masked_shared):
            if brace_depth[match.start()] == 0:
                shared_declared.add(match.group(1))
        for match in re.finditer(r"\b(?:const|let|var)\s*[\{\[]([^\}\]]+)[\}\]]", masked_shared):
            if brace_depth[match.start()] != 0:
                continue
            for part in match.group(1).split(","):
                alias = part.split(":")[-1].split("=")[0].strip()
                if re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", alias):
                    shared_declared.add(alias)
        style_exports = [
            name for name in (
                "backdrop", "palette", "shadedShape", "glow", "lightBeam", "bloomLayer",
                "parallaxLayers", "solveIK", "smoothPath", "pointOnPath", "limbPath",
                "drawLimb", "drawCharacterRig", "squash", "spring",
                "stagger", "anticipation", "oscillate", "hitStop", "parabola", "bounceDrop", "strideCycle",
                "posterize", "strokeReveal", "organicPath", "sketchPath", "clayShape", "glassCard",
                "hudReticle", "neonGrid", "watercolorBlob",
                "roundedCard", "badge", "zoomLens", "compareCard", "graphGrid", "kineticHighlight",
                "animatedChart", "timelineTrack", "calloutBracket", "morphPoly",
                "flowPath", "particles", "camera", "cameraRig",
                "speedLines", "dustBurst", "impactFlash", "impactShake", "rackFocus", "smearStreak",
                "editorialShape", "editorialLight", "isoProject", "isoBox", "isoLine",
                "paperLayer", "paperPolygon", "paperEllipse", "paperParallax",
                "halftone", "pixelSnap", "mechanismPose", "paperBackground", "paperShadow",
                "drawShotImage", "drawImageAtmosphere",
            )
            if name not in shared_declared
        ]
        style_bindings = (
            f"const {{ {', '.join(style_exports)} }} = ShortcliprStyles;\n"
            if style_exports else ""
        )
        ease_exports = [
            name for name in ("clamp", "seg", "lerp", "lerpPt", "inOut", "back", "elastic", "bump", "pop")
            if name not in shared_declared and name not in style_exports
        ]
        ease_bindings = (
            f"const {{ {', '.join(ease_exports)} }} = Ease;\n"
            if ease_exports else ""
        )
        mix_binding = (
            "const mix = Ease.lerp;\n"
            if "mix" not in shared_declared else ""
        )
        motion_exports = [
            name for name in ("rng", "noise1", "keys", "shake", "sprite", "layer", "drawLayer", "quad")
            if name not in shared_declared and name not in style_exports and name not in ease_exports
        ]
        motion_bindings = (
            f"const {{ {', '.join(motion_exports)} }} = Motion;\n"
            if motion_exports else ""
        )
        safety_backdrop = (
            "function __shortcliprBaseBackdrop(g, env, t = 0) {\n"
            "  g.save();\n"
            f"  const __pal = ShortcliprStyles.palette({style_id_json});\n"
            "  const __bg = g.createLinearGradient(0, 0, env.W * 0.35, env.H);\n"
            "  __bg.addColorStop(0, __pal.bg || '#0D1526');\n"
            "  __bg.addColorStop(1, __pal.bg2 || __pal.bg || '#1A2947');\n"
            "  g.fillStyle = __bg;\n"
            "  g.fillRect(-env.W * 0.25, -env.H * 0.25, env.W * 1.5, env.H * 1.5);\n"
            "  const __lx = env.W * (0.5 + Math.sin((Number(t) || 0) * 0.35) * 0.06);\n"
            "  const __ly = env.H * 0.42;\n"
            "  const __halo = g.createRadialGradient(__lx, __ly, 0, __lx, __ly, Math.max(env.W, env.H) * 0.65);\n"
            "  __halo.addColorStop(0, __pal.primary || '#38BDF8');\n"
            "  __halo.addColorStop(1, 'rgba(0,0,0,0)');\n"
            "  g.globalAlpha = 0.14;\n"
            "  g.fillStyle = __halo;\n"
            "  g.fillRect(0, 0, env.W, env.H);\n"
            "  g.restore();\n"
            "}\n"
            if "__shortcliprBaseBackdrop" not in shared_declared else ""
        )
        runtime_polyfill = (
            "if (!ShortcliprStyles.smoothPath || !ShortcliprStyles.pointOnPath || !ShortcliprStyles.limbPath) {\n"
            "  const __scNormPts = (points) => {\n"
            "    if (!Array.isArray(points)) return [];\n"
            "    const out = [];\n"
            "    for (let i = 0; i < points.length; i++) {\n"
            "      const p = points[i];\n"
            "      const x = Array.isArray(p) ? Number(p[0]) : Number(p && p.x);\n"
            "      const y = Array.isArray(p) ? Number(p[1]) : Number(p && p.y);\n"
            "      if (Number.isFinite(x) && Number.isFinite(y)) out.push([x, y]);\n"
            "    }\n"
            "    return out;\n"
            "  };\n"
            "  const __scSmoothPath = ShortcliprStyles.smoothPath || function(g, points, opts = {}, closedArg = false) {\n"
            "    if (!g || typeof g.beginPath !== 'function') return;\n"
            "    const pts = __scNormPts(points);\n"
            "    if (pts.length < 2) return;\n"
            "    const isObj = opts && typeof opts === 'object';\n"
            "    const closed = isObj ? Boolean(opts.closed) : (typeof opts === 'boolean' ? opts : Boolean(closedArg));\n"
            "    const rawT = isObj ? opts.tension : (typeof opts === 'number' ? opts : 0.5);\n"
            "    const tension = Ease.clamp(Number.isFinite(rawT) ? rawT : 0.5, 0, 1);\n"
            "    if (!isObj || opts.begin !== false) g.beginPath();\n"
            "    g.moveTo(pts[0][0], pts[0][1]);\n"
            "    if (pts.length === 2) { g.lineTo(pts[1][0], pts[1][1]); if (closed) g.closePath(); return; }\n"
            "    const n = pts.length, count = closed ? n : n - 1, k = tension / 3;\n"
            "    for (let i = 0; i < count; i++) {\n"
            "      const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n];\n"
            "      const prev = (!closed && i === 0) ? p1 : p0;\n"
            "      const next = (!closed && i + 1 === n - 1) ? p2 : p3;\n"
            "      g.bezierCurveTo(\n"
            "        p1[0] + (p2[0] - prev[0]) * k, p1[1] + (p2[1] - prev[1]) * k,\n"
            "        p2[0] - (next[0] - p1[0]) * k, p2[1] - (next[1] - p1[1]) * k,\n"
            "        p2[0], p2[1]\n"
            "      );\n"
            "    }\n"
            "    if (closed) g.closePath();\n"
            "  };\n"
            "  const __scPointOnPath = ShortcliprStyles.pointOnPath || function(points, u = 0) {\n"
            "    const pts = __scNormPts(points);\n"
            "    if (!pts.length) return { x: 0, y: 0, angle: 0, nx: 0, ny: -1 };\n"
            "    if (pts.length === 1) return { x: pts[0][0], y: pts[0][1], angle: 0, nx: 0, ny: -1 };\n"
            "    const rawU = Number.isFinite(u) ? u : 0;\n"
            "    const t = (rawU >= 0 && rawU <= 1) ? rawU : (((rawU % 1) + 1) % 1);\n"
            "    const lengths = [];\n"
            "    let total = 0;\n"
            "    for (let i = 1; i < pts.length; i++) {\n"
            "      const len = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);\n"
            "      lengths.push(len);\n"
            "      total += len;\n"
            "    }\n"
            "    if (total <= 1e-6) return { x: pts[0][0], y: pts[0][1], angle: 0, nx: 0, ny: -1 };\n"
            "    const target = t * total;\n"
            "    let acc = 0;\n"
            "    for (let i = 0; i < lengths.length; i++) {\n"
            "      const segLen = lengths[i];\n"
            "      if (acc + segLen >= target || i === lengths.length - 1) {\n"
            "        const frac = segLen > 1e-6 ? Ease.clamp((target - acc) / segLen, 0, 1) : 0;\n"
            "        const p0 = pts[i], p1 = pts[i + 1], dx = p1[0] - p0[0], dy = p1[1] - p0[1], angle = Math.atan2(dy, dx);\n"
            "        return { x: p0[0] + dx * frac, y: p0[1] + dy * frac, angle, nx: -Math.sin(angle), ny: Math.cos(angle) };\n"
            "      }\n"
            "      acc += segLen;\n"
            "    }\n"
            "    const last = pts[pts.length - 1];\n"
            "    return { x: last[0], y: last[1], angle: 0, nx: 0, ny: -1 };\n"
            "  };\n"
            "  const __scLimbPath = ShortcliprStyles.limbPath || function(g, x0, y0, jx, jy, ex, ey, w0 = 28, w1 = 22, w2 = 15) {\n"
            "    if (!g || typeof g.beginPath !== 'function') return;\n"
            "    const r0 = Math.max(2, (Number(w0) || 28) * 0.5), r1 = Math.max(2, (Number(w1) || 22) * 0.5), r2 = Math.max(1.5, (Number(w2) || 15) * 0.5);\n"
            "    const a1 = Math.atan2(jy - y0, jx - x0), a2 = Math.atan2(ey - jy, ex - jx);\n"
            "    const n1x = -Math.sin(a1), n1y = Math.cos(a1), n2x = -Math.sin(a2), n2y = Math.cos(a2);\n"
            "    let jnx = (n1x + n2x) * 0.5, jny = (n1y + n2y) * 0.5;\n"
            "    const jLen = Math.hypot(jnx, jny) || 1;\n"
            "    jnx /= jLen; jny /= jLen;\n"
            "    g.beginPath();\n"
            "    g.moveTo(x0 + n1x * r0, y0 + n1y * r0);\n"
            "    g.quadraticCurveTo(jx + jnx * r1, jy + jny * r1, ex + n2x * r2, ey + n2y * r2);\n"
            "    g.arc(ex, ey, r2, a2 + Math.PI * 0.5, a2 - Math.PI * 0.5, false);\n"
            "    g.quadraticCurveTo(jx - jnx * r1, jy - jny * r1, x0 - n1x * r0, y0 - n1y * r0);\n"
            "    g.arc(x0, y0, r0, a1 - Math.PI * 0.5, a1 + Math.PI * 0.5, false);\n"
            "    g.closePath();\n"
            "  };\n"
            "  const __scCamera = function(g, env, state = {}, drawFn) {\n"
            "    if (!g || !env) return;\n"
            "    const zoom = Ease.clamp(Number(state.zoom) || 1, 0.78, 6.0);\n"
            "    const panLimitX = zoom > 1.01 ? env.W * 0.55 : env.W * 0.22;\n"
            "    const panLimitY = zoom > 1.01 ? env.H * 0.55 : env.H * 0.22;\n"
            "    const panX = Ease.clamp(Number(state.panX) || 0, -panLimitX, panLimitX);\n"
            "    const panY = Ease.clamp(Number(state.panY) || 0, -panLimitY, panLimitY);\n"
            "    const roll = Ease.clamp(Number(state.roll) || 0, -0.06, 0.06);\n"
            "    const shake = Ease.clamp(Number(state.shake) || 0, 0, 18);\n"
            "    const t = Number(state.t) || 0;\n"
            "    const sx = shake ? (Motion.noise1(t * 17, 11) - 0.5) * 2 * shake : 0;\n"
            "    const sy = shake ? (Motion.noise1(t * 19, 29) - 0.5) * 2 * shake : 0;\n"
            "    const apply = () => {\n"
            "      g.translate(env.W / 2 + sx, env.H / 2 + sy);\n"
            "      g.rotate(roll);\n"
            "      g.scale(zoom, zoom);\n"
            "      g.translate(-env.W / 2 - panX, -env.H / 2 - panY);\n"
            "    };\n"
            "    if (typeof drawFn === 'function') { g.save(); apply(); drawFn(g); g.restore(); } else { apply(); }\n"
            "  };\n"
            "  const __scCameraRig = function(g, env, state = {}, drawFn) {\n"
            "    if (!g || !env) return;\n"
            "    const cx = Number.isFinite(state.cx) ? state.cx : env.W / 2;\n"
            "    const cy = Number.isFinite(state.cy) ? state.cy : env.H / 2;\n"
            "    const mapped = {\n"
            "      zoom: Number(state.zoom) || 1,\n"
            "      panX: (Number(state.panX) || 0) + (cx - env.W / 2),\n"
            "      panY: (Number(state.panY) || 0) + (cy - env.H / 2),\n"
            "      roll: Number.isFinite(state.roll) ? state.roll : (Number(state.rotation) || 0),\n"
            "      shake: Number(state.shake) || 0,\n"
            "      t: Number(state.t) || 0,\n"
            "    };\n"
            "    __scCamera(g, env, mapped, drawFn);\n"
            "  };\n"
            "  ShortcliprStyles = Object.assign({}, ShortcliprStyles, {\n"
            "    smoothPath: __scSmoothPath,\n"
            "    pointOnPath: __scPointOnPath,\n"
            "    limbPath: __scLimbPath,\n"
            "    camera: __scCamera,\n"
            "    cameraRig: __scCameraRig,\n"
            "  });\n"
            "}\n"
            "{\n"
            f"  const __scCapMode = {caption_style_json};\n"
            "  const __scRenderCaptions = function(ctx, t, env, rawWords) {\n"
            "    if (__scCapMode === 'off' || __scCapMode === 'none' || !ctx || !env || !Array.isArray(rawWords) || !rawWords.length) return;\n"
            "    if (!rawWords._chunks) {\n"
            "      const words = [];\n"
            "      for (let i = 0; i < rawWords.length; i++) {\n"
            "        const w = rawWords[i];\n"
            "        if (!w || typeof w !== 'object') continue;\n"
            "        const text = String(w.word ?? w.text ?? '').trim();\n"
            "        const start = Number(w.start ?? w.start_time ?? w.startTime);\n"
            "        const end = Number(w.end ?? w.end_time ?? w.endTime);\n"
            "        if (!text || !Number.isFinite(start) || !Number.isFinite(end)) continue;\n"
            "        words.push({ text, start, end: Math.max(start + 0.05, end), idx: words.length });\n"
            "      }\n"
            "      const chunks = []; let cur = []; let curLen = 0;\n"
            "      for (let i = 0; i < words.length; i++) {\n"
            "        const w = words[i]; const prev = cur.length ? cur[cur.length - 1] : null;\n"
            "        const gap = prev ? w.start - prev.end : 0; const endsSentence = prev && /[.!?]$/.test(prev.text);\n"
            "        if (cur.length >= 3 || (cur.length >= 2 && curLen + w.text.length > 17) || gap > 0.45 || endsSentence) {\n"
            "          chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end }); cur = []; curLen = 0;\n"
            "        }\n"
            "        cur.push(w); curLen += w.text.length + 1;\n"
            "      }\n"
            "      if (cur.length) chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });\n"
            "      rawWords._chunks = chunks;\n"
            "    }\n"
            "    const chunks = rawWords._chunks; if (!chunks.length) return;\n"
            "    let active = null;\n"
            "    for (let i = 0; i < chunks.length; i++) {\n"
            "      const ch = chunks[i]; const nextStart = i + 1 < chunks.length ? chunks[i + 1].start : ch.end + 0.35;\n"
            "      if (t >= ch.start && t <= Math.min(ch.end + 0.25, nextStart)) { active = ch; break; }\n"
            "    }\n"
            "    if (!active) return;\n"
            "    const [W, H] = env.px || [env.W, env.H];\n"
            "    const fontSize = Math.round(Ease.clamp(W * 0.054, 30, 68)); const y = Math.round(H * 0.78);\n"
            "    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
            "    const ff = __scCapMode === 'typewriter_noir' ? '\"Liberation Mono\", \"Courier New\", monospace' : '\"Noto Sans\", \"Liberation Sans\", sans-serif';\n"
            "    ctx.font = `900 ${fontSize}px ${ff}`; ctx.textBaseline = 'middle'; ctx.textAlign = 'left'; ctx.lineJoin = 'round'; ctx.miterLimit = 2;\n"
            "    const spaceW = ctx.measureText(' ').width * 0.88; const bCols = ['#fde047', '#38bdf8', '#fb7185', '#4ade80'];\n"
            "    const items = active.words.map((w, idx) => {\n"
            "      const label = __scCapMode === 'typewriter_noir' ? w.text : w.text.toUpperCase();\n"
            "      const isCurrent = t >= w.start && t <= w.end + 0.04; const isPast = t > w.end + 0.04; const isStarted = t >= w.start - 0.02;\n"
            "      const wordProg = Ease.clamp((t - w.start) / Math.max(0.08, w.end - w.start), 0, 1); const age = Math.max(0, t - w.start);\n"
            "      let pop = 1, dy = 0;\n"
            "      if (__scCapMode === 'bounce_multi') { pop = isStarted ? 1 + 0.22 * Math.exp(-age * 11) * Math.sin(age * 26) : 0.01; dy = isStarted ? -10 * Math.exp(-age * 10) * Math.sin(age * 20) : 14; }\n"
            "      else if (__scCapMode === 'neon_cyan') { pop = isCurrent ? 1.08 : 1; dy = isCurrent ? -6 * Math.sin(Ease.clamp(age / 0.18, 0, 1) * Math.PI) : 0; }\n"
            "      else if (__scCapMode === 'pill_lime') { pop = isCurrent ? 1.06 : 1; }\n"
            "      else { pop = isCurrent ? 1 + 0.10 * Math.sin(Ease.clamp(age / 0.15, 0, 1) * Math.PI) : 1; }\n"
            "      return { label, isCurrent, isPast, isStarted, wordProg, pop, dy, width: ctx.measureText(label).width, colorIdx: (w.idx ?? idx) % bCols.length };\n"
            "    });\n"
            "    if (__scCapMode === 'typewriter_noir' && !items.some((it) => it.isStarted)) { ctx.restore(); return; }\n"
            "    const totalW = items.reduce((s, it) => s + it.width, 0) + spaceW * Math.max(0, items.length - 1);\n"
            "    const fit = totalW > W * 0.86 ? (W * 0.86) / totalW : 1; const blockW = totalW * fit; let cursorX = (W - blockW) / 2;\n"
            "    if (__scCapMode === 'karaoke_coral' || __scCapMode === 'typewriter_noir' || __scCapMode === 'pill_lime') {\n"
            "      const padX = Math.round(fontSize * 0.52), padY = Math.round(fontSize * 0.36);\n"
            "      const boxX = cursorX - padX, boxY = y - (fontSize * fit) / 2 - padY, boxW = blockW + padX * 2, boxH = fontSize * fit + padY * 2;\n"
            "      ctx.save(); ctx.fillStyle = __scCapMode === 'typewriter_noir' ? 'rgba(7,10,18,0.84)' : 'rgba(12,16,28,0.72)';\n"
            "      ctx.strokeStyle = __scCapMode === 'typewriter_noir' ? 'rgba(163,230,53,0.45)' : 'rgba(255,255,255,0.16)'; ctx.lineWidth = 2;\n"
            "      ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(boxX, boxY, boxW, boxH, __scCapMode === 'typewriter_noir' ? 10 : Math.round(boxH * 0.36)); else ctx.rect(boxX, boxY, boxW, boxH);\n"
            "      ctx.fill(); ctx.stroke(); ctx.restore();\n"
            "    }\n"
            "    for (let i = 0; i < items.length; i++) {\n"
            "      const it = items[i]; const cx = cursorX + (it.width * fit) / 2;\n"
            "      if (__scCapMode === 'typewriter_noir' && !it.isStarted) { cursorX += (it.width + spaceW) * fit; continue; }\n"
            "      ctx.save(); ctx.translate(cx, y + it.dy); ctx.scale(it.pop * fit, it.pop * fit); ctx.translate(-it.width / 2, 0);\n"
            "      if (__scCapMode === 'pill_lime' && it.isCurrent) {\n"
            "        const px = Math.round(fontSize * 0.24), py = Math.round(fontSize * 0.18);\n"
            "        ctx.fillStyle = '#bdff32'; ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(-px, -fontSize / 2 - py, it.width + px * 2, fontSize + py * 2, Math.round(fontSize * 0.28)); else ctx.rect(-px, -fontSize / 2 - py, it.width + px * 2, fontSize + py * 2); ctx.fill();\n"
            "        ctx.fillStyle = '#111111'; ctx.fillText(it.label, 0, 0);\n"
            "      } else if (__scCapMode === 'neon_cyan') {\n"
            "        ctx.shadowColor = it.isCurrent ? '#ff2e93' : '#00f0ff'; ctx.shadowBlur = it.isCurrent ? Math.round(fontSize * 0.55) : Math.round(fontSize * 0.22);\n"
            "        ctx.strokeStyle = '#070a14'; ctx.lineWidth = Math.max(5, Math.round(fontSize * 0.18)); ctx.strokeText(it.label, 0, 0);\n"
            "        ctx.fillStyle = it.isCurrent ? '#00f0ff' : '#f8fafc'; ctx.fillText(it.label, 0, 0);\n"
            "      } else if (__scCapMode === 'karaoke_coral') {\n"
            "        ctx.fillStyle = 'rgba(248,250,252,0.45)'; ctx.fillText(it.label, 0, 0);\n"
            "        const fr = it.isPast ? 1 : (it.isCurrent ? it.wordProg : 0);\n"
            "        if (fr > 0.01) { ctx.save(); ctx.beginPath(); ctx.rect(0, -fontSize, it.width * fr, fontSize * 2); ctx.clip(); ctx.fillStyle = it.isCurrent ? '#ff6b4a' : '#38bdf8'; ctx.fillText(it.label, 0, 0); ctx.restore(); }\n"
            "      } else if (__scCapMode === 'typewriter_noir') {\n"
            "        ctx.fillStyle = it.isCurrent ? '#a3e635' : '#f8fafc'; ctx.fillText(it.label, 0, 0);\n"
            "        if (it.isCurrent) { ctx.fillStyle = '#a3e635'; ctx.fillRect(it.width + 6, -fontSize * 0.38, Math.max(6, fontSize * 0.16), fontSize * 0.76); }\n"
            "      } else if (__scCapMode === 'bounce_multi') {\n"
            "        ctx.shadowColor = 'rgba(0,0,0,0.5)'; ctx.shadowBlur = Math.round(fontSize * 0.18); ctx.shadowOffsetY = Math.round(fontSize * 0.08);\n"
            "        ctx.strokeStyle = '#111111'; ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.22)); ctx.strokeText(it.label, 0, 0);\n"
            "        ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.fillStyle = it.isCurrent ? bCols[it.colorIdx] : '#ffffff'; ctx.fillText(it.label, 0, 0);\n"
            "      } else {\n"
            "        ctx.shadowColor = 'rgba(0,0,0,0.45)'; ctx.shadowBlur = Math.round(fontSize * 0.18); ctx.shadowOffsetY = Math.round(fontSize * 0.08);\n"
            "        ctx.strokeStyle = '#111111'; ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.22)); ctx.strokeText(it.label, 0, 0);\n"
            "        ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0; ctx.fillStyle = it.isCurrent ? '#facc15' : '#ffffff'; ctx.fillText(it.label, 0, 0);\n"
            "      }\n"
            "      ctx.restore(); cursorX += (it.width + spaceW) * fit;\n"
            "    }\n"
            "    ctx.restore();\n"
            "  };\n"
            "  ShortcliprStyles = Object.assign({}, ShortcliprStyles, { renderCaptions: __scRenderCaptions });\n"
            "}\n"
            "{\n"
            "  const __scDrawShotImage = function(g, shotIndex, env, opts = {}) {\n"
            "    if (!g || !env) return false;\n"
            "    const map = env.state && env.state.shotImages;\n"
            "    const img = map && (map[shotIndex] || map[String(shotIndex)]);\n"
            "    if (!img) return false;\n"
            "    const iw = Number(img.naturalWidth || img.width) || env.W;\n"
            "    const ih = Number(img.naturalHeight || img.height) || env.H;\n"
            "    if (iw <= 0 || ih <= 0) return false;\n"
            "    const t = Number(opts.t) || 0;\n"
            "    const dur = Math.max(0.25, Number(opts.duration) || 4);\n"
            "    const u = Ease.inOut(Ease.clamp(t / dur, 0, 1));\n"
            "    const fx1 = Ease.clamp(Number.isFinite(opts.fx) ? opts.fx : 0.5, 0.1, 0.9);\n"
            "    const fy1 = Ease.clamp(Number.isFinite(opts.fy) ? opts.fy : 0.42, 0.1, 0.9);\n"
            "    const fx2 = Ease.clamp(Number.isFinite(opts.fx2) ? opts.fx2 : fx1, 0.1, 0.9);\n"
            "    const fy2 = Ease.clamp(Number.isFinite(opts.fy2) ? opts.fy2 : fy1, 0.1, 0.9);\n"
            "    const fx = Ease.lerp(fx1, fx2, u);\n"
            "    const fy = Ease.lerp(fy1, fy2, u);\n"
            "    const z0 = Ease.clamp(Number.isFinite(opts.zoomFrom) ? opts.zoomFrom : 1.04, 1.0, 1.65);\n"
            "    const z1 = Ease.clamp(Number.isFinite(opts.zoomTo) ? opts.zoomTo : 1.15, 1.0, 1.65);\n"
            "    const breathe = Number.isFinite(opts.breathe) ? opts.breathe : 0.007;\n"
            "    const zoom = Ease.lerp(z0, z1, u) + Math.sin(t * 1.4) * breathe;\n"
            "    const rot = (Number(opts.rotate) || 0) * (u - 0.5) + Math.sin(t * 0.7) * 0.003;\n"
            "    const cover = Math.max(env.W / iw, env.H / ih);\n"
            "    const dw = iw * cover;\n"
            "    const dh = ih * cover;\n"
            "    const maxShiftX = Math.max(0, (dw * zoom - env.W) * 0.48);\n"
            "    const maxShiftY = Math.max(0, (dh * zoom - env.H) * 0.48);\n"
            "    const targetPanX = (0.5 - fx) * env.W * (zoom - 1) * 0.85 + (Number(opts.panX) || 0) * u;\n"
            "    const targetPanY = (0.5 - fy) * env.H * (zoom - 1) * 0.85 + (Number(opts.panY) || 0) * u;\n"
            "    const px = Ease.clamp(targetPanX, -maxShiftX, maxShiftX);\n"
            "    const py = Ease.clamp(targetPanY, -maxShiftY, maxShiftY);\n"
            "    g.save();\n"
            "    g.translate(env.W * 0.5 + px, env.H * 0.5 + py);\n"
            "    g.rotate(rot);\n"
            "    g.scale(zoom, zoom);\n"
            "    g.drawImage(img, -dw * 0.5, -dh * 0.5, dw, dh);\n"
            "    g.restore();\n"
            "    const vig = Ease.clamp(Number.isFinite(opts.vignette) ? opts.vignette : 0.22, 0, 0.65);\n"
            "    if (vig > 0.01) {\n"
            "      g.save();\n"
            "      const vg = g.createRadialGradient(env.W * fx, env.H * fy, Math.min(env.W, env.H) * 0.28, env.W * 0.5, env.H * 0.5, Math.max(env.W, env.H) * 0.78);\n"
            "      vg.addColorStop(0, 'rgba(0,0,0,0)');\n"
            "      vg.addColorStop(1, `rgba(6,10,18,${vig.toFixed(3)})`);\n"
            "      g.fillStyle = vg;\n"
            "      g.fillRect(0, 0, env.W, env.H);\n"
            "      g.restore();\n"
            "    }\n"
            "    return true;\n"
            "  };\n"
            "  const __scDrawImageAtmosphere = function(g, env, t = 0, opts = {}) {\n"
            "    if (!g || !env) return;\n"
            "    const lx = Ease.clamp(Number.isFinite(opts.lightX) ? opts.lightX : 0.25, 0, 1) * env.W;\n"
            "    const ly = Ease.clamp(Number.isFinite(opts.lightY) ? opts.lightY : 0.18, 0, 1) * env.H;\n"
            "    const lcol = typeof opts.lightColor === 'string' && opts.lightColor ? opts.lightColor : '#ffe8a3';\n"
            "    const intensity = opts.lightIntensity === 'strong' ? 0.32 : (opts.lightIntensity === 'medium' ? 0.22 : 0.14);\n"
            "    const fxList = Array.isArray(opts.fx) ? opts.fx : ['dust_motes'];\n"
            "    if (fxList.includes('sunbeams') || fxList.includes('lens_glow')) {\n"
            "      if (ShortcliprStyles.lightBeam) {\n"
            "        ShortcliprStyles.lightBeam(g, lx, ly, env.W * 0.55 + Math.sin(t * 0.5) * 40, env.H * 0.85, 24, env.W * 0.36, lcol, intensity * 0.85);\n"
            "      }\n"
            "      if (ShortcliprStyles.glow) {\n"
            "        ShortcliprStyles.glow(g, lx, ly, Math.max(env.W, env.H) * 0.34, lcol, intensity);\n"
            "      }\n"
            "    }\n"
            "    if (ShortcliprStyles.particles) {\n"
            "      if (fxList.includes('sparkles')) {\n"
            "        ShortcliprStyles.particles(g, env, t, 26, lcol, { size: 3.5, speed: 24, mode: 'float' });\n"
            "      } else if (fxList.includes('snow')) {\n"
            "        ShortcliprStyles.particles(g, env, t, 34, 'rgba(245,250,255,0.55)', { size: 4, speed: 42, mode: 'fall' });\n"
            "      } else if (fxList.includes('dust_motes')) {\n"
            "        ShortcliprStyles.particles(g, env, t, 20, 'rgba(255,250,235,0.28)', { size: 2.8, speed: 14, mode: 'float' });\n"
            "      }\n"
            "    }\n"
            "    if (fxList.includes('rain')) {\n"
            "      g.save();\n"
            "      g.strokeStyle = 'rgba(210,232,255,0.34)';\n"
            "      g.lineWidth = 1.6;\n"
            "      const rand = Motion.rng(9137);\n"
            "      g.beginPath();\n"
            "      for (let i = 0; i < 48; i++) {\n"
            "        const rx = ((rand() * env.W + t * 120) % (env.W + 120)) - 60;\n"
            "        const ry = ((rand() * env.H + t * 920) % (env.H + 120)) - 60;\n"
            "        g.moveTo(rx, ry);\n"
            "        g.lineTo(rx - 10, ry + 34);\n"
            "      }\n"
            "      g.stroke();\n"
            "      g.restore();\n"
            "    }\n"
            "  };\n"
            "  ShortcliprStyles = Object.assign({}, ShortcliprStyles, {\n"
            "    drawShotImage: __scDrawShotImage,\n"
            "    drawImageAtmosphere: __scDrawImageAtmosphere,\n"
            "  });\n"
            "}\n"
        )
        safe_cap_ratio = 0.72 if logical[1] > logical[0] else 0.74
        stage_geo_binding = (
            "const STAGE_GEO = {\n"
            f"  W: {int(logical[0])},\n"
            f"  H: {int(logical[1])},\n"
            f"  floorTopY: {round(logical[1] * 0.65)},\n"
            f"  floorStandY: {round(logical[1] * 0.775)},\n"
            f"  counterTopY: {round(logical[1] * 0.66)},\n"
            f"  safeCaptionY: {round(logical[1] * safe_cap_ratio)},\n"
            "  frameChar(shotScale, yOffset = 0) {\n"
            "    const s = String(shotScale || 'medium').toLowerCase();\n"
            "    const isPortrait = this.H > this.W;\n"
            "    let baseY, scale, showShadow;\n"
            "    if (s.includes('extreme') || s === 'macro_closeup') {\n"
            "      scale = isPortrait ? 2.55 : 1.85;\n"
            "      baseY = Math.round((isPortrait ? 0.89 : 1.02) * this.H);\n"
            "      showShadow = false;\n"
            "    } else if (s.includes('close')) {\n"
            "      scale = isPortrait ? 2.0 : 1.45;\n"
            "      baseY = Math.round((isPortrait ? 0.80 : 0.91) * this.H);\n"
            "      showShadow = false;\n"
            "    } else if (s.includes('wide') || s.includes('establish')) {\n"
            "      scale = isPortrait ? 1.18 : 0.90;\n"
            "      baseY = this.floorStandY;\n"
            "      showShadow = true;\n"
            "    } else {\n"
            "      scale = isPortrait ? 1.55 : 1.15;\n"
            "      baseY = Math.round((isPortrait ? 0.79 : 0.86) * this.H);\n"
            "      showShadow = false;\n"
            "    }\n"
            "    return { y: baseY + (Number(yOffset) || 0), scale, showShadow };\n"
            "  },\n"
            "};\n"
            if "STAGE_GEO" not in shared_declared else ""
        )
        preamble = f"{runtime_polyfill}{palette_setup}{style_bindings}{ease_bindings}{mix_binding}{motion_bindings}{stage_geo_binding}{safety_backdrop}"
        use_post = style_id not in {"pixel-art", "blueprint", "line", "isometric-technical"}
        post_line = f"  post(ctx,t,env) {{ ShortcliprStyles.postProcess(ctx,t,env,{style_id_json}); }}\n" if use_post else ""
        return (
            "// ShortClipr studio Drawn-by-Code film. Generated code is untrusted input.\n"
            f"// Visual style: {style_id}\n"
            f"{preamble}{shared_js}\n{function_source}\n"
            "Motion.scene({\n"
            "  uses: ['styles/shortclipr.js', 'styles/motion-fx.js', 'styles/studio-kit.js'],\n"
            "  fps: 30,\n"
            f"  duration: {duration},\n"
            f"  logical: {json.dumps(logical)},\n"
            f"  shots: [{','.join(ranges)}],\n"
            f"  draw(g,t,env) {{ {' '.join(dispatch)} }},\n"
            f"{post_line}"
            "});\n"
        )

    @staticmethod
    def validate_source(source: str, duration: int, logical: list[int]) -> None:
        if not 200 <= len(source) <= MAX_FILM_SOURCE:
            raise ValueError("Generated animation source length is outside allowed bounds")
        if len(re.findall(r"\bMotion\s*\.\s*scene\s*\(", source)) != 1:
            raise ValueError("Source must contain exactly one Motion.scene declaration")
        if not re.search(r"\bfps\s*:\s*30\b", source):
            raise ValueError("Animation source must declare fps: 30")
        if not re.search(rf"\bduration\s*:\s*{duration}(?:\.0+)?\b", source):
            raise ValueError(f"Animation source must declare duration: {duration}")
        compact = re.sub(r"\s+", "", source)
        if f"logical:{json.dumps(logical, separators=(',', ':'))}" not in compact:
            raise ValueError("Animation canvas does not match project aspect ratio")
        validate_generated_fragment(source, "Assembled animation", MAX_FILM_SOURCE)
