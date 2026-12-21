"""Unified 2-Stage Topic-First Animation Planner:
  Stage 1: Creative Director & Storyteller (topic analysis, visual metaphor,
           motion personality, spoken script + voice cast -> immediate TTS kickoff)
  Stage 2: Animation Blueprint (reusable animated environments/objects/characters,
           3-beat motion choreography, Magic Move entry/exit anchors, accent budget)
"""
from __future__ import annotations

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
from .visual_languages import build_router_menu, normalize_visual_language
from .voices import catalog_for_prompt, normalize_text_for_tts, resolve_deepgram_voice_id

logger = logging.getLogger(__name__)


def _compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _close_truncated_json(text: str) -> str:
    """Close unclosed quotes/brackets/braces when a model stops 1-2 delimiters short at EOF."""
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
    raise ValueError("Planner stage must return a JSON object")


def _clean_anchor_map(raw: Any) -> dict[str, dict[str, float]]:
    """Normalize Magic Move entry/exit anchors to bounded 0..1 stage coordinates."""
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, float]] = {}
    for entity_id, spec in list(raw.items())[:8]:
        if not isinstance(entity_id, str) or not entity_id.strip() or not isinstance(spec, dict):
            continue
        try:
            x = max(0.05, min(0.95, float(spec.get("x", 0.5))))
            y = max(0.08, min(0.88, float(spec.get("y", 0.45))))
            scale = max(0.25, min(2.4, float(spec.get("scale", 1.0))))
            rot = max(-1.6, min(1.6, float(spec.get("rot", 0.0))))
        except (TypeError, ValueError):
            continue
        cleaned[entity_id.strip()[:48]] = {
            "x": round(x, 3),
            "y": round(y, 3),
            "scale": round(scale, 3),
            "rot": round(rot, 3),
        }
    return cleaned


