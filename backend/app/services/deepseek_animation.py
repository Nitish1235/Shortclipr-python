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

from ..core.config import Settings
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
from .shot_design_contracts import build_visual_continuity_contract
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


_TOOLKIT_REFERENCE = """
CORE RUNTIME PRIMITIVES (pre-loaded globals — never redefine them):
1. Ease:
   - Ease.clamp(x, a, b), Ease.seg(t, a, b), Ease.lerp(a, b, u), Ease.lerpPt(p, q, u)
   - Ease.inOut(u), Ease.out(u), Ease.in(u), Ease.back(u)
   (Never call bare mix() — use Ease.lerp(a, b, u).)
2. Motion:
   - Motion.rng(seed) -> deterministic PRNG fn returning [0, 1)
   - Motion.noise1(seed, x) -> smooth deterministic noise in [-1, 1]
   - Motion.keys(frames, t, Ease.inOut) -> interpolates [[t0, v0], [t1, v1], ...]
3. Core ShortcliprStyles (minimal lighting, shading & camera primitives):
   - ShortcliprStyles.palette(styleId) -> { bg, bg2, ink, paper, primary, accent, secondary, shadow, highlight }
   - ShortcliprStyles.backdrop(g, styleId, env, t) -> studio gradient backdrop
   - ShortcliprStyles.shadedShape(g, (ctx) => { /* trace closed path */ }, { fill, stroke, lineWidth=2.5, shadowBlur=18, shadowY=9, highlight='rgba(255,255,255,0.34)', innerShadow='rgba(8,12,24,0.18)' })
   - ShortcliprStyles.clayShape(g, (ctx) => { /* trace path */ }, { fill, stroke, lineWidth })
   - ShortcliprStyles.paperLayer(g, (ctx) => { /* trace path */ }, { fill, edge, lineWidth, blur=12, offsetY=7 })
   - ShortcliprStyles.glow(g, x, y, r, color='#ffdd99', alpha=0.35)
   - ShortcliprStyles.lightBeam(g, x0, y0, x1, y1, r0=16, r1=150, color='#ffe8a3', alpha=0.24)
   - ShortcliprStyles.particles(g, seed, count, t, { x: 0, y: 0, w: env.W, h: env.H }, { color: 'rgba(255,255,255,0.35)', minR: 2, maxR: 5, speed: 28, mode: 'drift'|'rise'|'fall'|'sparkle'|'stream', alpha: 0.7 })
   - ShortcliprStyles.spring(t, start=0, stiffness=180, damping=14) -> damped spring 0 -> 1
   - ShortcliprStyles.cameraRig(g, env, { cx, cy, zoom, rotation, shake, t }) -> smooth 2D zoom/pan camera (always wrap in g.save()/g.restore())
4. BESPOKE MOTION & FX CODE (REQUIRED):
   - Write your OWN custom, style-authentic Canvas 2D functions on the fly for whatever each shot needs:
     characters, limbs, custom curves/paths, squash & stretch, anticipation, spinning radial bursts, speed lines,
     smear frames, impact shakes/flashes, dust bursts, halftone textures, and custom reaction FX.
   - Do NOT rely on generic predefined comic/character/FX presets (`drawCharacterRig`, `solveIK`, `drawLimb`, `radialBurst`, `speedLines`, `smearStreak`, `impactShake`, `impactFlash`, `dustBurst`, `halftone`).
""".strip()

