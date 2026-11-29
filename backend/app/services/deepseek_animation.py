"""Topic-first, thinking-enabled DeepSeek compiler for pure Canvas 2D films."""
from __future__ import annotations

import asyncio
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
from .video_formats import resolve_video_format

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
AVAILABLE PURE RUNTIME HELPERS (pre-loaded globals â€” never redefine them):
1. Ease:
   - Ease.clamp(x, a, b), Ease.seg(t, a, b), Ease.lerp(a, b, u), Ease.lerpPt(p, q, u)
   - Ease.inOut(u), Ease.out(u), Ease.in(u), Ease.back(u)
   (Never call bare mix() â€” use Ease.lerp(a, b, u).)
2. Motion:
   - Motion.rng(seed) -> returns deterministic PRNG fn returning [0, 1)
   - Motion.noise1(seed, x) -> smooth deterministic noise in [-1, 1]
   - Motion.keys(frames, t, Ease.inOut) -> interpolates [[t0, v0], [t1, v1], ...]
3. ShortcliprStyles (pure math, path & camera utilities ONLY):
   - ShortcliprStyles.palette(styleId) -> { bg, bg2, ink, paper, primary, accent, secondary, shadow, highlight }
   - ShortcliprStyles.spring(t, start=0, stiffness=180, damping=14) -> damped spring 0 -> 1
   - ShortcliprStyles.cameraRig(g, env, { cx, cy, zoom, rotation, shake, t }) -> smooth 2D zoom/pan camera (always wrap in g.save()/g.restore(); defaults cx=env.W/2, cy=env.H/2)
   - ShortcliprStyles.solveIK(x0, y0, tx, ty, L1, L2, bendDir=1) -> pure 2-bone IK math returning { jx, jy, ex, ey, a1, a2 } (draws nothing; use if drawing articulated limbs/linkages)
   - ShortcliprStyles.smoothPath(g, points, { closed=false, tension=0.5 }) -> traces a smooth Catmull-Rom cubic bezier spline through [[x0,y0],[x1,y1],...] onto `g` (caller then fills, strokes, or clips)
   - ShortcliprStyles.pointOnPath(points, u) -> returns { x, y, angle, nx, ny } at normalized distance `u` (0..1) along [[x0,y0],...] for animating cells/particles/streams along curves
   - ShortcliprStyles.limbPath(g, x0, y0, jx, jy, ex, ey, w0=28, w1=22, w2=15) -> traces a closed, anatomically tapered 2-bone limb contour from root -> joint -> extremity onto `g` (caller can fill, stroke, or g.clip() internal veins/bones inside the limb)
""".strip()

_CRAFT_REFERENCE_SNIPPET = """
UNIVERSAL FIRST PRINCIPLES OF CANVAS 2D VISUAL PERCEPTION:
1. Silhouette Readability & Context Framing (The Mute Test):
   - Paint the environment backdrop edge-to-edge (`0..env.W, 0..env.H`), and frame the Hero Subject inside that world (occupying ~45%–70% of canvas width) so its characteristic outer silhouette contour is immediately recognizable at a glance.
   - Position the primary focal action in the upper-middle sweet spot (`y = 24%..64%` of `env.H`), keeping the lower third (`y > 74%`) clear for captions.
2. Persistent Shared Subject Stage & Context-to-Detail Continuity:
   - Declare a top-level `STAGE` object (`horizonY`, `groundY`, and canonical `(x, y)` focal anchors).
   - When multiple shots explore the same central subject across stages or camera zooms, write a shared stage/subject helper in one consistent spatial orientation and call it across shots inside `ShortcliprStyles.cameraRig(g, env, { cx, cy, zoom })`.
   - When zooming into an internal cutaway or detail view, keep the subject's outer boundary/walls visibly framing the cutaway window (`g.save(); ... g.clip();`) so the viewer always sees how the internal detail sits inside the recognizable whole subject.
3. Multi-Part Structural Craft & Directional Volume:
   - Construct every key subject, organ, prop, character, or terrain from 4–8 compound layered sub-parts using `ShortcliprStyles.smoothPath(g, points, { closed })`, multi-stop directional gradients, ground contact shadows, and rim highlights so every form has unmistakable identity and depth.
   - Animate flows, cells, currents, routes, or signals along curved paths using `ShortcliprStyles.pointOnPath(curvePoints, (i / N + t * speed) % 1)` with tangent angle orientation (`pt.angle`).
   - For human/character figures: use `ShortcliprStyles.solveIK` for 2-bone limbs (paired with expressive ink strokes in `Stickman Sketch`, or closed tapered `ShortcliprStyles.limbPath` contours with head, hair, directional gaze, neck, and clothed torso in full-color formats).