class DeepSeekStoryPlanner:
    """Unified 2-stage topic-first animation director & motion blueprint planner.

    Stage 1 (Creative Director & Storyteller):
      Analyzes the raw topic -> chooses 1 evolving visual metaphor, topic-native
      aesthetic & motion personality, tight spoken script + voice cast ->
      immediately fires Deepgram TTS in parallel with Stage 2.

    Stage 2 (Animation Blueprint & Motion Choreography):
      Designs the reusable animated cast (environments, hero objects/mechanisms,
      characters) and shot-by-shot 3-beat choreography with Magic Move
      entry/exit anchors, progressive disclosure, subtle contrast pacing,
      and exact spoken trigger words.
    """

    def __init__(self, settings: Settings):
        # Prefer higher-reasoning Terra model for creative direction & blueprint
        # intelligence when configured, with seamless Luna fallback.
        terra = getattr(settings, "OPENAI_TERRA_MODEL", "") or ""
        luna = getattr(settings, "OPENAI_LUNA_MODEL", "") or "gpt-6-luna"
        self.model = terra or luna
        configured_effort = (
            getattr(settings, "OPENAI_REASONING_EFFORT_TERRA", "low")
            if terra
            else getattr(settings, "OPENAI_REASONING_EFFORT_LUNA", "none")
        ) or "none"
        # Cap planner reasoning to 'low' so 2-stage planning stays ~25-35s instead of 90s+
        self.reasoning_effort = "low" if configured_effort in {"medium", "high"} else configured_effort
        self.enable_thinking = self.reasoning_effort != "none"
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
        }
        if self.reasoning_effort and self.reasoning_effort != "none":
            kwargs["reasoning_effort"] = self.reasoning_effort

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
                    "reasoning_effort": kwargs.get("reasoning_effort", "none"),
                    "finish_reason": getattr(choice, "finish_reason", None),
                    **usage_info,
                },
            )
            if not raw:
                finish_reason = getattr(choice, "finish_reason", None)
                last_error = RuntimeError(
                    f"Planner returned empty JSON for stage '{stage}' "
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
                    f"Planner returned invalid JSON for stage '{stage}' "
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
    # Stage 1: Unified Creative Director, Visual Metaphor & Spoken Script
    # ------------------------------------------------------------------
    async def _plan_creative_direction(
        self,
        *,
        brief: str,
        duration: int,
        language: str,
        aspect_ratio: str,
        target_shots: int,
        min_words: int,
        max_words: int,
        requested_voice_id: str,
        explicit_style: str | None,
        optional_hint: str,
    ) -> dict[str, Any]:
        voices_menu = catalog_for_prompt(language)
        is_ai_auto_voice = (requested_voice_id or "").strip().lower() in {"", "ai_auto", "auto"}
        voice_rule = (
            f"The user selected AI Auto voice casting. Pick the single best narrator voice (plus optional distinct character voices if dialogue truly elevates this topic) ONLY from this exact catalog:\n{voices_menu}"
            if is_ai_auto_voice
            else f"The user selected voice `{requested_voice_id}`. Use `{requested_voice_id}` as the narrator voice."
        )
        style_rule = (
            f"Honor the requested base style_id `{explicit_style}` while still deriving 100% of colors, lighting, textures, and motion personality from the topic."
            if explicit_style
            else f"Choose the single best renderer style_id from {sorted(STYLE_IDS)} that authentically fits this topic's soul (e.g. `cinematic-editorial` for lush explainers/stories, `isometric-technical` for systems/cities/machines, `layered-paper` for fables/philosophy, `blueprint` for engineering, `engraving` for history, `70s-poster` for space/mystery/noir, `comic` for playful character comedy, `risograph` for punchy cultural/data essays)."
        )
        router_menu = build_router_menu()
        hint_block = f"\nOPTIONAL USER/ADMIN CREATIVE HINT (blend naturally, never make it robotic):\n{optional_hint}\n" if optional_hint else ""

        system_prompt = (
            "You are an acclaimed Creative Director and Storyteller at a boutique 2D animation studio "
            "(the craft level of Kurzgesagt, Vox, Fern, TED-Ed, and Pixar shorts).\n"
            "Your job: take ONE raw user topic, pick the SINGLE best Visual Language from our 14-language engine, "
            "and invent a genuinely fascinating, visually cohesive, subtle yet magnetic animated short film concept AND its exact spoken narration script.\n\n"
            f"{router_menu}\n\n"
            "CREATIVE EXCELLENCE PRINCIPLES:\n"
            "1. UNIVERSAL VISUAL CHAPTERS (NEVER STUCK ON ONE STATIC OBJECT!): Think like a world-class 2D animation studio. "
            "Unify the film with one cohesive Visual Language and story arc, BUT design EVERY beat as a genuinely distinct visual chapter! "
            "Actively evolve **setting, scale, perspective, and visual centerpiece** across beats (Establishing World -> Close-Up / Mechanism Cutaway -> System / Character Interaction -> Bold Visual Contrast / Comparison -> Payoff Wide). "
            "Derive 100% of worlds, objects, and metaphors purely from the user's topic — NEVER park one static prop in the center of the whole video.\n"
            "2. MAGNETIC SPOKEN STORYTELLING: Open immediately on an intriguing concrete hook or counter-intuitive image "
            "(never 'Welcome to...', 'Have you ever wondered...', or textbook summaries). Build with 'But / Therefore' momentum "
            "to an unforgettable insight, twist, or punchline.\n"
            "3. TOPIC-NATIVE MOTION PERSONALITY: Match the pacing and temperament to the topic — stately, weighted, and atmospheric "
            "for history/mystery/philosophy; crisp, surgical, and luminous for science/tech; snappy and expressive with deadpan holds "
            "for comedy. Reserve high-impact accents (slam/shake/crash-zoom) ONLY for 1-2 peak beats.\n"
            "4. SPOKEN TTS PURITY: Write natural, conversational spoken lines (no stage directions, no bracket tags, no emojis). "
            f"Keep total spoken word count strictly between {min_words} and {max_words} words for a {duration}s film, "
            f"split into exactly {target_shots} tightly paced beats.\n"
            "5. TRIGGER WORDS & PER-BEAT VISUAL HOOK: For every beat, specify BOTH the sharpest spoken `trigger_word` "
            "(verbatim word from that beat's text) AND a concrete `visual_hook` describing the DISTINCT visual scene/perspective/metaphor for that beat (must visually evolve from the previous beat!).\n"
            "6. LUMINOUS, HIGH-CONTRAST COLOR & LIGHTING: Design a vibrant, readable 60-30-10 color palette with strong figure-ground contrast, "
            "warm key light vs. cool shadow separation, and bright readable subjects — NEVER muddy dark-on-dark scenes!\n\n"
            f"{voice_rule}\n{style_rule}{hint_block}\n"
            "Return STRICT JSON only with this exact schema:\n"
            "{\n"
            '  "title": "Short punchy title (<=65 chars)",\n'
            '  "core_premise": "1-sentence hook + central insight/twist",\n'
            '  "visual_metaphor": "The topic-native overarching visual arc linking the distinct chapters from opening hook to payoff",\n'
            '  "visual_language": "exact id from the 14 available visual languages",\n'
            '  "secondary_visual_language": null,\n'
            '  "room_theme": "cozy_living_room|night_bedroom|sunny_park (only if visual_language is cartoon_world, else null)",\n'
            '  "style_id": "one of the allowed style_ids",\n'
            '  "style_notes": "Concrete art direction: medium, surface texture, line weight, depth, lighting atmosphere",\n'
            '  "motion_personality": {\n'
            '    "tempo": "contemplative|measured|crisp|snappy",\n'
            '    "easing_character": "weighted_cinema|surgical_spring|tactile_craft|elastic_comic",\n'
            '    "camera_feel": "slow atmospheric drift with deliberate reveals",\n'
            '    "accent_budget": "1-2 peak beats only (specify which beat indices get bold punctuation)"\n'
            "  },\n"
            '  "visual_direction": {\n'
            '    "visual_genre": "short topic-native visual genre label",\n'
            '    "lighting_mood": "e.g. warm golden rim over cool slate shadows",\n'
            '    "camera_style": "e.g. continuous gliding lens with subtle depth parallax",\n'
            '    "motion_feel": "e.g. smooth weighted glides with crisp micro-accents",\n'
            '    "palette": {\n'
            '      "bg": "#hex backdrop", "bg2": "#hex secondary backdrop",\n'
            '      "ink": "#hex foreground ink/contrast", "primary": "#hex vibrant main subject",\n'
            '      "accent": "#hex bright focal highlight (10% budget)", "secondary": "#hex supporting tone",\n'
            '      "highlight": "#hex luminous key rim light", "shadow": "#hex deep shadow"\n'
            "    },\n"
            '    "style_craft_blueprint": {\n'
            '      "color_strategy": "60-30-10 topic-native palette logic",\n'
            '      "lighting_strategy": "key light direction, rim light, atmospheric shafts",\n'
            '      "edge_and_line": "silhouette and contour craft (lineless, tapered ink, etched, etc.)",\n'
            '      "surface_and_texture": "gradients, paper grain, subtle glow, material contrast",\n'
            '      "motion_cadence": "contrast between calm breathing beats and crisp reveals"\n'
            "    }\n"
            "  },\n"
            '  "narration_mode": "single_narrator|multi_voice",\n'
            '  "voice_cast": [{"speaker": "narrator", "voice_id": "flux-...", "role": "narrator"}],\n'
            '  "beats": [\n'
            "    {\n"
            '      "index": 0,\n'
            '      "speaker": "narrator",\n'
            '      "voice_id": "flux-...",\n'
            '      "energy": "calm|curious|tense|punchy|dramatic|warm",\n'
            '      "trigger_word": "verbatim word from text",\n'
            '      "visual_hook": "Distinct visual chapter/scene for this beat (changes scale, world, or subject from prior beat)",\n'
            '      "text": "Spoken line for this beat"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        user_prompt = (
            f"TOPIC: {brief}\n"
            f"DURATION: {duration} seconds | ASPECT RATIO: {aspect_ratio} | LANGUAGE: {language}\n"
            f"TARGET BEATS / SHOTS: {target_shots} | SPOKEN WORD BUDGET: {min_words}-{max_words} words.\n"
            "Create an extraordinary, subtle, visually unforgettable animated short film direction and spoken script."
        )
        data = await self._json_completion(
            stage="creative_direction",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=8192,
        )

        raw_beats = data.get("beats")
        if not isinstance(raw_beats, list) or len(raw_beats) < 3:
            raise RuntimeError("Creative director must return at least 3 spoken beats")

        default_voice = resolve_deepgram_voice_id(requested_voice_id, language)
        beats: list[dict[str, Any]] = []
        dialogue_segments: list[dict[str, Any]] = []
        spoken_parts: list[str] = []
        for idx, item in enumerate(raw_beats[:12]):
            if not isinstance(item, dict):
                continue
            text = normalize_text_for_tts(str(item.get("text") or "").strip())
            if not text:
                continue
            speaker = str(item.get("speaker") or "narrator").strip() or "narrator"
            raw_vid = str(item.get("voice_id") or "").strip()
            vid = resolve_deepgram_voice_id(raw_vid or requested_voice_id, language) if is_ai_auto_voice else default_voice
            energy = str(item.get("energy") or "curious").strip().lower()
            trigger_word = str(item.get("trigger_word") or "").strip()
            visual_hook = str(item.get("visual_hook") or "").strip()
            beat_idx = len(beats)
            beats.append({
                "index": beat_idx,
                "speaker": speaker,
                "voice_id": vid,
                "energy": energy,
                "trigger_word": trigger_word,
                "visual_hook": visual_hook,
                "text": text,
            })
            dialogue_segments.append({
                "beat_index": beat_idx,
                "speaker": speaker,
                "voice_id": vid,
                "text": text,
                "pause_after_ms": 140 if idx < len(raw_beats) - 1 else 0,
            })
            spoken_parts.append(text)

        if len(beats) < 3:
            raise RuntimeError("Creative director produced fewer than 3 non-empty spoken beats")

        style_id = str(data.get("style_id") or "cinematic-editorial").strip()
        if style_id not in STYLE_IDS:
            style_id = explicit_style if explicit_style in STYLE_IDS else "cinematic-editorial"
        if explicit_style and explicit_style in STYLE_IDS:
            style_id = explicit_style

        distinct_voices = {seg["voice_id"] for seg in dialogue_segments}
        narration_mode = "multi_voice" if len(distinct_voices) > 1 else "single_narrator"
        visual_language = normalize_visual_language(data.get("visual_language"), default="cosmos")
        raw_secondary = data.get("secondary_visual_language")
        secondary_visual_language = (
            normalize_visual_language(raw_secondary, default=visual_language)
            if raw_secondary and str(raw_secondary).strip().lower() not in {"none", "null"}
            else None
        )
        if secondary_visual_language == visual_language:
            secondary_visual_language = None
        raw_room = str(data.get("room_theme") or "").strip().lower()
        room_theme = raw_room if raw_room in {"cozy_living_room", "night_bedroom", "sunny_park"} else None

        _lang_to_style = {
            "cosmos": "cinematic-editorial",
            "editorial": "risograph",
            "cartoon_world": "comic",
            "isometric": "isometric-technical",
            "paper_cutout": "layered-paper",
            "whiteboard": "line",
            "blueprint_schematic": "blueprint",
            "tech_glass": "cinematic-editorial",
            "comic_pop": "comic",
            "noir_documentary": "70s-poster",
            "anatomical_bio": "cinematic-editorial",
            "retro_pixel_arcade": "pixel-art",
            "minimal_kinetic_type": "risograph",
            "storybook_myth": "cinematic-editorial",
        }
        if not explicit_style:
            mapped_style = _lang_to_style.get(visual_language)
            if mapped_style in STYLE_IDS:
                style_id = mapped_style

        return {
            "title": str(data.get("title") or brief[:65]).strip()[:76],
            "core_premise": str(data.get("core_premise") or brief[:220]).strip(),
            "visual_metaphor": str(data.get("visual_metaphor") or "").strip(),
            "visual_language": visual_language,
            "secondary_visual_language": secondary_visual_language,
            "room_theme": room_theme,
            "style_id": style_id,
            "style_notes": str(data.get("style_notes") or "").strip(),
            "motion_personality": data.get("motion_personality") if isinstance(data.get("motion_personality"), dict) else {},
            "visual_direction": validate_visual_direction(data.get("visual_direction"), style_id),
            "narration": " ".join(spoken_parts),
            "narration_mode": narration_mode,
            "voice_cast": data.get("voice_cast") if isinstance(data.get("voice_cast"), list) else [],
            "dialogue_segments": dialogue_segments if narration_mode == "multi_voice" else [],
            "beats": beats,
            "narration_beats": [b["text"] for b in beats],
        }

    # ------------------------------------------------------------------
    # Stage 2: Unified Animation Blueprint (Reusable Cast + Motion Choreography)
    # ------------------------------------------------------------------
    async def _plan_animation_blueprint(
        self,
        *,
        brief: str,
        creative: dict[str, Any],
        aspect_ratio: str,
        duration: int,
        total_frames: int,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        beats = creative["beats"]
        n_shots = len(beats)
        safe_caption_y = "0.72" if aspect_ratio == "9:16" else "0.74"

        system_prompt = (
            "You are a Lead Animation Director designing the complete **Reusable Visual Cast** and "
            "**Shot-by-Shot Kinetic Motion Blueprint** for a pure Canvas 2D animated short film.\n\n"
            "CORE ANIMATION ARCHITECTURE:\n"
            "1. MULTI-WORLD, MULTI-CENTERPIECE VISUAL CAST (100% TOPIC-DERIVED — NEVER ONE STATIC OBJECT!):\n"
            "   - Design **2-4 DISTINCT `environments`** derived purely from the topic so the film visually journeys across settings, scales, or layers (e.g. establishing world, interior/cutaway layer, graphic comparison/system stage, payoff setting). NEVER keep the entire film on 1 single backdrop!\n"
            "   - Design **3-6 DISTINCT `props` / visual centerpieces** (hero objects, interior cutaways, mechanisms, data visuals, living elements, or metaphors) with sculpted anatomy AND explicit `moving_parts` + `animation_params` (e.g. `[\"openAmt\", \"glow\", \"spin\", \"pulse\"]`).\n"
            "   - Design 0-3 `characters` ONLY if this topic naturally features people/creatures (give each character a distinct silhouette & `FaceDNA`). Never force generic humans into a pure science/object topic!\n"
            "   - Honor every beat's `visual_hook`! At least 60% of shots MUST introduce a genuinely NEW environment, cutaway interior, scale jump, or visual centerpiece.\n"
            "2. SMART CONTINUITY + ANTI-STAGNATION RULE:\n"
            "   - Use Magic-Move (`entry_anchors` -> `exit_anchors`) ONLY when a subject intentionally hands off between 2 adjacent shots (e.g. diving through a hero object into its interior layer, or gliding an object aside to open room for a comparison). NEVER reuse the exact same `(environment, primary prop)` pair for more than 2 consecutive shots!\n"
            "   - BOLD SCALE RULE: Hero centerpieces MUST command the screen (`scale: 1.0` to `1.45` when focal; `0.72` to `0.92` when paired with a comparison/callout). NEVER shrink a primary subject to a tiny `0.4` dot!\n"
            "   - VISIBLE MOTION DELTA RULE: Every shot MUST visibly transform between start and end — pop/slam a new centerpiece in, glide it at least 0.16 in x/y or 0.25 in scale, split-reveal its interior, animate a live comparison/counter, or dive through into the next scale!\n"
            "   - Coordinates are normalized `0.0..1.0` (`x`: left->right, `y`: top->bottom; keep focal subjects cleanly within `x: 0.22..0.78`, `y: 0.22.." + safe_caption_y + "` so nothing clips off-edge or behind captions). Keep simultaneously visible hero centers separated by at least `0.28`.\n"
            "3. PROGRESSIVE DISCLOSURE & 3-BEAT MOTION CHOREOGRAPHY PER SHOT:\n"
            "   - NEVER show the entire finished composition static on frame 0.\n"
            "   - Every shot has a 3-beat timeline:\n"
            "     • `setup` (0.00-0.25): intriguing partial opening, atmospheric light, or smooth handoff from previous shot.\n"
            "     • `action` (0.25-0.70): primary kinetic event synced to `trigger_word` — e.g. `popIn`, `glide`, `splitReveal`, `focusDim`, `flowPath`, `zoomLens`, `stagger` cascade, animated stat/comparison reveal, or peak `slamIn`.\n"
            "     • `settle` (0.70-1.00): graceful follow-through, ambient living micro-motion, and lead-out toward `transition_out`.\n"
            "4. SUBTLETY & CONTRAST (ACCENT BUDGET):\n"
            "   - Keep 70-80% of motion graceful, weighted, and visually spacious.\n"
            "   - Use high-impact `slamIn` / `impactShake` / `crash_zoom` at most 1-2 times in the ENTIRE film (Hook and/or Climax) so they land with real weight.\n"
            "5. VARIED CINEMATIC FRAMING, LAYOUTS & TRANSITIONS: Vary `shot_scale` (`wide`, `medium`, `close_up`, `extreme_closeup`, `cutaway`, `aerial`, `macro`), visual layout (centered hero, side-by-side comparison, interior cross-section, character interaction, animated data/system showcase), and `transition_out` (`zoom_through`, `match_glide`, `whip_pan`, `crossfade`) so every 3-5 seconds feels visually fresh!\n\n"
            "Return STRICT JSON only with this exact schema:\n"
            "{\n"
            '  "visual_bible": {\n'
            '    "environments": [\n'
            '      {"id": "snake_id", "name": "...", "design": "rich layered visual design", "background": "far plane", "midground": "mid plane", "foreground": "fg framing elements", "atmosphere": "light shafts/motes/haze", "spatial_layout": "depth & horizon notes"}\n'
            "    ],\n"
            '    "props": [\n'
            '      {"id": "snake_id", "name": "...", "design": "sculpted Canvas 2D geometry, materials, colors, highlights", "material": "...", "relative_scale": "...", "moving_parts": ["part1"], "animation_params": ["param1", "param2"]}\n'
            "    ],\n"
            '    "characters": [\n'
            '      {"id": "snake_id", "name": "...", "design": "distinctive silhouette, colors, face/form, clothing/features", "animation_params": ["pose", "expr", "lean"]}\n'
            "    ],\n"
            '    "mechanisms": []\n'
            "  },\n"
            '  "scenes": [\n'
            "    {\n"
            '      "index": 0,\n'
            '      "purpose": "2-4 word shot title",\n'
            '      "narration_beat": "exact spoken text from beat 0",\n'
            '      "trigger_word": "exact trigger word from beat 0",\n'
            '      "shot_scale": "wide|medium|close_up|extreme_closeup|cutaway|aerial|macro",\n'
            '      "environment": "environment_id",\n'
            '      "characters": ["char_id"],\n'
            '      "props": ["prop_id"],\n'
            '      "opening_mystery": "what is subtly visible at t=0 before the reveal",\n'
            '      "visual_description": "concrete composition, negative space, lighting, and layered depth",\n'
            '      "visual_change": "exact visual transformation from start to end of shot",\n'
            '      "beats_timeline": {\n'
            '        "setup": "0.00-0.25: ...",\n'
            '        "action": "0.25-0.70 (on trigger_word): ...",\n'
            '        "settle": "0.70-1.00: ..."\n'
            "      },\n"
            '      "motion_fx": ["popIn", "glide", "focusDim"],\n'
            '      "is_peak_accent": false,\n'
            '      "camera_motion": "specific motivated camera move (e.g. gentle 6% push-in toward center)",\n'
            '      "entry_anchors": {"prop_id": {"x": 0.5, "y": 0.42, "scale": 1.15, "rot": 0}},\n'
            '      "exit_anchors": {"prop_id": {"x": 0.28, "y": 0.34, "scale": 0.72, "rot": 0}},\n'
            '      "transition_out": "match_glide|zoom_through|whip_pan|crossfade|cut"\n'
            "    }\n"
            "  ]\n"
            "}"
        )

        lang_line = f"VISUAL LANGUAGE: {creative['visual_language']}"
        if creative.get("secondary_visual_language"):
            lang_line += f" (secondary mid-video shift: {creative['secondary_visual_language']})"
        if creative.get("room_theme"):
            lang_line += f" | CARTOON ROOM: {creative['room_theme']}"

        user_prompt = (
            f"TOPIC: {brief}\n"
            f"DURATION: {duration}s ({total_frames} frames @ 30 FPS) | ASPECT: {aspect_ratio} | SHOTS: {n_shots}\n"
            f"TITLE: {creative['title']}\n"
            f"CORE PREMISE: {creative['core_premise']}\n"
            f"EVOLVING VISUAL METAPHOR: {creative['visual_metaphor']}\n"
            f"{lang_line}\n"
            f"STYLE: {creative['style_id']} — {creative['style_notes']}\n"
            f"MOTION PERSONALITY: {_compact_json(creative['motion_personality'])}\n"
            f"VISUAL DIRECTION: {_compact_json(creative['visual_direction'])}\n"
            f"SPOKEN BEATS ({n_shots} shots — output EXACTLY {n_shots} scenes matching indices 0..{n_shots - 1}):\n"
            f"{_compact_json(beats)}"
        )

        data = await self._json_completion(
            stage="animation_blueprint",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=16384,
        )

        raw_bible = data.get("visual_bible") if isinstance(data.get("visual_bible"), dict) else {}
        bible = validate_visual_bible({
            "style_id": creative["style_id"],
            "style_notes": creative["style_notes"],
            "visual_direction": creative["visual_direction"],
            "characters": raw_bible.get("characters") if isinstance(raw_bible.get("characters"), list) else [],
            "props": raw_bible.get("props") if isinstance(raw_bible.get("props"), list) else [],
            "environments": raw_bible.get("environments") if isinstance(raw_bible.get("environments"), list) else [],
            "mechanisms": raw_bible.get("mechanisms") if isinstance(raw_bible.get("mechanisms"), list) else [],
        })
        bible["visual_metaphor"] = creative["visual_metaphor"]
        bible["motion_personality"] = creative["motion_personality"]

        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 3:
            raise RuntimeError("Animation blueprint must return at least 3 shots")

        # Normalize scenes and lock 1:1 with spoken beats where possible
        scenes: list[dict[str, Any]] = []
        for idx, raw in enumerate(raw_scenes[:12]):
            if not isinstance(raw, dict):
                continue
            beat = beats[idx] if idx < len(beats) else {}
            scene = dict(raw)
            scene["index"] = len(scenes)
            scene["narration_beat"] = str(beat.get("text") or scene.get("narration_beat") or "").strip()
            scene["trigger_word"] = str(scene.get("trigger_word") or beat.get("trigger_word") or "").strip()
            scene["speaking_character"] = str(beat.get("speaker") or "").strip()
            scene["energy"] = str(beat.get("energy") or "curious").strip()
            scene["entry_anchors"] = _clean_anchor_map(scene.get("entry_anchors"))
            scene["exit_anchors"] = _clean_anchor_map(scene.get("exit_anchors"))
            if not isinstance(scene.get("motion_fx"), list):
                scene["motion_fx"] = []
            scene["motion_fx"] = [str(fx).strip()[:40] for fx in scene["motion_fx"][:6] if str(fx).strip()]
            scene["is_peak_accent"] = bool(scene.get("is_peak_accent", False))
            scenes.append(scene)

        # Enforce Accent Budget: at most 2 peak high-impact accents in the whole film
        peak_indices = [i for i, s in enumerate(scenes) if s.get("is_peak_accent")]
        for extra_idx in peak_indices[2:]:
            scenes[extra_idx]["is_peak_accent"] = False

        # Ensure cross-shot anchor continuity: if Shot i has exit_anchors for an entity
        # present in Shot i+1 and Shot i+1 omitted entry_anchors for it, inherit automatically.
        for i in range(len(scenes) - 1):
            curr_exits = scenes[i].get("exit_anchors") or {}
            nxt = scenes[i + 1]
            nxt_entities = set(nxt.get("props") or []) | set(nxt.get("characters") or [])
            nxt_entries = nxt.setdefault("entry_anchors", {})
            for eid, anchor in curr_exits.items():
                if eid in nxt_entities and eid not in nxt_entries:
                    nxt_entries[eid] = dict(anchor)

        return bible, scenes

    # ------------------------------------------------------------------
    # Orchestrator: 2 clean stages + immediate TTS overlap
    # ------------------------------------------------------------------
    async def plan(
        self,
        project: dict[str, Any],
        format_overrides: dict[str, dict[str, Any]] | None = None,
        on_narration_ready: Callable[[Any], None] | None = None,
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
        target_shots = max(3, min(12, round(duration / 4.2)))
        minimum_scenes = max(3, min(target_shots, duration // 4 if duration >= 12 else 3))
        min_words = max(18, int(duration * 2.15))
        max_words = max(24, int(duration * 2.40))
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

        # Treat any legacy format selection or admin override purely as a soft aesthetic hint
        # rather than a rigid contradictory rulebook.
        optional_hint_parts: list[str] = []
        if not format_profile.get("ai_auto") and format_profile.get("name"):
            optional_hint_parts.append(f"Preferred visual flavor: {format_profile['name']}.")
        if format_profile.get("story_prompt_addon"):
            addon_clean = str(format_profile["story_prompt_addon"]).split("Every FLUX.2 image_prompt", 1)[0].strip()
            if addon_clean:
                optional_hint_parts.append(addon_clean[:500])
        optional_hint = " ".join(optional_hint_parts).strip()

        # Stage 1: Unified Creative Director, Visual Metaphor & Spoken Script
        creative = await self._plan_creative_direction(
            brief=brief,
            duration=duration,
            language=language,
            aspect_ratio=aspect_ratio,
            target_shots=target_shots,
            min_words=min_words,
            max_words=max_words,
            requested_voice_id=str(project.get("voice_id") or "ai_auto"),
            explicit_style=explicit_style,
            optional_hint=optional_hint,
        )
        await _report(18)

        # Kick off Deepgram TTS immediately so audio synthesis overlaps Stage 2 Blueprint!
        if on_narration_ready is not None and creative.get("narration"):
            try:
                on_narration_ready(creative)
            except Exception:
                logger.warning("deepseek.story.on_narration_ready_failed", exc_info=True)

        # Stage 2: Reusable Animated Cast & Shot-by-Shot Kinetic Blueprint
        bible, scenes = await self._plan_animation_blueprint(
            brief=brief,
            creative=creative,
            aspect_ratio=aspect_ratio,
            duration=duration,
            total_frames=total_frames,
        )
        await _report(30)

        if len(scenes) < minimum_scenes:
            raise RuntimeError(f"Animation blueprint must return at least {minimum_scenes} shots")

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

        # Allocate contiguous 30 FPS frame ranges weighted by narration beat word count
        # (subsequently snapped to exact Deepgram word timestamps in internal.py).
        beats_text = [str(scene.get("narration_beat") or "").strip() for scene in scenes]
        use_beat_weights = all(bool(b) for b in beats_text)
        weights = [max(3, len(b.split())) if use_beat_weights else 1 for b in beats_text]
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
            scene.setdefault("action", scene.get("visual_change") or scene["visual_description"])
            scene.setdefault("camera", scene.get("camera_motion") or "motivated cinematic camera")
            scene.setdefault("transition_out", "match_glide")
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
            "planner_version": "unified-visual-language-director-v2",
            "title": creative["title"],
            "core_premise": creative["core_premise"],
            "visual_metaphor": creative["visual_metaphor"],
            "visual_language": creative["visual_language"],
            "secondary_visual_language": creative.get("secondary_visual_language"),
            "room_theme": creative.get("room_theme"),
            "motion_personality": creative["motion_personality"],
            "visual_thread": creative["style_notes"],
            "narration": creative["narration"],
            "narration_mode": creative["narration_mode"],
            "voice_cast": creative["voice_cast"],
            "dialogue_segments": creative["dialogue_segments"],
            "visual_bible": bible,
            "art_direction": art_direction,
            "scenes": scenes,
        }
