"""DeepSeek 5-stage unconstrained high-craft planner: Story, Narration, Art Direction, Visual Bible & Shot List."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Awaitable, Callable

from openai import AsyncOpenAI

from ..core.config import Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import apply_visual_direction, extract_caption_style, resolve_visual_style
from .video_formats import apply_format_prompt_override, resolve_video_format

logger = logging.getLogger(__name__)


def _compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _close_truncated_json(text: str) -> str:
    """Close unclosed quotes/brackets/braces when a model stops 1–2 delimiters short at EOF."""
    s = text.strip()
    in_string = False
    escape = False
    stack: list[str] = []
    for ch in s:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            stack.append("}")
        elif ch == "[":
            stack.append("]")
        elif ch in ("}", "]") and stack and stack[-1] == ch:
            stack.pop()
    if in_string:
        s += '"'
    s = re.sub(r",\s*$", "", s)
    if stack:
        s += "".join(reversed(stack))
    return s


def _parse_json_object(raw: str) -> dict[str, Any]:
    """Parse a JSON object robustly, recovering from markdown fences, trailing commas, or missing EOF braces."""
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*\n([\s\S]*?)\n```", text, re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    elif text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()

    candidates = [text]
    first_brace = text.find("{")
    if first_brace > 0:
        candidates.append(text[first_brace:])

    last_err: Exception | None = None
    for candidate in candidates:
        for attempt_text in (
            candidate,
            re.sub(r",(\s*[}\]])", r"\1", candidate),
            _close_truncated_json(re.sub(r",(\s*[}\]])", r"\1", candidate)),
        ):
            try:
                parsed = json.loads(attempt_text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError as exc:
                last_err = exc
    if last_err is not None:
        raise last_err
    raise ValueError("DeepSeek stage must return a JSON object")


async def _gather_cancel_siblings(*coroutines):
    """Cancel sibling planner stages immediately if one fails so no stray TTS starts."""
    tasks = [asyncio.create_task(coro) for coro in coroutines]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


class DeepSeekStoryPlanner:
    """Runs 5 focused, unconstrained LLM stages to build a cohesive 30 FPS film plan.

    Stages:
      1. Story Blueprint (pure narrative arc, fidelity to user's topic, zero filler)
      2. Storyteller Narration (one continuous natural spoken script)  ┐ parallel
      3. Art Direction (unconstrained topic-native style & palette)    ┘ (+ early TTS overlap)
      4. Visual Bible (rich worlds, unmistakable characters/faces, real internal structure)
      5. Shot List (free cinematic framing, natural motion, full visual richness)
    """

    def __init__(self, settings: Settings):
        self.model = settings.OPENAI_LUNA_MODEL or "gpt-6-luna"
        self.enable_thinking = False
        self.reasoning_effort = "none"
        self.max_output_tokens = settings.DEEPSEEK_PLAN_MAX_OUTPUT_TOKENS
        self.client = (
            AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=240.0,
                max_retries=0,
            )
            if settings.OPENAI_API_KEY else None
        )

    async def _json_completion(
        self,
        *,
        stage: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": min(self.max_output_tokens, max_tokens),
            "reasoning_effort": self.reasoning_effort,
        }

        last_error: Exception | None = None
        for attempt in range(2):
            try:
                response = await self.client.chat.completions.create(**kwargs)
            except Exception as api_err:
                if "reasoning_effort" in str(api_err) and "reasoning_effort" in kwargs:
                    kwargs.pop("reasoning_effort", None)
                    response = await self.client.chat.completions.create(**kwargs)
                else:
                    raise
            choice = response.choices[0] if response.choices else None
            message = choice.message if choice else None
            raw = (message.content or "").strip() if message else ""
            usage = response.usage
            usage_info = {
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "reasoning_tokens": getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", None),
            }
            logger.info(
                "deepseek.story.stage_response",
                extra={
                    "stage": stage,
                    "attempt": attempt + 1,
                    "model": self.model,
                    "thinking_enabled": self.enable_thinking,
                    "reasoning_effort": self.reasoning_effort if self.enable_thinking else "none",
                    "finish_reason": getattr(choice, "finish_reason", None),
                    **usage_info,
                },
            )
            if not raw:
                finish_reason = getattr(choice, "finish_reason", None)
                last_error = RuntimeError(
                    f"DeepSeek returned empty JSON for stage '{stage}' "
                    f"(finish_reason={finish_reason}, usage={usage_info}, response_id={getattr(response, 'id', None)})"
                )
                if attempt == 0:
                    logger.warning("deepseek.story.stage_retry", extra={"stage": stage, "reason": "empty_json"})
                    continue
                raise last_error
            try:
                return _parse_json_object(raw)
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = RuntimeError(
                    f"DeepSeek returned invalid JSON for stage '{stage}' "
                    f"(finish_reason={getattr(choice, 'finish_reason', None)}, content_chars={len(raw)}, usage={usage_info})"
                )
                if attempt == 0:
                    logger.warning(
                        "deepseek.story.stage_retry",
                        extra={"stage": stage, "reason": f"invalid_json: {exc}"[:240], "content_chars": len(raw)},
                    )
                    continue
                raise last_error from exc
        assert last_error is not None
        raise last_error

    # ------------------------------------------------------------------
    # Stage 1: Script-First Voiceover Monologue & Story Beats (NO visuals yet!)
    # ------------------------------------------------------------------
    async def _plan_script(
        self,
        *,
        brief: str,
        duration: int,
        language: str,
        target_shots: int,
        min_words: int,
        max_words: int,
        custom_story_block: str,
    ) -> dict[str, Any]:
        """Write the spoken storyteller script FIRST, completely isolated from visual prompts.

        Because visuals do not exist yet, it is impossible for the narrator to fall into
        reading image descriptions or camera prompts line-by-line.
        """
        system_prompt = (
            "You are a world-class short-form voiceover writer (like Kurzgesagt, Veritasium, and top viral storytellers). "
            "You write strictly FOR THE EAR — natural, gripping, conversational human speech in a single storyteller voice. "
            "You NEVER describe visuals, lighting, camera angles, or what is on screen. Return strict JSON only."
        )
        user_prompt = f"""
TOPIC / USER BRIEF: {brief}
SPECS: {_compact_json({"language": language, "duration_seconds": duration, "word_budget": f"{min_words}-{max_words}", "beat_count": target_shots})}
{custom_story_block}
VOICEOVER SCRIPTWRITING RULES (WRITE STRICTLY FOR THE EAR):
1. Scroll-Stopping Hook (First Sentence, <= 12 words):
   - Open directly with a bold claim, surprising contrast, curiosity gap, or immediate stakes.
   - NEVER use cliché openers ("Did you know...", "Imagine if...", "In today's world...", "Have you ever wondered...", "Welcome to...").
2. Conversational Human Speech (140–155 WPM):
   - Write ONE continuous, flowing monologue (`full_narration`) first, using natural contractions ("don't", "it's", "you're", "that's") and varied sentence rhythm (mix punchy 4–6 word lines with clear explanatory lines).
   - Connect every thought with real "Because / But / So" momentum — cut filler words ("basically", "actually", "truly") and zero purple AI prose ("tapestry", "symphony", "silent dance", "crimson", "unfolds").
   - Single storyteller narrator voice ONLY — NO quotation marks, NO character dialogue ("he said / she replied").
3. STRICT ZERO VISUAL NARRATION (CRITICAL):
   - Tell the actual STORY, INSIGHT, EMOTION, or REAL-WORLD MECHANISM — NEVER describe pictures, colors, lighting, camera shots, or stage directions!
   - BAD (describing visuals): "A golden glow illuminates the hero standing on a cliff as clouds swirl above."
   - GOOD (real storytelling): "He had one shot left to make the jump, and the storm wasn't waiting."
   - Eyes-closed test: if someone listened to ONLY this audio like a mini-podcast, it must grip them and make 100% sense.
4. Slice `full_narration` at natural sentence boundaries into exactly {target_shots} contiguous `beats` (indices 0..{target_shots - 1}). Joining all `narration_beat` slices must reproduce `full_narration`.

RETURN STRICT JSON:
{{"title":"short compelling title (<=60 chars)","core_premise":"one clear sentence summarizing the idea or story","full_narration":"complete spoken script ({min_words}-{max_words} words)","beats":[{{"index":0,"narrative_role":"hook|setup|detail|process|turn|payoff","story_point":"core idea or story turn in this beat (meaning only, not camera notes)","narration_beat":"exact contiguous spoken slice of full_narration for beat 0"}}]}}
Return exactly {target_shots} beats indexed 0..{target_shots - 1}.
""".strip()

        data = await self._json_completion(
            stage="script",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=4096,
        )
        title = str(data.get("title") or "").strip()
        raw_beats = data.get("beats")
        if not title:
            raise RuntimeError("Script stage is missing a valid title")
        if not isinstance(raw_beats, list) or len(raw_beats) < 3:
            raise RuntimeError("Script stage must return at least 3 beats")

        beats = [b for b in raw_beats[:12] if isinstance(b, dict)]
        beat_texts = [str(b.get("narration_beat") or "").strip() for b in beats]
        full_from_beats = " ".join(t for t in beat_texts if t).strip()
        raw_full = str(data.get("full_narration") or "").strip()
        full_narration = full_from_beats if len(full_from_beats) >= 12 else raw_full
        if len(full_narration) < 12:
            raise RuntimeError("Script stage did not produce usable spoken narration")

        return {
            "title": title[:76],
            "core_premise": str(data.get("core_premise") or "").strip(),
            "visual_thread": "",
            "narration": full_narration,
            "narration_beats": beat_texts,
            "beats": beats,
        }

    # ------------------------------------------------------------------
    # Stage 3: Unconstrained Art Direction
    # ------------------------------------------------------------------
    async def _plan_art_direction(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        format_profile: dict[str, Any],
        explicit_style: str | None,
    ) -> dict[str, Any]:
        is_auto = explicit_style is None and bool(format_profile.get("ai_auto"))
        style_guidance = (
            f"FREE CREATIVE DIRECTION (AI AUTO): You are NOT locked to any fixed preset style. "
            f"Invent the single best 2D visual art style, color world, lighting mood, and surface craft for THIS exact topic. "
            f"Set `style_id` to the closest runtime rendering engine preset from {sorted(STYLE_IDS)} (default `cinematic-editorial`)."
            if is_auto else
            f"USER-SELECTED STYLE: Honor `{format_profile['name']}` (`style_id`: `{explicit_style or format_profile['style_id']}`). "
            f"Craft seed: {format_profile['aesthetic_direction']}"
        )
        system_prompt = (
            "You are a visionary Animation Art Director and Director of Photography for an Image-to-Code 2D Animation Studio. "
            "First, FLUX.2 generates a rich studio keyframe image for each shot; then a Vision-to-Code animator converts every "
            "layered element in that keyframe into live 30 FPS animated Canvas 2D JavaScript. "
            "Have complete creative freedom — choose whatever art medium, lighting cinematography, and color world makes THIS "
            "exact film unforgettable (e.g. painterly cel-animation, Studio Ghibli gouache, graphic-novel chiaroscuro, "
            "tactile cut-paper, editorial illustration, comic ink, retro poster, sleek sci-fi/isometric, or stylized 2D cinema). "
            "Return strict JSON only."
        )
        user_prompt = f"""
CONTEXT: {_compact_json({"brief": brief, "title": story["title"], "core_premise": story["core_premise"], "spoken_script": story.get("narration", "")})}
{style_guidance}

DESIGN AN UNFORGETTABLE, COHESIVE VISUAL WORLD (ZERO ARTIFICIAL LIMITS):
1. Topic-Native Art Medium & Color World:
   - Derive 100% of medium, color temperature, and lighting mood naturally from the topic (golden daylight, moody twilight, warm cozy interior, cosmic glow, parchment, vibrant pop, etc.).
2. FLUX.2 Visual-Graphy Style Anchor (`image_style_prefix`):
   - Write 1–2 flowing sentences of natural production prose (NOT comma-separated tag spam) specifying the exact art medium, brushwork/linework finish, color harmony (including key `#hex` palette tones), and motivated lighting quality.
   - Never use negative phrases ("no text", "no blur") — describe only the positive visual craft you want FLUX.2 to render.
3. Strong Figure-Ground Contrast & Multiplane Depth:
   - Ensure hero subjects, faces, and key objects stand out cleanly against their backgrounds through value contrast, rim lighting, and atmospheric perspective.
4. Concise Animation Craft Blueprint (`style_craft_blueprint`) for the Image-to-Code animator (`edge_and_line`, `surface_and_texture`, `lighting_strategy`, `color_strategy`, `motion_cadence`).

RETURN STRICT JSON:
{{"style_id":"{explicit_style or 'cinematic-editorial'}","style_notes":"vivid art direction invented for this film","image_style_prefix":"1-2 sentences of rich natural FLUX.2 art-style prose (medium, rendering finish, lighting quality, hex color mood) that locks every frame into one cohesive studio film","visual_direction":{{"visual_genre":"...","palette":{{"bg":"#hex","bg2":"#hex","ink":"#hex","primary":"#hex","accent":"#hex","secondary":"#hex","highlight":"#hex","shadow":"#hex"}},"lighting_mood":"...","camera_style":"...","motion_feel":"...","style_craft_blueprint":{{"edge_and_line":"...","surface_and_texture":"...","lighting_strategy":"...","color_strategy":"...","motion_cadence":"..."}}}}}}
""".strip()

        data = await self._json_completion(
            stage="art_direction",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=4096,
        )
        raw_style_id = data.get("style_id")
        if explicit_style is not None and explicit_style in STYLE_IDS:
            resolved_style_id = explicit_style
        elif isinstance(raw_style_id, str) and raw_style_id in STYLE_IDS:
            resolved_style_id = raw_style_id
        elif format_profile.get("style_id") in STYLE_IDS:
            resolved_style_id = format_profile["style_id"]
        else:
            resolved_style_id = "cinematic-editorial"
        vd = validate_visual_direction(data.get("visual_direction"), resolved_style_id)
        style_notes = str(data.get("style_notes") or "").strip()[:1000]
        image_style_prefix = str(data.get("image_style_prefix") or "").strip()[:400] or style_notes[:300]
        return {
            "style_id": resolved_style_id,
            "style_notes": style_notes,
            "image_style_prefix": image_style_prefix,
            "visual_direction": vd,
        }

    # ------------------------------------------------------------------
    # Stage 4: Unconstrained Visual Bible (Rich Characters, Worlds & Objects)
    # ------------------------------------------------------------------
    async def _plan_visual_bible(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
    ) -> dict[str, Any]:
        system_prompt = (
            "You are a Master Production Designer and Character/World Artist for a Hybrid AI-Illustration + 2D Motion studio. "
            "Create a tight, visually locked Visual Bible (exact character appearance, clothing, colors, signature props, and living environments) "
            "so every Runware image prompt and every coded diagram shot shares 100% continuity across cuts. Return strict JSON only."
        )
        user_prompt = f"""
USER BRIEF: {brief}
STORY: {_compact_json(story)}
NARRATION BEATS: {_compact_json(narration_beats)}
ART DIRECTION: {_compact_json(art_dir)}

VISUAL CONTINUITY STANDARDS (USED DIRECTLY BY RUNWARE IMAGE PROMPTS & CODED SHOTS):
1. Unmistakable, Consistent Characters & Creatures:
   - Whenever the story involves characters or creatures (humans, aliens, animals, robots, etc.), lock down concrete, repeatable visual anchors: exact hair/skin/surface color, signature outfit/accessories, facial traits, and silhouette — so the image model renders the exact same character in every shot.
   - If the story has no characters/creatures, leave `characters` as `[]`.
2. Concrete Objects, Interiors & Structures:
   - Specify exact materials, colors, key components, and visual details so both generated images and cutaway/coded shots stay consistent.
3. Rich, Full-Bleed Living Environments:
   - Define each environment's setting, lighting, atmosphere, and spatial layout (`background`, `midground`, `foreground`, `atmosphere`, `spatial_layout`).
4. Use clean snake_case IDs (`env_...`, `prop_...`, `char_...`).

RETURN STRICT JSON:
{{"environments":[{{"id":"env_...","name":"...","design":"...","background":"...","midground":"...","foreground":"...","atmosphere":"...","spatial_layout":"..."}}],"props":[{{"id":"prop_...","name":"...","design":"...","material":"...","relative_scale":"...","components":["..."],"anchors":["..."],"moving_parts":["..."]}}],"characters":[{{"id":"char_...","name":"...","design":{{"head_and_face":"distinct head shape, eyes, expression, facial features","skin_or_surface_color":"exact colors & shading","distinctive_features":"signature visual traits","clothing_and_body":"filled volumetric torso, garments, accessories","palette":["#hex1","#hex2"],"proportions":"stylized character proportions"}},"poses":["..."],"expressions":["..."],"scale_reference":"..."}}],"mechanisms":[]}}
""".strip()

        data = await self._json_completion(
            stage="visual_bible",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=8192,
        )
        raw_bible = {
            "style_id": art_dir["style_id"],
            "style_notes": art_dir["style_notes"],
            "visual_direction": art_dir["visual_direction"],
            "environments": data.get("environments") if isinstance(data.get("environments"), list) else [],
            "props": data.get("props") if isinstance(data.get("props"), list) else [],
            "characters": data.get("characters") if isinstance(data.get("characters"), list) else [],
            "mechanisms": data.get("mechanisms") if isinstance(data.get("mechanisms"), list) else [],
        }
        return validate_visual_bible(raw_bible)

    # ------------------------------------------------------------------
    # Stage 5: Free, High-Craft Cinematic Shot List
    # ------------------------------------------------------------------
    async def _plan_shot_list(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
        visual_bible: dict[str, Any],
        aspect_ratio: str,
        duration: int,
        total_frames: int,
        format_profile: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        beat_count = len(story["beats"])
        beats_with_narration = [
            {
                **beat,
                "narration_beat": narration_beats[idx] if idx < len(narration_beats) else "",
            }
            for idx, beat in enumerate(story["beats"])
        ]
        entity_catalog = {
            "environments": [
                {
                    "id": e["id"],
                    "name": e.get("name", e["id"]),
                    "atmosphere": e.get("atmosphere", ""),
                }
                for e in visual_bible.get("environments", [])
            ],
            "props": [
                {
                    "id": p["id"],
                    "name": p.get("name", p["id"]),
                    "components": p.get("components", []),
                    "moving_parts": p.get("moving_parts", []),
                }
                for p in visual_bible.get("props", [])
            ],
            "characters": [
                {
                    "id": c["id"],
                    "name": c.get("name", c["id"]),
                    "poses": c.get("poses", []),
                    "expressions": c.get("expressions", []),
                }
                for c in visual_bible.get("characters", [])
            ],
        }

        system_prompt = (
            "You are a Master Film Director and Director of Photography staging an Image-to-Code 2D animated short film. "
            "For every shot, you write (1) a breathtaking FLUX.2 visual-graphy keyframe prompt in natural cinematic prose, and "
            "(2) concrete per-object animation direction so the Vision-to-Code animator brings every character, limb, prop, "
            "and environmental layer to life at 30 FPS. Return strict JSON only."
        )
        fmt_block = ""
        if isinstance(format_profile, dict) and not format_profile.get("ai_auto"):
            fmt_parts = [
                str(format_profile.get("aesthetic_direction") or "").strip(),
                str(format_profile.get("story_prompt_addon") or "").strip(),
            ]
            joined = "\n".join(part for part in fmt_parts if part)
            if joined:
                fmt_block = f"\nSELECTED VISUAL STYLE & FLUX.2 DIRECTIVE ({format_profile.get('name', '')}):\n{joined}\n"

        user_prompt = f"""
USER BRIEF: {brief}
BEATS & NARRATION: {_compact_json(beats_with_narration)}
ART DIRECTION: {_compact_json({"style_id": art_dir.get("style_id"), "style_notes": art_dir.get("style_notes", ""), "image_style_prefix": art_dir.get("image_style_prefix", ""), "lighting_mood": (art_dir.get("visual_direction") or {}).get("lighting_mood", ""), "palette": (art_dir.get("visual_direction") or {}).get("palette", {})})}{fmt_block}
ENTITIES (USE EXACT IDs): {_compact_json(entity_catalog)}
FRAME: {_compact_json({"aspect_ratio": aspect_ratio, "duration_s": duration, "total_frames": total_frames, "shots": beat_count, "caption_safe_note": "compose primary subjects/faces in upper-middle frame above y=72% so lower-third captions stay clear"})}

VISUAL-GRAPHY & CINEMATOGRAPHY PRINCIPLES (UNCONSTRAINED — MAKE EVERY FRAME CINEMA-GRADE):
1. Visual Mode (`"image"` vs `"coded"`):
   - Use `"visual_mode": "image"` for ALL storytelling, character, creature, world, nature, history, sci-fi, cutaway, and dramatic shots.
   - Use `"visual_mode": "coded"` ONLY when a shot is purely a data chart, bar/line graph, comparison table, timeline, UI screen, or code block.
2. FLUX.2 Visual-Graphy `image_prompt` Craft (CRITICAL — FLUX.2 uses natural prose, NOT tag spam):
   - Structure each `image_prompt` in rich natural prose following this exact flow:
     [Camera Shot Scale & Angle] -> [Primary Subject, Exact Visual Bible Appearance & Hex Colors, Expressive Acting Pose] -> [Spatial Relationships & Foreground/Midground/Background Environment] -> [Motivated Lighting Direction, Quality & Color Temperature (e.g. warm golden rim light from upper-left casting deep indigo shadows)] -> [Atmospheric Depth & Tactile Details].
   - Use real cinematography variety across shots: alternate Extreme Wide / Establishing, Medium Acting, Intimate Close-Up, Low-Angle Hero, High-Angle / Overhead, and Detail Cutaways so the film feels dynamically directed!
   - Embed exact `#hex` color anchors from the Visual Bible/Palette on recurring characters and key props so FLUX.2 keeps 100% continuity across every cut.
   - Describe ONLY positive visual details (never write "no text", "no watermark", "no blur").
3. True Per-Object & Full Physical Character Animation (Image → Code → Living Motion):
   - Every shot MUST specify concrete physical movement (`subject_micro_motion`, `environment_motion`, `visual_change`):
     • Characters (when present): REAL physical acting & natural body mechanics — arm gestures (waving, pointing, pounding, grabbing props, hands flying up in panic), walking/running strides or weight shifts, crouch anticipation & jumps/recoils, head nods/shakes/tilts, talking mouth movement, dynamic facial acting (brow slams, wide shock eyes, jaw drops, grins), and hair/clothing follow-through. NEVER settle for static characters that only blink!
     • Objects/Machines/Vehicles: rotating gears/wheels, launching/gliding/bouncing paths, glowing/pulsing energy, opening/transforming parts, flowing particles.
     • Environment: multiplane parallax depth, drifting clouds, swaying foliage, rippling water, moving light shafts, embers/rain/snow/dust.

RETURN STRICT JSON:
{{"scenes":[{{"index":0,"purpose":"hook|setup|detail|process|turn|payoff","visual_mode":"image|coded","image_prompt":"rich natural-prose FLUX.2 cinematography prompt (required when visual_mode=image; empty string when coded)","visual_description":"vivid description of the complete frame","composition":"rule-of-thirds framing, leading lines & focal placement","shot_scale":"extreme_wide|wide|medium|close_up|detail|overhead|isometric","camera_angle":"eye_level|low_angle|high_angle|overhead|macro_closeup|isometric","depth_layers":["fg","mid","bg"],"focal_entity":"exact entity id","internal_details":["specific facial, structural, lighting, and prop details"],"environment_motion":"living background/atmosphere/parallax motion","camera_motion":"subtle motivated 2D camera move","subject_pose":"expressive acting pose & facial expression","subject_micro_motion":"concrete character/object/limb/prop movement across this shot","visual_change":"how objects and lighting visibly evolve from start to end of shot","visual_bridge":"clean visual/motion bridge into next shot","continuity_note":"character/palette/prop consistency with adjacent shots","characters":[],"props":[],"environment":"env_id","transition_out":"cut|fade|wipe|iris|paper|zoom"}}]}}
Return exactly {beat_count} scenes indexed 0..{beat_count - 1}.
""".strip()

        data = await self._json_completion(
            stage="shot_list",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=12288,
        )
        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 3:
            raise RuntimeError("Shot list stage must return at least 3 shots")
        scenes = [s for s in raw_scenes[:12] if isinstance(s, dict)]
        if len(scenes) < 3:
            raise RuntimeError("Shot list stage returned malformed shots")
        for idx, scene in enumerate(scenes):
            if idx < len(narration_beats) and narration_beats[idx]:
                scene["narration_beat"] = narration_beats[idx]
        return scenes

    # ------------------------------------------------------------------
    # Orchestrator: runs all 5 stages and assembles the validated film plan
    # ------------------------------------------------------------------
    async def plan(
        self,
        project: dict[str, Any],
        format_overrides: dict[str, dict[str, Any]] | None = None,
        on_narration_ready: Callable[[str], None] | None = None,
        on_stage_progress: Callable[[int], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("OPENAI_API_KEY is not configured")

        async def _report(pct: int) -> None:
            if on_stage_progress is not None:
                try:
                    await on_stage_progress(pct)
                except Exception:
                    logger.warning("deepseek.story.on_stage_progress_failed", exc_info=True)

        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        # 15s -> 4 shots (3-4), 30s -> 7 shots (6-8), 45s -> 10-11, 60s -> 12
        target_shots = max(3, min(12, round(duration / 4.2)))
        minimum_scenes = max(3, min(target_shots, duration // 4 if duration >= 12 else 3))
        min_words = max(20, int(duration * 2.35))
        max_words = max(26, int(duration * 2.65))
        brief = str(project.get("brief") or "").strip()
        language = str(project.get("language") or "en").strip()
        aspect_ratio = str(project.get("aspect_ratio") or "9:16").strip()

        caption_style = extract_caption_style(project.get("visual_style", "AI Auto"))
        format_profile = resolve_video_format(
            clip_type=project.get("clip_type"),
            brief=brief,
            visual_style=project.get("visual_style"),
        )
        format_profile = apply_format_prompt_override(
            format_profile,
            format_overrides,
            project=project,
            caption_style=caption_style,
        )
        explicit_style = resolve_visual_style(project.get("visual_style", "AI Auto"))
        raw_story_addon = str(format_profile.get("story_prompt_addon") or "").strip()
        # Keep Stage 1 (spoken TTS voiceover) 100% free of FLUX.2 image-prompt jargon.
        tts_story_addon = raw_story_addon.split("Every FLUX.2 image_prompt", 1)[0].strip()
        custom_story_block = (
            f"\nGENRE STORYTELLING TONE ({format_profile.get('name', '')} — apply ONLY to spoken story tone/pacing, never mention visuals or cameras):\n{tts_story_addon}\n"
            if tts_story_addon else ""
        )

        # Stage 1: Script-First Voiceover Monologue & Story Beats (zero visuals exist yet!)
        story = await self._plan_script(
            brief=brief,
            duration=duration,
            language=language,
            target_shots=target_shots,
            min_words=min_words,
            max_words=max_words,
            custom_story_block=custom_story_block,
        )
        await _report(18)

        # Kick off TTS IMMEDIATELY after Stage 1 so voice synthesis overlaps Art Direction, Visual Bible & Shot List.
        if on_narration_ready is not None and story.get("narration"):
            try:
                on_narration_ready(story["narration"])
            except Exception:
                logger.warning("deepseek.story.on_narration_ready_failed", exc_info=True)

        # Stage 2: Art Direction & FLUX.2 Visual-Graphy Style Anchor
        art_dir_raw = await self._plan_art_direction(
            brief=brief,
            story=story,
            format_profile=format_profile,
            explicit_style=explicit_style,
        )
        await _report(22)

        # Stage 3: Deep Visual Bible
        bible = await self._plan_visual_bible(
            brief=brief,
            story=story,
            narration_beats=story["narration_beats"],
            art_dir=art_dir_raw,
        )
        await _report(26)
        bible = apply_visual_direction(bible, explicit_style)
        bible["visual_direction"] = validate_visual_direction(bible.get("visual_direction"), bible["style_id"])
        bible["video_format"] = format_profile["id"]
        bible["video_format_name"] = format_profile["name"]
        bible["caption_style"] = caption_style

        art_direction = build_art_direction(
            bible["style_id"],
            requested_style=explicit_style,
            style_notes=bible.get("style_notes", ""),
            craft_blueprint=bible["visual_direction"].get("style_craft_blueprint"),
        )

        # Stage 4: Visual-Counterpoint Cinematic Shot List
        scenes = await self._plan_shot_list(
            brief=brief,
            story=story,
            narration_beats=story["narration_beats"],
            art_dir=art_dir_raw,
            visual_bible=bible,
            aspect_ratio=aspect_ratio,
            duration=duration,
            total_frames=total_frames,
            format_profile=format_profile,
        )
        await _report(30)
        if len(scenes) < minimum_scenes:
            raise RuntimeError(f"DeepSeek must return at least {minimum_scenes} shots")

        # Allocate contiguous 30 FPS frame ranges weighted by narration beat length.
        beats = [str(scene.get("narration_beat") or "").strip() for scene in scenes]
        use_beat_weights = all(bool(b) for b in beats)
        weights: list[int] = [
            max(3, len(beat.split())) if use_beat_weights else 1
            for beat in beats
        ]
        total_weight = sum(weights)
        min_shot_frames = min(24, max(1, total_frames // len(scenes)))
        cumulative = 0
        cursor = 0
        for index, (scene, weight) in enumerate(zip(scenes, weights, strict=True)):
            cumulative += weight
            remaining = len(scenes) - index - 1
            if remaining == 0:
                end = total_frames
            else:
                raw_end = round(total_frames * cumulative / total_weight)
                end = max(cursor + min_shot_frames, min(total_frames - remaining * min_shot_frames, raw_end))
            scene.update({"index": index, "start_frame": cursor, "end_frame": end})
            scene.setdefault("purpose", f"Shot {index + 1}")
            scene.setdefault("visual_description", scene["purpose"])
            scene.setdefault("visual_objective", scene["visual_description"])
            scene.setdefault("complexity", "medium")
            scene.setdefault("characters", [])
            scene.setdefault("props", [])
            scene.setdefault("environment", "")
            scene.setdefault("action", scene.get("environment_motion") or scene.get("visual_change") or scene["visual_description"])
            scene.setdefault("camera", scene.get("camera_motion") or "smooth 2D framing")
            scene.setdefault("transition_out", "cut")
            cursor = end

        scenes = validate_scene_plan(scenes, total_frames)
        character_ids = {x["id"] for x in bible["characters"]}
        prop_ids = {x["id"] for x in bible["props"]}
        environment_ids = {x["id"] for x in bible["environments"]}
        mechanism_ids = {x["id"] for x in bible.get("mechanisms", [])}
        patterns_by_mechanism = {
            m["id"]: {p["id"] for p in m.get("action_patterns", [])}
            for m in bible.get("mechanisms", [])
        }
        for scene in scenes:
            scene["characters"] = [cid for cid in scene["characters"] if cid in character_ids]
            scene["props"] = [pid for pid in scene["props"] if pid in prop_ids]
            if scene["environment"] and scene["environment"] not in environment_ids:
                scene["environment"] = next(iter(environment_ids), "")
            scene["mechanism_actions"] = [
                action for action in scene.get("mechanism_actions", [])
                if action.get("mechanism_id") in mechanism_ids
                and action.get("pattern_id") in patterns_by_mechanism.get(action["mechanism_id"], set())
            ]

        return {
            "planner_version": "4-stage-script-first-v4",
            "title": story["title"],
            "core_premise": story["core_premise"],
            "visual_thread": art_dir_raw.get("style_notes", ""),
            "image_style_prefix": art_dir_raw.get("image_style_prefix", ""),
            "narration": story["narration"],
            "visual_bible": bible,
            "art_direction": art_direction,
            "scenes": scenes,
        }