4. Dual-Coding Motion & Self-Critique Before Coding:
   - Synchronize the shot's primary physical transformation (`Ease.inOut(Ease.seg(t, ...))` or `ShortcliprStyles.spring(...)`) with the spoken `narration_beat`, combined with continuous living secondary motion from `t = 0` through the final frame.
   - In your thinking phase (<350 words), verify:
     (a) Does Shot 0 show the recognizable whole subject in context with immediate motion at `t = 0`?
     (b) Does the main subject keep its recognizable outer contour and consistent orientation across shots as the camera zooms in/out?
     (c) Is every object built from compound recognizable sub-parts rather than a single generic primitive?
   - Do NOT draw on-screen title headers or sentence captions with `fillText` (only concise 1–2 token numeric/unit callouts when required by Data/Scale or Map/Tech formats).
5. Deterministic & CPU-Fast:
   - Always pair `g.save()` / `g.restore()`. Use `Motion.rng` / `Motion.noise1` (never `Math.random`, `Date`, `performance`, `window`, `document`, `fetch`, `eval`, or `mix()`). Avoid `g.filter`, `getImageData`/`putImageData`, and `shadowBlur > 0` inside loops.
""".strip()


class DeepSeekAnimationCompiler:
    """Compiles a Visual Bible + Storyboard into cohesive, pure Canvas 2D films."""

    def __init__(self, settings: Settings):
        self.model = settings.DEEPSEEK_ANIMATION_MODEL
        self.max_output_tokens = settings.DEEPSEEK_MAX_OUTPUT_TOKENS
        self.max_parallel_shots = max(1, min(4, settings.DEEPSEEK_MAX_PARALLEL_SHOTS))
        self.enable_thinking = getattr(settings, "DEEPSEEK_ENABLE_THINKING", True)
        self.shared_reasoning_effort = getattr(settings, "DEEPSEEK_CODING_REASONING_EFFORT", "low") or "low"
        self.client = (
            AsyncOpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url="https://api.deepseek.com",
                timeout=240.0,
                max_retries=0,
            )
            if settings.DEEPSEEK_API_KEY else None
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
    ) -> str:
        """Generate raw JavaScript; strips optional markdown fence cleanly."""
        if self.client is None:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")
        request_started = asyncio.get_running_loop().time()
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": token_limit,
        }
        if enable_thinking:
            kwargs["reasoning_effort"] = reasoning_effort or self.shared_reasoning_effort
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
        else:
            kwargs["reasoning_effort"] = "none"
            kwargs["extra_body"] = {"thinking": {"type": "disabled"}}

        response = await self.client.chat.completions.create(**kwargs)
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
            "reasoning_effort": kwargs["reasoning_effort"],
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
            raise RuntimeError(f"DeepSeek truncated JavaScript for {label}")
        fenced = re.search(r"```(?:javascript|js)?\s*\n([\s\S]*?)\n```", raw, re.IGNORECASE)
        if fenced:
            raw = fenced.group(1).strip()
        elif raw.startswith("```"):
            raw = re.sub(r"^```(?:javascript|js)?\s*", "", raw, flags=re.IGNORECASE)
            raw = re.sub(r"\s*```$", "", raw).strip()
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
            "focal_entity", "visual_change", "continuity_note", "characters",
            "props", "environment", "mechanism_actions",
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
        if not (missing_draw_helpers and shots_calling_missing >= 2):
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
    ) -> tuple[str, list[dict[str, Any]]]:
        """Generate shared helpers + all drawShot_N functions in one cohesive context."""
        shot_specs = [
            {
                "index": s["index"],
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
                "visual_change": s.get("visual_change", ""),
                "continuity_note": s.get("continuity_note", ""),
                "camera": s.get("camera", ""),
                "characters": s.get("characters", []),
                "props": s.get("props", []),
                "environment": s.get("environment", ""),
                "transition_out": s.get("transition_out", "cut"),
            }
            for s in scenes
        ]
        safe_caption_note = (
            f"Keep primary subjects/faces above y = {round(logical[1] * 0.72)} so lower-third captions stay clear."
            if aspect == "9:16" else
            f"Keep key subjects/faces above y = {round(logical[1] * 0.74)} for clean framing."
        )
        system_prompt = f"""
ROLE
You are a senior Canvas 2D motion-graphics artist and engineer writing ONE cohesive,
studio-grade {duration}s animated short film on a {logical[0]}x{logical[1]} ({aspect})
logical canvas (30 FPS, style `{style_id}`).

OUTPUT STRUCTURE (EXACT)
Write pure JavaScript containing:
1. Top-level film palette/layout constants (e.g. `const PALETTE = ...; const STAGE = {{ ... }};`) and custom
   reusable drawing/motion functions tailored specifically to this film's subject.