_CRAFT_REFERENCE_SNIPPET = """
STUDIO 2.5D SPATIAL ANIMATION CRAFT (IMAGE → PURE CANVAS 2D CODE → LIVING MOTION):
1. FAITHFUL VISUAL-GRAPHY TRANSLATION FROM REFERENCE KEYFRAME + VISION SPATIAL TELEMETRY:
   - Study both the attached FLUX.2 reference keyframe AND its `visual_analysis` JSON (`subject_boxes`, `background_regions`, `characters`, `objects`, `depth_estimates`, `occlusion_relationships`, `animation_anchors`, `light_source`, `horizon_y`).
   - Build rich, volumetric Canvas 2D artwork (`shadedShape`, `clayShape`, `paperLayer`, custom Bezier paths, multi-stop linear/radial gradients, rim highlights, atmospheric haze) — NEVER draw a static raster image (`drawShotImage` is FORBIDDEN) and NEVER reduce characters to stickmen or flat unfilled blobs.
2. FULL PHYSICAL CHARACTER ANIMATION VIA HIERARCHICAL NESTED PIVOTS (NEVER STIFF BLINKING STATUES, NEVER DETACHED PIECES):
   - Place every character at its exact normalized `position` and `scale` from `visual_analysis.characters` anchored at `character.anchor` (grounded feet/base).
   - Build EVERY character with a **strict parent-child nested transform hierarchy** so limbs/head/face move physically and naturally while remaining 100% connected at every joint (ZERO floating pieces!):
     • Root (`g.translate(ax, ay); g.scale(sx, sy); g.rotate(torsoLean)`): whole-body squash/stretch, crouch, jump arc, weight shift, and walking/running bounce.
     • Legs nested at hip pivots (`g.translate(hipX, hipY); g.rotate(legAngle)`): natural stride cycles, knee bends, and grounded foot planting.
     • Arms/Forearms nested at shoulder & elbow pivots (`g.translate(shX, shY); g.rotate(armAngle)`): expressive gesturing, waving, pointing, punching, reaching, holding props, or flailing in panic — always overlap the shoulder/elbow sockets so limbs never detach!
     • Head nested at neck pivot (`g.translate(0, neckY); g.rotate(headTilt)`): nods, turns, recoils, hair/hat secondary follow-through, and **live facial acting inside head-local coords** (talking/screaming mouth open-close, jaw drops, bulging/squinting eyes, darting pupils, tilting brows, blinks).
   - NEVER leave a character standing frozen and only blinking! Every character shot MUST show clear physical acting across `t` (Setup Pose → Anticipation → Action/Reaction Pose) matching the narration beat!
3. TRUE 2.5D DEPTH, PARALLAX, OCCLUSION ORDER & INDEPENDENT OBJECT MOTION:
   - Strictly obey `visual_analysis.depth_estimates.layers` (`depth_z`, `parallax_speed`) and `visual_analysis.background_regions` (`y_min`, `y_max`, `parallax_factor`) so far layers move slowly (0.2x–0.4x), midground moves medium (0.6x–0.85x), and foreground moves faster (1.15x–1.4x) for genuine 2.5D camera depth!
   - Strictly obey `visual_analysis.occlusion_relationships`: EVERY `back_id` MUST be drawn BEFORE its `front_id` so objects, vehicles, and props NEVER clip or appear through one another!
   - Animate EVERY movable entry in `visual_analysis.objects` (vehicles, machinery, props, foliage, water, light fixtures) independently using its exact normalized `position`, `pivot`, `motion_type`, and `motion_vector`!
   - Originate ALL pivots, breathing motion, ground shadows, light beams, and particle emitters from the exact coordinates in `visual_analysis.animation_anchors` and `visual_analysis.light_source`!
   - Use subtle camera drift/push-in only as a secondary accent — 90% of the motion MUST come from the multi-plane 2.5D parallax, living objects, environment, and anchored subjects inside the scene!
4. Deterministic & 30 FPS CPU-Fast:
   - Always pair `g.save()` / `g.restore()` around transforms, `globalCompositeOperation`, `g.clip()`, and `cameraRig`. Use `Motion.rng` / `Motion.noise1` (never `Math.random`, `Date`, `performance`, `window`, `document`, `fetch`, `eval`, or `mix()`). Avoid `g.filter`, `getImageData`/`putImageData`, and `shadowBlur > 0` inside tight particle loops.
""".strip()