2. One top-level function for EVERY shot in order:
   `function drawShot_0(g, t, env, absoluteTime) {{ ... }}`
   ... through `function drawShot_{len(scenes) - 1}(g, t, env, absoluteTime) {{ ... }}`
   where `t` is local shot time in seconds (starts at 0), `absoluteTime` is film time in seconds,
   and `env` has `{{ W: {logical[0]}, H: {logical[1]}, fps: 30, duration: {duration}, k }}`.
3. Do NOT call `Motion.scene(...)` â€” the compiler assembles the scene wrapper automatically.
4. THINKING & CODE BUDGET: Keep your internal thinking phase brief (<350 words: just map out `STAGE` coordinates and helper signatures), and keep your final JavaScript modular and concise (16,000â€“26,000 characters total across shared helpers and all shots by parameterizing reusable helpers and loops).
5. Return raw JavaScript only (no Markdown explanations, no JSON wrapper).

{_TOOLKIT_REFERENCE}

{_CRAFT_REFERENCE_SNIPPET}
- {safe_caption_note}

ART DIRECTION:
{art_direction_instructions}
""".strip()

        user_prompt = f"""
PALETTE & DIRECTION:
{json.dumps(visual_direction, ensure_ascii=False)}

VISUAL BIBLE:
{json.dumps(visual_bible, ensure_ascii=False)}

SHOTS TO IMPLEMENT (0 through {len(scenes) - 1}):
{json.dumps(shot_specs, ensure_ascii=False)}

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
    ) -> tuple[str, list[dict[str, Any]]]:
        """Fallback / long-film 2-stage compilation: shared STAGE + helpers, then parallel shots."""
        shared_prompt = f"""
ROLE
You are a senior Canvas 2D motion-graphics artist writing the shared JavaScript visual library
for a {logical[0]}x{logical[1]} ({aspect}) film (`{style_id}` style).

TASK
Define:
1. A top-level `const STAGE = {{ ... }};` object declaring shared horizon, ground, and focal anchor
   coordinates for `W={logical[0]}, H={logical[1]}` so every shot aligns cleanly.
2. Clean top-level named functions for this topic's environments, subjects, cutaways, and custom motions.
   Put a concise 1-line `//` comment above each main function explaining its arguments and origin.
3. Do NOT call `Motion.scene(...)` in this library. Return raw JavaScript only.

{_TOOLKIT_REFERENCE}

{_CRAFT_REFERENCE_SNIPPET}

VISUAL DIRECTION:
{json.dumps(visual_direction, ensure_ascii=False)}

ART DIRECTION:
{art_direction_instructions}

VISUAL BIBLE:
{json.dumps(visual_bible, ensure_ascii=False)}

STORYBOARD OVERVIEW:
{json.dumps([{"index": s["index"], "purpose": s.get("purpose"), "action": s.get("action"), "camera": s.get("camera"), "characters": s.get("characters", []), "props": s.get("props", []), "environment": s.get("environment", "")} for s in scenes], ensure_ascii=False)}
""".strip()

        shared_js = await self._code_completion(
            "You are a senior Canvas 2D motion-graphics engineer. Return only clean executable JavaScript.",
            shared_prompt,
            min(self.max_output_tokens, 32768),
            label="Shared visual kit",
            enable_thinking=self.enable_thinking,
        )
        shared_js = self._strip_motion_scene_call(shared_js)
        if not isinstance(shared_js, str) or len(shared_js) > MAX_SHARED_SOURCE:
            raise ValueError("Shared visual kit source length is outside allowed bounds")

        shared_signatures = extract_shared_function_signatures(shared_js)
        shared_api_doc = "\n".join(
            f"- {item['signature']}" + (f"  // {item['doc']}" if item["doc"] else "")
            for item in shared_signatures
        ) or "(No shared functions declared â€” draw directly with Canvas 2D.)"
        shared_constants = self._extract_shared_constants(shared_js)
        constants_block = f"\nSHARED STAGE & PALETTE CONSTANTS:\n{shared_constants}\n" if shared_constants else ""

        safe_caption_note = (
            f"Keep primary subjects/faces above y = {round(logical[1] * 0.72)} so lower-third captions stay clear."
            if aspect == "9:16" else
            f"Keep key subjects/faces above y = {round(logical[1] * 0.74)} for clean framing."
        )

        shot_system_prompt = f"""
ROLE
You are a senior Canvas 2D motion-graphics director writing ONE shot for a `{style_id}` film
on a {logical[0]}x{logical[1]} logical canvas (30 FPS, total {duration}s).

VISUAL DIRECTION:
{json.dumps(visual_direction, ensure_ascii=False)}

OUTPUT CONTRACT
Return ONLY executable JavaScript statements for the body of `drawShot_N(g, t, env, absoluteTime)`.
- `t` is local shot time in seconds (starts at 0); `absoluteTime` is film time in seconds.
- `env` has `{{ W: {logical[0]}, H: {logical[1]}, fps: 30, duration: {duration}, k }}`.
- Return raw JavaScript statements only (no outer function wrapper, no JSON, no explanation).

AVAILABLE SHARED LIBRARY FUNCTIONS:
{shared_api_doc}
{constants_block}
{_TOOLKIT_REFERENCE}

{_CRAFT_REFERENCE_SNIPPET}
- {safe_caption_note}

ART DIRECTION:
{art_direction_instructions}
""".strip()

        semaphore = asyncio.Semaphore(self.max_parallel_shots)

        async def compile_one(scene: dict[str, Any]) -> dict[str, Any]:
            start_s = scene["start_frame"] / 30
            end_s = scene["end_frame"] / 30
            shot_dur = end_s - start_s
            shot_visual_context = self._shot_visual_context(visual_bible, scene)

            mechanism_rules = ""
            if scene.get("mechanism_actions"):
                mechanism_rules = (
                    "\nMECHANISM KINEMATICS:\n"
                    f"- `mechanismActions` and `mechanisms` are injected locals; compute "
                    f"`const rawP = Ease.clamp(Ease.seg(t, 0, {shot_dur:.3f}));`.\n"
                )

            shot_user_prompt = f"""
Write the JavaScript body for `drawShot_{scene['index']}` ({start_s:.2f}s to {end_s:.2f}s, local duration {shot_dur:.2f}s).
{mechanism_rules}
SHOT VISUAL REFERENCES:
{json.dumps(shot_visual_context, ensure_ascii=False, separators=(",", ":"))}

STORYBOARD:
{json.dumps(scene, ensure_ascii=False, separators=(",", ":"))}
""".strip()

            async with semaphore:
                body = await self._code_completion(
                    shot_system_prompt,
                    shot_user_prompt,
                    min(self.max_output_tokens, 24000),
                    label=f"Shot {scene['index'] + 1}",
                    enable_thinking=self.enable_thinking,
                )
                body = self._unwrap_shot_body(body, scene["index"])
                if not isinstance(body, str) or len(body) > MAX_SHOT_SOURCE:
                    raise ValueError(f"Shot {scene['index'] + 1} source length is outside allowed bounds")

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

    async def compile(self, project: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")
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
        visual_direction = visual_bible.get("visual_direction", {})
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
        art_direction_instructions = (
            format_art_direction(art_direction)
            + "\n\nVISUAL FORMAT AESTHETIC:\n"
            + format_profile["aesthetic_direction"]
        )

        # Prefer cohesive single-pass compilation for <= 6 shots so every shot shares exact geometry & anchors.
        compiled: list[dict[str, Any]] | None = None
        shared_js = ""
        if len(scenes) <= 6:
            try:
                shared_js, compiled = await self._compile_single_pass(
                    scenes=scenes,
                    visual_bible=visual_bible,
                    art_direction_instructions=art_direction_instructions,
                    duration=duration,
                    logical=logical,
                    aspect=aspect,
                    style_id=style_id,
                    visual_direction=visual_direction,
                )
            except (ValueError, RuntimeError) as single_pass_error:
                if "DEEPSEEK_API_KEY" in str(single_pass_error):
                    raise
                logger.warning(
                    "deepseek.animation.single_pass_fallback",
                    extra={"reason": str(single_pass_error)[:500], "shot_count": len(scenes)},
                )
                compiled = None

        if compiled is None:
            shared_js, compiled = await self._compile_two_stage(
                scenes=scenes,
                visual_bible=visual_bible,
                art_direction_instructions=art_direction_instructions,
                duration=duration,
                logical=logical,
                aspect=aspect,
                style_id=style_id,
                visual_direction=visual_direction,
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
            "compiler_version": "studio-topic-first-v3",
            "runtime_contract_version": 2,
            "scene_js": source,
            "style": style_id,
            "model": self.model,
            "shot_count": len(compiled),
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
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")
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
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")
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
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")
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
        if isinstance(visual_direction, dict) and isinstance(visual_direction.get("palette"), dict):
            pal_json = json.dumps(visual_direction["palette"], ensure_ascii=False, separators=(",", ":"))
            mood_json = json.dumps(str(visual_direction.get("lighting_mood") or ""), ensure_ascii=False)
            palette_setup = f"if (ShortcliprStyles.setCustomPalette) ShortcliprStyles.setCustomPalette({pal_json}, {mood_json});\n"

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
            "function __shortcliprBaseBackdrop(g, env) {\n"
            "  g.save();\n"
            f"  const __pal = ShortcliprStyles.palette({style_id_json});\n"
            "  const __bg = g.createLinearGradient(0, 0, 0, env.H);\n"
            "  __bg.addColorStop(0, __pal.bg || '#1b232b');\n"
            "  __bg.addColorStop(1, __pal.bg2 || __pal.bg || '#2b3844');\n"
            "  g.fillStyle = __bg;\n"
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