class DeepSeekAnimationCompiler:
    """Compiles a Visual Bible + Storyboard into cohesive, pure Canvas 2D films."""

    def __init__(self, settings: Settings):
        self.model = settings.OPENAI_LUNA_MODEL or "gpt-6-luna"
        self.max_output_tokens = settings.DEEPSEEK_MAX_OUTPUT_TOKENS
        self.max_parallel_shots = max(1, min(8, settings.DEEPSEEK_MAX_PARALLEL_SHOTS))
        self.enable_thinking = False
        self.shared_reasoning_effort = "none"
        self.client = (
            AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=360.0,
                max_retries=0,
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

        try:
            response = await self.client.chat.completions.create(**kwargs)
        except Exception as api_err:
            if "reasoning_effort" in str(api_err) and "reasoning_effort" in kwargs:
                logger.warning(
                    "openai.animation.reasoning_effort_fallback",
                    extra={"label": label, "error": str(api_err)[:300]},
                )
                kwargs.pop("reasoning_effort", None)
                response = await self.client.chat.completions.create(**kwargs)
            else:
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
        drop = {"image_prompt", "start_frame", "end_frame", "visual_mode", "index"}
        out: dict[str, Any] = {}
        for k, v in scene.items():
            if k in drop or v is None or v == "" or v == [] or v == {}:
                continue
            out[k] = v
        return out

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
    ) -> tuple[str, list[dict[str, Any]]]:
        """3-Pass screenshot-to-code -> Joint Image+Code Analysis -> Surgical Animation pipeline."""
        assets_map = shot_assets or {}
        image_bytes_map = shot_image_bytes or {}
        vd_json = json.dumps(visual_direction, ensure_ascii=False, separators=(",", ":"))
        bible_summary = json.dumps({
            "style_id": visual_bible.get("style_id"),
            "style_notes": str(visual_bible.get("style_notes", ""))[:260],
            "characters": [{"id": c.get("id"), "name": c.get("name"), "design": c.get("design", {})} for c in visual_bible.get("characters", [])],
        }, ensure_ascii=False, separators=(",", ":"))

        shared_prompt = (
            f"Write a concise shared Canvas 2D JS foundation for a {logical[0]}x{logical[1]} ({aspect}) `{style_id}` film.\n"
            "Define:\n"
            f"1. `const PALETTE = ...;` and `const STAGE = {{ W:{logical[0]}, H:{logical[1]}, horizonY:..., safeCaptionY:{round(logical[1] * (0.72 if aspect == '9:16' else 0.74))} }};`\n"
            "2. 2-4 lightweight reusable shading/shadow/atmosphere helpers with a 1-line `//` comment above each.\n"
            "3. Do NOT call `Motion.scene(...)`. Return raw executable JavaScript only.\n\n"
            f"{_TOOLKIT_REFERENCE}\n\n"
            f"VISUAL DIRECTION: {vd_json}\n"
            f"VISUAL BIBLE: {bible_summary}"
        )

        shared_js = await self._code_completion(
            "You are a senior Canvas 2D engineer. Return concise, clean, executable JavaScript only.",
            shared_prompt,
            min(self.max_output_tokens, 8192),
            label="Shared visual kit",
            enable_thinking=self.enable_thinking,
        )
        shared_js = self._strip_motion_scene_call(shared_js)
        if not isinstance(shared_js, str) or len(shared_js) > MAX_SHARED_SOURCE:
            raise ValueError("Shared visual kit source length is outside allowed bounds")

        # ── Reusable Master Character Rig Compilation (Code-Driven Character Consistency) ──
        # For every recurring character (appearing in 2+ shots), compile ONE high-craft, unified
        # Canvas 2D function `drawChar_<id>(g, x, y, acting)` from its FIRST appearance Runware image
        # into `shared_js`. Proceeding scenes adapt their new Runware backgrounds/angles/props and
        # place this exact character into the scene, while any NEW characters are drawn fresh at full quality.
        def _safe_char_fn(cid: str) -> str:
            cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", cid.strip()).strip("_") or "hero"
            return f"drawChar_{cleaned[:28]}"

        char_appearances: dict[str, list[int]] = {}
        for sc in scenes:
            s_idx = int(sc["index"])
            for raw_cid in sc.get("characters") or []:
                cid = str(raw_cid or "").strip()
                if cid:
                    char_appearances.setdefault(cid, []).append(s_idx)

        bible_chars_by_id: dict[str, dict[str, Any]] = {}
        for c in visual_bible.get("characters") or []:
            if isinstance(c, dict):
                cid = str(c.get("id") or "").strip()
                if cid:
                    bible_chars_by_id[cid] = c

        recurring_cast: dict[str, dict[str, Any]] = {}
        for cid, shot_list in char_appearances.items():
            if len(shot_list) < 2:
                continue
            first_img_shot = next((idx for idx in shot_list if idx in image_bytes_map), None)
            recurring_cast[cid] = {
                "id": cid,
                "fn_name": _safe_char_fn(cid),
                "first_shot": first_img_shot if first_img_shot is not None else shot_list[0],
                "has_ref_image": first_img_shot is not None,
                "shots": shot_list,
                "spec": bible_chars_by_id.get(cid, {"id": cid, "name": cid}),
            }
            if len(recurring_cast) >= 4:
                break

        semaphore = asyncio.Semaphore(self.max_parallel_shots)

        if recurring_cast:
            char_system_prompt = (
                f"ROLE: Lead 2D Comic & Anime Character Illustrator writing ONE reusable, broadcast-studio-grade Canvas 2D character rig for a `{style_id}` film.\n"
                f"STYLE & MOTION DIRECTION:\n{art_direction_instructions}\n\n"
                "ILLUSTRATION-GRADE CHARACTER ART CRAFT (CRITICAL — REAL COMIC/ANIME ILLUSTRATION, ZERO CRUDE GEOMETRIC SHAPES!):\n"
                "1. BAN PRIMITIVE SHAPE CHARACTERS: NEVER draw a raw `g.arc` circle head, sausage-oval torso, rectangle limbs, stick arms, dot eyes, or single-line U-mouth! Every silhouette MUST be hand-sculpted with organic `beginPath()` + `bezierCurveTo()` / `quadraticCurveTo()` contours matching professional 2D cartoon / graphic-novel / anime studio art.\n"
                "2. VARIABLE-WEIGHT INK OUTLINES & CEL SHADING:\n"
                "   - Use confident dark-tinted ink contours (`lineCap='round'`, `lineJoin='round'`, thick `4.2–5.5px` outer silhouette strokes, crisp `1.6–2.4px` inner detail lines for facial creases, hair strands, collar seams, sleeve folds, and knuckles).\n"
                "   - Apply 2-tone cel shading clipped cleanly inside silhouettes (`g.save(); g.clip(); ... g.restore()`) plus directional rim highlights and blush/stress accents so characters feel volumetric and alive!\n"
                "3. ULTRA-DETAILED EXPRESSIVE FACE (`drawHead`):\n"
                "   - Sculpted organic jawline, cheekbones, chin, distinct nose (bridge + tip shadow), and ears with inner fold.\n"
                "   - Layered Hair: draw back hair volume BEHIND the head, then sculpted front bangs/tufts/locks with pointed bezier tips OVER the forehead, plus a cel-shadow band and specular hair highlight ribbon.\n"
                "   - Expressive Studio Eyes: large sculpted sclera with subtle upper-lid shadow, colored iris with outer ring, dynamic pupil (`pupilScale` shrinks to pinpoint in shock/panic, dilates in wonder), bright specular catchlights, thick upper lash/eyelid curve, optional stress lines/blush, and thick sculpted eyebrows (`browTilt`) that slam down in rage, arch high in shock, or pinch up in worry.\n"
                "   - Dynamic Sculpted Mouth & Jaw (`expr`, `mouthOpen`, `jawDrop`): closed smirk/frown/grit-teeth, talking syllable shapes (dark oral cavity + upper tooth ridge + wavy pink tongue + chin crease), and huge comic wild-take scream/shock jaw drop!\n"
                "4. REAL ARTICULATED HANDS & TAILORED CLOTHING:\n"
                "   - Draw real hands with palm, thumb, and curved fingers (open gesture, pointing, clenched fist) — NEVER circle mittens.\n"
                "   - Draw tailored outfits with collar/neckband, sleeve cuffs, torso/elbow/knee folds, belt/pockets/straps, and detailed shoes with soles.\n"
                "5. CANONICAL CHARACTER GEOMETRY & RIG CONTRACT (PROPER PROPORTIONS + ZERO FLOATING + FULL ACTING):\n"
                "   - Define ONE top-level function: `function drawChar_<id>(g, x, y, acting = {}) { ... }` where `(x, y)` is the EXACT GROUND CONTACT POINT at the bottom of the character's feet.\n"
                "   - MANDATORY CANONICAL SIZE (AT `scale = 1.0`): **440 logical pixels tall** from feet (`y = 0`) to top of head (`y = -440`):\n"
                "     • Grounded contact shadow ellipse drawn RIGHT AT local `(0, 0)` so the character NEVER floats above its shadow.\n"
                "     • Legs/feet: `y = 0` up to hips `y = -155` (hinged at hip & knee pivots for real walking `stride` & `crouch` bends).\n"
                "     • Torso/outfit: `y = -150` up to shoulders `y = -295` (solid connected body, ~130px wide).\n"
                "     • Arms & Forearms: nested at shoulder pivots `(±62, -280)` and elbow pivots `(0, 72)` with overlapping joints so `armL`, `armR`, `elbowL`, `elbowR` drive natural waving, pointing, gesturing, hands-on-head panic, and prop holding.\n"
                "     • Head & Face: nested at neck pivot `(0, -300)` spanning `y = -300` to `-440` (~140px tall head!).\n"
                "   - Support full physical & facial `acting` fields with safe defaults: `{ scale=1, facing=1, lean=0, crouch=0, jumpY=0, squash=0, stride=0, armL=0, armR=0, elbowL=0, elbowR=0, headTilt=0, lookX=0, expr='neutral', eyeScale=1, pupilScale=1, blink=0, browTilt=0, jawDrop=0, mouthOpen=0 }`.\n"
                "6. Keep the function clean (~140-220 lines, clean bezier helpers, no verbose comments) and put a 1-line `//` comment above the function. NEVER call `Motion.scene`, `drawShotImage`, `Math.random`, or `g.filter`. Return raw executable JS only.\n\n"
                f"{_TOOLKIT_REFERENCE}"
            )

            async def _compile_master_char(entry: dict[str, Any]) -> str:
                ref_img = image_bytes_map.get(entry["first_shot"]) if entry.get("has_ref_image") else None
                char_user = (
                    f"Write `function {entry['fn_name']}(g, x, y, acting = {{}})` for character `{entry['id']}` "
                    f"(appearing in shots {', '.join(str(s + 1) for s in entry['shots'])}).\n"
                    "Draw this character at FULL comic/anime studio illustration quality — sculpted bezier head/jaw/hair/face/eyes/mouth/hands/clothes, "
                    "variable-weight ink outlines, and 2-tone cel shading + rim highlights matching the spec below.\n"
                    f"CHARACTER SPEC: {json.dumps(entry['spec'], ensure_ascii=False, separators=(',', ':'))}"
                )
                async with semaphore:
                    try:
                        code = await self._code_completion(
                            char_system_prompt,
                            char_user,
                            min(self.max_output_tokens, 12288),
                            label=f"Master character {entry['fn_name']}",
                            enable_thinking=self.enable_thinking,
                            images=[ref_img] if ref_img is not None else None,
                            image_detail="high" if ref_img is not None else "low",
                        )
                    except Exception as char_err:
                        if "OPENAI_API_KEY" in str(char_err):
                            raise
                        logger.warning(
                            "deepseek.animation.master_char_failed_fallback_to_per_shot",
                            extra={"expected_fn": entry["fn_name"], "error": str(char_err)[:300]},
                        )
                        return ""
                code = self._strip_motion_scene_call(code)
                if f"function {entry['fn_name']}" not in code:
                    logger.warning(
                        "deepseek.animation.master_char_missing_fn",
                        extra={"expected_fn": entry["fn_name"]},
                    )
                    return ""
                return code

            master_char_blocks = await _gather_cancel_on_error(
                *(_compile_master_char(entry) for entry in recurring_cast.values())
            )
            valid_blocks: list[str] = []
            for (cid, entry), block in zip(list(recurring_cast.items()), master_char_blocks, strict=True):
                if block and block.strip():
                    valid_blocks.append(block.strip())
                else:
                    recurring_cast.pop(cid, None)
            if valid_blocks:
                combined_shared = shared_js + "\n\n// ── Master Reusable Cast Functions ──\n" + "\n\n".join(valid_blocks)
                if len(combined_shared) <= MAX_SHARED_SOURCE:
                    shared_js = combined_shared

        shared_signatures = extract_shared_function_signatures(shared_js)
        shared_api_doc = "\n".join(
            f"- {item['signature']}" + (f" // {item['doc']}" if item["doc"] else "")
            for item in shared_signatures
        ) or "(Draw directly with Canvas 2D + ShortcliprStyles.)"
        shared_constants = self._extract_shared_constants(shared_js)
        constants_block = f"\nSHARED CONSTANTS:\n{shared_constants}\n" if shared_constants else ""

        safe_caption_y = round(logical[1] * (0.72 if aspect == "9:16" else 0.74))

        # Pass 1 (screenshot-to-code): 100% static prompt across all shots for OpenAI prompt caching!
        replicate_system_prompt = (
            f"ROLE: Expert screenshot-to-code Canvas 2D engineer replicating a reference keyframe onto a {logical[0]}x{logical[1]} canvas.\n"
            "GOAL (PASS 1 — STATIC VISUAL REPLICATION + REALISTIC CHARACTER PLACEMENT & SCALE, NO ANIMATION YET):\n"
            "1. Faithfully replicate the attached image's exact scene, background, camera framing, furniture, props, lighting, and shadows in clean Canvas 2D JS.\n"
            "2. Structure the body into named semantic local helper functions called in back-to-front order (e.g., `drawBgSky()`, `drawMidground()`, `drawCharacters()`, `drawForegroundProps()`, `drawLighting()`).\n"
            "3. CHARACTER CONTINUITY, GROUNDING & REALISTIC SCALE (CRITICAL — NEVER TINY OR FLOATING!):\n"
            "   - Every shared `drawChar_<id>(g, x, y, acting)` is **440px tall at `scale: 1.0`** with `(x, y)` at the **bottom of their feet**.\n"
            f"   - ALWAYS plant standing characters ON the actual floor/rug/ground plane (`y` around `{round(logical[1]*0.68)}`–`{round(logical[1]*0.78)}`, `scale: 0.95`–`1.35` for medium/full shots; `scale: 1.5`–`2.1` with base `y` around `{round(logical[1]*0.82)}`–`{round(logical[1]*0.92)}` for close-up reaction shots!).\n"
            "   - Characters MUST be proportional to the room & furniture (a standing person is taller than a backpack, table, or armchair — NEVER draw tiny miniature dolls, NEVER float characters near the ceiling, NEVER place characters inside a TV screen, on a window sill, or floating on walls/bookshelves!).\n"
            "   - When sitting on a couch/bed or standing behind a table, paint the foreground table/armrest AFTER the character's lower body for true occlusion.\n"
            "   - If `REUSE_EXISTING_CHARACTERS` lists shared `drawChar_<id>(...)`, PLACE those exact shared functions with matching `scale`, `facing`, `expr`, and pose! If `NEW_CHARACTERS_TO_DRAW` lists new character(s), draw them at the same full 440px-proportional studio quality with nested pivots.\n"
            "4. Keep code concise (~100-180 lines, no verbose comments), deterministic (use `Motion.rng`), and CPU-fast. NEVER call `drawShotImage`, `Math.random`, `g.filter`, or `Motion.scene`.\n"
            "5. Return ONLY raw JavaScript statements for the body of `drawShot_N(g, t, env, absoluteTime)` (no wrapper, no markdown).\n\n"
            f"SHARED HELPERS:\n{shared_api_doc}{constants_block}\n{_TOOLKIT_REFERENCE}"
        )

        # Pass 3 (Surgical Animation): Text-only (0 image tokens!) & 100% static prompt for OpenAI prompt caching!
        animate_system_prompt = (
            f"ROLE: Senior 2D Motion Director animating faithful static Canvas 2D shot code on a {logical[0]}x{logical[1]} canvas (30 FPS).\n"
            "GOAL (PASS 3 — SURGICAL ANIMATION ON TOP OF PASS 1 CODE):\n"
            "1. SELF-CONTAINED COMPLETE OUTPUT (CRITICAL): Your output COMPLETELY REPLACES Pass 1 inside `drawShot_N`. You MUST include EVERY local helper function definition (`function drawBgSky() { ... }`, etc.) from Pass 1 in full inside your returned code — NEVER omit function bodies or assume Pass 1 functions exist outside your output! Preserve 100% of Pass 1's visual artwork, colors, silhouettes, and shared `drawChar_<id>` calls (only apply `visual_fixes` if listed).\n"
            "2. 2.5D PARALLAX: Offset/scale background vs midground vs foreground layer functions using `depth_estimates.layers` (`parallax_speed`) and `background_regions` (`parallax_factor`) driven by `t`.\n"
            "3. STRICT GROUNDING, SCALE & OCCLUSION: Verify every `drawChar_<id>(g, x, y, acting)` has realistic scale (`>= 0.9` for standing/medium, `>= 1.4` for close-ups) and grounded feet `(x, y)` on a real floor/surface (NEVER floating near the ceiling, NEVER tiny dolls, NEVER inside TVs/walls!). Keep draw call order faithful to `occlusion_relationships` (`back_id` ALWAYS before `front_id`).\n"
            "4. FULL PHYSICAL CHARACTER ACTING & EXPRESSIONS (NO STIFF BLINKING STATUES!): Actively animate EVERY character's limbs, body, and face across `t` using Setup → Anticipation → Action/Reaction beats: swing/raise/point arms (`armL`, `armR`, `elbowL`, `elbowR`), walk/shift weight/recoil (`stride`, `lean`, `crouch`, `jumpY`, `squash`), tilt/nod head (`headTilt`, `lookX`), animate speaking/reacting mouth (`mouthOpen`, `jawDrop`), and push bold cartoon/anime expressions (`expr`, `browTilt`, `eyeScale`, `pupilScale`) matching the narration beat!\n"
            "5. INDEPENDENT OBJECTS & ANCHORS: Animate every movable entry in `objects[]` around its exact `pivot` with `motion_type`/`motion_vector`, and originate light beams/particles from `animation_anchors[]` & `light_source`.\n"
            f"6. Keep characters' faces cleanly above y={safe_caption_y} while their feet rest naturally on the ground/floor. Pair every `g.save()`/`g.restore()`. NEVER call `drawShotImage`, `Math.random`, `g.filter`, or `mix()`.\n"
            "7. Return ONLY raw JavaScript statements for the body of `drawShot_N(g, t, env, absoluteTime)` (no wrapper, no markdown).\n\n"
            f"STYLE & MOTION DIRECTION:\n{art_direction_instructions}\n\n"
            f"SHARED HELPERS:\n{shared_api_doc}{constants_block}\n{_TOOLKIT_REFERENCE}"
        )

        # Pure coded shots (100% prompt-to-code studio 2D animation)
        coded_system_prompt = (
            f"ROLE: Lead 2D Animation Director & Illustrator writing ONE complete, broadcast-quality Canvas 2D shot ({logical[0]}x{logical[1]}, 30 FPS, `{style_id}`).\n"
            f"VISUAL DIRECTION: {vd_json}\n"
            f"STYLE & MOTION DIRECTION:\n{art_direction_instructions}\n\n"
            "PURE-CODE STUDIO 2D ILLUSTRATION & ANIMATION RULES (CRITICAL):\n"
            "1. LAYERED BACK-TO-FRONT ARCHITECTURE: Organize the shot into clean local helpers called in order:\n"
            "   `drawBackground()` (rich full-bleed sky/walls/windows/architecture or radial comic action burst for intense close-ups, with 2.5D parallax) ->\n"
            "   `drawMidground()` (detailed perspective floor/ground plane, furniture, trees, doors, props with matching ink line weights `3–4.5px` outer / `1.5–2px` inner, cel shading & cast shadows) ->\n"
            "   `drawCharacters()` (shared `drawChar_<id>` + any shot-only new characters drawn with the SAME sculpted bezier comic/anime anatomy, detailed faces, hands, and cel shading — NEVER crude circle/stick figures!) ->\n"
            "   `drawForegroundOcclusion()` (tables, armrests, doorways, foliage painted AFTER characters for true depth) ->\n"
            "   `drawLightingAndFX()` (motivated key-light shafts, rim glow, dust/rain/embers, or expressive comic sweat drops / speed lines / impact bursts).\n"
            "2. STRICT CHARACTER GROUNDING & REALISTIC SCALE (NEVER TINY OR FLOATING!):\n"
            "   - Every shared `drawChar_<id>(g, x, y, acting)` is **440px tall at `scale: 1.0`** with `(x, y)` at the **bottom of their feet**.\n"
            f"   - ALWAYS plant standing characters ON the actual floor/ground (`y` around `{round(logical[1]*0.68)}`–`{round(logical[1]*0.78)}`, `scale: 0.95`–`1.35` for medium/full shots; `scale: 1.55`–`2.2` with base `y` around `{round(logical[1]*0.84)}`–`{round(logical[1]*0.95)}` for dramatic close-ups so faces fill the upper-middle frame cleanly above y={safe_caption_y}!).\n"
            "   - Match real human-to-furniture proportions (a standing person is taller than a chair, table, or backpack — NEVER tiny miniature dolls, NEVER floating near ceilings, windows, TV screens, or shelves!).\n"
            "3. FULL PHYSICAL ACTING & EXPRESSIONS (NO STATIC BLINKING STATUES!):\n"
            "   - Animate EVERY character across `t` with a clear Setup -> Anticipation -> Action/Reaction arc: drive arms/hands (`armL`, `armR`, `elbowL`, `elbowR`), stride/weight shift/recoil (`stride`, `lean`, `crouch`, `jumpY`, `squash`), head motion (`headTilt`, `lookX`), speaking/reacting mouth (`mouthOpen`, `jawDrop`), and bold facial expressions (`expr`, `browTilt`, `eyeScale`, `pupilScale`, `blink`) synced to the story beat!\n"
            "   - Apply subtle motivated camera work (push-in, pan, impact shake on big beats) and 2.5D multiplane parallax.\n"
            "4. Pair every `g.save()`/`g.restore()`. Use deterministic `Motion.rng` (NEVER `Math.random`, `g.filter`, `drawShotImage`, `mix()`, or `Motion.scene`).\n"
            "5. Return ONLY raw executable JS statements for the body of `drawShot_N(g, t, env, absoluteTime)` (no wrapper, no markdown).\n\n"
            f"SHARED HELPERS:\n{shared_api_doc}{constants_block}\n{_TOOLKIT_REFERENCE}\n\n{_CRAFT_REFERENCE_SNIPPET}"
        )

        async def compile_one(scene: dict[str, Any]) -> dict[str, Any]:
            start_s = scene["start_frame"] / 30
            end_s = scene["end_frame"] / 30
            shot_dur = end_s - start_s
            shot_visual_context = self._shot_visual_context(visual_bible, scene)
            compact_scene = self._compact_scene_for_prompt(scene)

            mechanism_rules = ""
            if scene.get("mechanism_actions"):
                mechanism_rules = (
                    f"\nMECHANISMS: `mechanismActions`/`mechanisms` injected; use `const rawP = Ease.clamp(Ease.seg(t, 0, {shot_dur:.3f}));`.\n"
                )

            shot_idx = int(scene["index"])
            ref_image = image_bytes_map.get(shot_idx)

            # Build explicit per-shot Character Signal: which characters to REUSE via shared code vs draw NEW!
            shot_char_ids = [str(c).strip() for c in (scene.get("characters") or []) if str(c).strip()]
            reuse_calls = [
                f"{recurring_cast[cid]['fn_name']}(g, x, y, acting) [for character '{cid}']"
                for cid in shot_char_ids
                if cid in recurring_cast
            ]
            new_char_ids = [cid for cid in shot_char_ids if cid not in recurring_cast]
            char_signal_lines: list[str] = []
            if reuse_calls:
                char_signal_lines.append("REUSE_EXISTING_CHARACTERS: " + "; ".join(reuse_calls))
            if new_char_ids:
                char_signal_lines.append(
                    "NEW_CHARACTERS_TO_DRAW: " + ", ".join(new_char_ids) + " (draw fresh at full sculpted comic/anime studio illustration quality from the character spec — never geometric shapes)"
                )
            char_signal_block = ("\n" + "\n".join(char_signal_lines) + "\n") if char_signal_lines else ""

            async with semaphore:
                if ref_image is not None:
                    # PASS 1: Pure screenshot-to-code static layered Canvas 2D replication (detail="high")
                    pass1_user = (
                        f"Replicate this reference image's scene faithfully as static layered Canvas 2D code for `drawShot_{shot_idx}` "
                        f"({logical[0]}x{logical[1]}). Plant standing characters' feet on the floor/ground (`y` ~ 1080–1240, `scale` 0.95–1.35 for medium/full or 1.5–2.1 for close-ups) "
                        f"so their faces stay cleanly above y={safe_caption_y} — NEVER shrink characters or float them near the ceiling, windows, TV screens, or shelves.\n"
                        f"Purpose: {scene.get('purpose', '')} | Pose/Expr: {scene.get('subject_pose', '')}"
                        f"{char_signal_block}"
                    )
                    static_body = await self._code_completion(
                        replicate_system_prompt,
                        pass1_user,
                        min(self.max_output_tokens, 12288),
                        label=f"Shot {shot_idx + 1} pass1 screenshot-to-code",
                        enable_thinking=self.enable_thinking,
                        images=[ref_image],
                        image_detail="high",
                    )
                    static_body = self._unwrap_shot_body(static_body, shot_idx)

                    # PASS 2: Joint Image (detail="low", 85 tokens) + Pass 1 Code Analysis
                    va: dict[str, Any] = {}
                    if image_analyzer is not None and hasattr(image_analyzer, "analyze_image_and_code"):
                        va = await image_analyzer.analyze_image_and_code(
                            shot_index=shot_idx,
                            image_bytes=ref_image[0],
                            mime_type=ref_image[1],
                            static_code=static_body,
                            scene=scene,
                        )
                        if str(shot_idx) in assets_map and isinstance(assets_map[str(shot_idx)], dict):
                            assets_map[str(shot_idx)]["visual_analysis"] = va
                    elif isinstance(assets_map.get(str(shot_idx)), dict):
                        va = assets_map[str(shot_idx)].get("visual_analysis") or {}

                    # PASS 3: Surgical Animation (TEXT-ONLY, 0 image tokens!)
                    va_json = json.dumps(va, ensure_ascii=False, separators=(",", ":")) if va else "{}"
                    pass3_user = (
                        f"Animate `drawShot_{shot_idx}` ({start_s:.2f}s–{end_s:.2f}s, local duration {shot_dur:.2f}s).\n"
                        f"Beat: {scene.get('narration_beat', '')} | Camera: {scene.get('camera_motion', scene.get('camera', ''))} | "
                        f"Visual change: {scene.get('visual_change', '')}"
                        f"{char_signal_block}{mechanism_rules}\n"
                        f"IMAGE+CODE ANALYSIS BLUEPRINT:\n{va_json}\n\n"
                        f"PASS 1 STATIC CANVAS 2D CODE TO ANIMATE:\n```js\n{static_body}\n```"
                    )
                    body = await self._code_completion(
                        animate_system_prompt,
                        pass3_user,
                        min(self.max_output_tokens, 12288),
                        label=f"Shot {shot_idx + 1} pass3 animate",
                        enable_thinking=self.enable_thinking,
                        images=None,
                    )
                    body = self._unwrap_shot_body(body, shot_idx)
                    body = self._ensure_pass1_helpers_preserved(static_body, body)
                else:
                    # Pure coded Canvas 2D shot (100% prompt-to-code)
                    shot_user_prompt = (
                        f"Write `drawShot_{shot_idx}` ({start_s:.2f}s–{end_s:.2f}s, dur {shot_dur:.2f}s)."
                        f"{char_signal_block}{mechanism_rules}\n"
                        f"REFS: {json.dumps(shot_visual_context, ensure_ascii=False, separators=(',', ':'))}\n"
                        f"SHOT: {json.dumps(compact_scene, ensure_ascii=False, separators=(',', ':'))}"
                    )
                    body = await self._code_completion(
                        coded_system_prompt,
                        shot_user_prompt,
                        min(self.max_output_tokens, 12288),
                        label=f"Shot {shot_idx + 1} (coded)",
                        enable_thinking=self.enable_thinking,
                    )
                    body = self._unwrap_shot_body(body, shot_idx)

                if not isinstance(body, str) or len(body) > MAX_SHOT_SOURCE:
                    raise ValueError(f"Shot {shot_idx + 1} source length is outside allowed bounds")

            return {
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
        art_direction_instructions = (
            format_art_direction(art_direction)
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
            "compiler_version": "studio-image-to-code-v5",
            "runtime_contract_version": 2,
            "scene_js": source,
            "style": style_id,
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
            functions.append(
                f"function drawShot_{index}(g,t,env,absoluteTime) {{\n"
                f"const mechanismActions = {mechanism_actions_js};\n"
                f"const mechanisms = {mechanisms_js};\n"
                f"__shortcliprBaseBackdrop(g, env);\n"
                f"{shot['draw_body']}\n}}"
            )
            name = re.sub(r"[^a-zA-Z0-9 _-]", "", shot["name"]).replace("'", "")[:60]
            ranges.append(f"[{start:.6f},{end:.6f},'{name}']")
            transition = shot.get("transition_out", "cut")
            if transition not in {"cut", "wipe", "iris", "paper", "fade", "zoom", "whip"}:
                transition = "cut"
            is_last = idx == len(shots) - 1
            cond = f"t >= {start:.6f}" if is_last else f"t >= {start:.6f} && t < {end:.6f}"
            block = f"if ({cond}) {{ const local=Math.max(0,t-{start:.6f}); drawShot_{index}(g,local,env,t); "
            if not is_last and transition != "cut":
                transition_start = max(0.0, end - start - 0.42)
                next_index = shots[idx + 1]["index"]
                block += (
                    f"if(local>{transition_start:.6f}){{const p=Ease.seg(local,{transition_start:.6f},{end-start:.6f});"
                    f"const next=Motion.layer(env,'transition-{index}',(ng)=>drawShot_{next_index}(ng,p*0.42,env,t));"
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
                "speedLines", "dustBurst", "impactFlash", "impactShake", "rackFocus",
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
            name for name in ("rng", "noise1", "keys", "shake")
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
        preamble = f"{runtime_polyfill}{palette_setup}{style_bindings}{ease_bindings}{mix_binding}{motion_bindings}{safety_backdrop}"
        use_post = style_id not in {"pixel-art", "blueprint", "line", "isometric-technical"}
        post_line = f"  post(ctx,t,env) {{ ShortcliprStyles.postProcess(ctx,t,env,{style_id_json}); }}\n" if use_post else ""
        return (
            "// ShortClipr studio Drawn-by-Code film. Generated code is untrusted input.\n"
            f"// Visual style: {style_id}\n"
            f"{preamble}{shared_js}\n{function_source}\n"
            "Motion.scene({\n"
            "  uses: ['styles/shortclipr.js'],\n"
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
