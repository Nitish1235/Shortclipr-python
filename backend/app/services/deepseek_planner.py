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
import uuid
from typing import Any, Awaitable, Callable

from openai import AsyncOpenAI

from ..core.config import LUNA_MODEL, Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import (
    SUPPORTED_STYLE_IDS,
    apply_visual_direction,
    extract_caption_style,
    resolve_visual_style,
    strip_caption_suffix,
)
from .video_formats import apply_format_prompt_override, locked_visual_language_for_format, resolve_video_format
from .sequence_continuity import link_scene_sequence
from .character_rig import character_kind, normalize_acting, planner_rig_guide
from .film_sound import normalize_mood, normalize_shift
from .visual_languages import (
    CONTENT_MODES,
    LAYOUT_MENU,
    build_router_menu,
    infer_visual_language_from_topic,
    normalize_content_mode,
    normalize_layout_type,
    normalize_visual_language,
)
from . import storytelling
from .voices import catalog_for_prompt, resolve_deepgram_voice_id

logger = logging.getLogger(__name__)

LANGUAGE_TO_STYLE = {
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


def requested_renderer_style(visual_style: Any) -> str | None:
    """Return a renderer style id only when the user sent one explicitly."""
    raw = strip_caption_suffix(visual_style)
    return raw if raw in SUPPORTED_STYLE_IDS else None


def apply_format_language_lock(
    creative: dict[str, Any],
    *,
    format_profile: dict[str, Any],
    visual_style: Any = None,
) -> dict[str, Any]:
    """Overwrite the creative result with a mapped format language before the blueprint."""
    locked = locked_visual_language_for_format(format_profile=format_profile)
    if not locked:
        return creative
    creative["visual_language"] = locked
    secondary = creative.get("secondary_visual_language")
    if secondary and secondary != locked:
        creative["secondary_visual_language"] = None
    if locked != "cartoon_world":
        creative["room_theme"] = None
    if not requested_renderer_style(visual_style):
        mapped_style = LANGUAGE_TO_STYLE.get(locked)
        if mapped_style in STYLE_IDS:
            creative["style_id"] = mapped_style
    return creative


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


def _as_bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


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


def _align_scenes_to_beats(raw_scenes: list[Any], beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return exactly one scene per spoken beat, filling any shot the blueprint skipped."""
    valid = [s for s in raw_scenes if isinstance(s, dict)]
    by_text = {str(s.get("narration_beat") or "").strip(): s for s in valid if s.get("narration_beat")}
    if len(valid) == len(beats) and all(
        str(scene.get("narration_beat") or "").strip() == str(beat.get("text") or "").strip()
        for scene, beat in zip(valid, beats)
    ):
        return valid
    if len(valid) == len(beats) and not any(str(scene.get("narration_beat") or "").strip() for scene in valid):
        return valid
    by_index: dict[int, dict[str, Any]] = {}
    for s in valid:
        if isinstance(s.get("index"), int) and not isinstance(s.get("index"), bool):
            by_index.setdefault(s["index"], s)
    used: set[int] = set()
    aligned: list[dict[str, Any]] = []
    for idx, beat in enumerate(beats):
        match = by_text.get(beat.get("text", ""))
        if match is None or id(match) in used:
            match = by_index.get(idx) if len(by_index) == len(valid) else (valid[idx] if idx < len(valid) else None)
        if match is not None and id(match) not in used:
            used.add(id(match))
            aligned.append(match)
            continue
        prev = aligned[-1] if aligned else {}
        proof = beat.get("visual_proof") or beat.get("text", "")
        aligned.append({
            "index": idx,
            "purpose": f"Shot {idx + 1}",
            "layout_type": beat.get("layout_type"),
            "visual_proof": proof,
            "visual_description": proof,
            "visual_change": proof,
            "environment": prev.get("environment", ""),
            "characters": list(prev.get("characters") or []),
            "props": list(prev.get("props") or []),
            "shot_scale": "medium",
            "sequence_link": "new_angle" if prev else "open",
            "transition_out": "cut",
        })
    return aligned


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
        self.model = LUNA_MODEL
        # Planning drives every later shot, so it always gets light reasoning.
        self.reasoning_effort = "low"
        self.enable_thinking = True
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
    # Stage 0: Storyline and spoken script
    # ------------------------------------------------------------------
    async def _write_story(
        self,
        *,
        brief: str,
        duration: int,
        language: str,
        target_shots: int,
        minimum_scenes: int,
        min_words: int,
        max_words: int,
        requested_voice_id: str,
        optional_hint: str,
    ) -> dict[str, Any] | None:
        """Write and check the script on its own; None lets the creative director write it instead."""
        system_prompt, user_prompt = storytelling.story_prompt(
            brief, duration, language, target_shots, min_words, max_words, requested_voice_id, optional_hint,
        )
        try:
            data = await self._json_completion(stage="storyline", system_prompt=system_prompt, user_prompt=user_prompt, max_tokens=8192)
        except Exception as err:
            logger.warning("deepseek.story.storyline_failed", extra={"error": str(err)[:300]})
            return None
        story = storytelling.validate_story(data, target_shots, minimum_scenes, language, requested_voice_id)
        if story is None:
            logger.warning("deepseek.story.storyline_invalid")
            return None
        issues = storytelling.script_issues(story, target_shots, min_words, max_words, brief)
        if issues:
            system_prompt, user_prompt = storytelling.edit_prompt(brief, story, issues, language, min_words, max_words)
            try:
                edited = await self._json_completion(stage="script_edit", system_prompt=system_prompt, user_prompt=user_prompt, max_tokens=6144)
                story = storytelling.apply_edit(story, edited, language, target_shots, min_words, max_words, brief)
            except Exception as err:
                logger.warning("deepseek.story.script_edit_failed", extra={"error": str(err)[:300]})
        return story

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
        story: dict[str, Any] | None = None,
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
            "UNIVERSAL STORYTELLING & VISUAL CLARITY PRINCIPLES:\n"
            "0. ENGAGING FROM THE FIRST FRAME: The film must hold a scrolling viewer. The opening shot shows the most striking image of the topic already in motion. "
            "Every shot changes something visible: something grows, breaks, travels, transforms, collides, or is revealed. "
            "Build intensity toward the turn, make the payoff shot the biggest visual moment, and end on an image that answers the opening. "
            "Avoid static scenes where nothing happens while the narrator talks.\n"
            "1. FOLLOW THE USER'S INTENT: First decide what kind of film the topic asks for and set `content_mode`:\n"
            "   - `story`: fiction, fables, object or creature journeys, anecdotes. Tell a real story with a goal, a problem, and a resolution. Use a person or creature only when the story needs one. Do NOT turn it into a lecture.\n"
            "   - `human_behavior`: psychology, habits, emotions, relationships, self-improvement. Show the idea in an everyday situation. Use a person only when someone living it makes the idea clearer.\n"
            "   - `explainer`: science, technology, how things work. Explain the real mechanism clearly.\n"
            "   - `history`: history, biography, mystery, documentary. Stage the actual events, places, and people.\n"
            "   - `data`: finance, economics, statistics. Pair real numbers with the real-world things they describe.\n"
            "   - `motivation`: motivation, philosophy, quotes. Use evocative concrete scenes.\n"
            "   - `promo`: products, brands, announcements. Show the product in use and its benefit.\n"
            "   Stay faithful to the topic. Do not add unrelated side-stories or obscure metaphors.\n"
            "   Stage the place the story names. A stormy sea is water, waves, and rain, not a dry street. The subjects the narration names must be visible and drawn at a believable size beside any character.\n"
            "   STAGE A FULL FRAME: Scene beats are a place with a far plane, a midground, and a near edge. Name the ground or horizon, one landmark that belongs to this topic, and one supporting object the line needs. "
            "Data, map, diagram, table, list, and shape beats fill the frame with that information structure instead of extra scenery. "
            "The hero stays the focus and large. A lone subject on a blank color field looks empty. Wide shots show the place or the full structure. Close shots fill the frame with the subject. "
            "Do not decorate with icons, cards, or symbols the story does not need.\n"
            "2. ARC THAT FITS THE MODE: For `story`, use setup, inciting event, rising trouble, turning point, resolution. "
            "For `human_behavior`, use a relatable situation, the hidden cause, what happens inside the person, the consequence, and what to do. "
            "For `explainer` and `data`, use a surprising hook, the mechanism, the hidden proof, a contrast, and a takeaway. "
            "For other modes, choose the arc that serves the topic. Open with something concrete, never 'Welcome to...'.\n"
            "CHARACTERS ARE OPTIONAL: Use characters only when the story needs a person or creature. "
            "`story` and `human_behavior` may have none when an object, place, creature already named, list, or diagram carries the idea. "
            "Science, technology, space, nature, maps, data, diagrams, tables, lists, and shape films are usually stronger with no people at all: the subject itself acts. "
            "Never add a narrator figure, presenter, host, or mascot who stands beside the subject. `history` shows people only when they act in the events.\n"
            "3. CONCRETE VISUALS FOR EVERY BEAT: Each beat needs a `layout_type` and a `visual_proof` that names the specific "
            "subjects, places, and physical objects on screen, what they do, and what changes during the line.\n"
            "   - `story_scene`: characters acting in a place, like a film scene.\n"
            "   - `character_moment`: one or two characters reacting, deciding, or talking.\n"
            "   - `illustrated_scene`: a recognizable real-world scene or physical process without diagram widgets.\n"
            "   - `object_showcase`: one detailed physical object as the hero.\n"
            "   - `character_explainer`: a character beside or interacting with one explanatory object. Use it only when a person is part of the idea.\n"
            "   - `labeled_cutaway` / `zoom_reveal`: ONLY to show the inside or a magnified part of a physical thing.\n"
            "   - `cause_effect_flow`: ONLY for a literal multi-step process.\n"
            "   - `scale_comparison`: ONLY when the line compares real quantities.\n"
            "   - `split_contrast`: two concrete scenes side by side.\n"
            "   Prefer scene layouts. Use diagram layouts only when the spoken line truly needs them, and never in `story` mode. "
            "Turn abstract ideas into things a viewer can recognize: for a how-it-works topic, show the real mechanism happening at a readable size; "
            "for a human topic such as anxiety, a person lying awake with a racing clock can carry the idea. "
            "NEVER represent an idea with generic symbols such as check marks, crosses, equals signs, question marks, arrows, or empty circles, "
            "and never repeat the same icon across beats.\n"
            "   Keep on-screen text minimal (spoken captions already carry the narration). "
            "Set `show_title: true` ONLY on Beat 0 or a major chapter shift. Use `on_screen_labels` (0-2 short labels) "
            "ONLY for a real number or part name on a diagram beat; use `[]` on scene and character beats. "
            "NEVER use dry academic filler ('A QUALIFIER', 'OVERVIEW', 'INTRODUCTION'). Vary composition across beats.\n"
            "4. PURPOSEFUL MOTION: Animate the subjects themselves: characters act and react, objects move the way they physically would, "
            "and the key change lands on `trigger_word`, followed by a short rest.\n"
            "   CONNECTED SEQUENCE: The beats form ONE continuous visual story. Choose 1-3 recurring subjects or objects in `recurring_subjects` "
            "and keep following them. Each beat must grow out of the one before it: say in `follows_from` what carries over and why this happens next. "
            "Reuse the same names for the same people, places, and objects. Do not introduce an unrelated object or location just for variety.\n"
            "5. SPOKEN TTS PURITY: Write natural, energetic, conversational spoken lines (no stage directions, no bracket tags, no emojis). "
            f"Keep total spoken word count strictly between {min_words} and {max_words} words for a {duration}s film, "
            f"split into exactly {target_shots} tightly paced beats with exact verbatim `trigger_word` per beat.\n"
            "6. TOPIC-NATIVE COLOR & CONTRAST: Derive every palette color purely from the topic's natural world and mood, keeping clean 60-30-10 balance and strong foreground-background readability.\n"
            "7. MUSIC: Choose `music` for this topic from bright, calm, tense, playful, epic, mysterious, warm, sad, uplifting, lofi, retro, funky, cinematic, corporate, whimsical, or none. "
            "Set `music_shift` to a second mood only when the feeling clearly changes at the turn or payoff; otherwise null.\n\n"
            f"{voice_rule}\n{style_rule}{hint_block}\n"
            "Return STRICT JSON only with this exact schema:\n"
            "{\n"
            '  "title": "Short punchy title (<=65 chars)",\n'
            '  "music": "bright|calm|tense|playful|epic|mysterious|warm|sad|uplifting|lofi|retro|funky|cinematic|corporate|whimsical|none",\n'
            '  "music_shift": null,\n'
            '  "content_mode": "' + "|".join(CONTENT_MODES) + '",\n'
            '  "core_premise": "1-sentence summary of what this film shows",\n'
            '  "visual_metaphor": "The concrete visual progression of subjects and places from start to end",\n'
            '  "recurring_subjects": ["the main people, creatures, or objects the film keeps following"],\n'
            '  "visual_language": "exact id from the 14 available visual languages",\n'
            '  "room_theme": "cozy_living_room|night_bedroom|sunny_park (only if visual_language is cartoon_world, else null)",\n'
            '  "style_id": "one of the allowed style_ids",\n'
            '  "style_notes": "Concrete art direction for this topic: medium, line quality, lighting, color use",\n'
            '  "motion_personality": {\n'
            '    "tempo": "crisp|snappy|measured",\n'
            '    "easing_character": "surgical_spring|tactile_craft|elastic_comic",\n'
            '    "camera_feel": "camera behavior that fits this film",\n'
            '    "accent_budget": "clear change on each trigger_word; strongest accent on 1-2 peak beats"\n'
            "  },\n"
            '  "visual_direction": {\n'
            '    "visual_genre": "short topic-native visual genre label",\n'
            '    "lighting_mood": "lighting that fits this world and separates the subject",\n'
            '    "camera_style": "framing that fits this film",\n'
            '    "motion_feel": "how the subjects of this film move",\n'
            '    "palette": {\n'
            '      "bg": "#hex clean backdrop", "bg2": "#hex secondary backdrop",\n'
            '      "ink": "#hex foreground ink/contrast", "primary": "#hex vibrant main subject",\n'
            '      "accent": "#hex bright focal highlight (10% budget)", "secondary": "#hex contrasting accent",\n'
            '      "highlight": "#hex luminous key rim light", "shadow": "#hex crisp shadow"\n'
            "    },\n"
            '    "style_craft_blueprint": {\n'
            '      "color_strategy": "60-30-10 color coding (background vs primary subject vs key highlight)",\n'
            '      "lighting_strategy": "how light separates subjects from the background",\n'
            '      "edge_and_line": "edge and line treatment for this style",\n'
            '      "surface_and_texture": "surfaces and textures for this world",\n'
            '      "motion_cadence": "motion rhythm synced to narration + brief rest beat"\n'
            "    }\n"
            "  },\n"
            '  "narration_mode": "single_narrator|multi_voice",\n'
            '  "voice_cast": [{"speaker": "narrator or snake_case character id", "voice_id": "flux-...", "role": "narrator|character"}],\n'
            '  "beats": [\n'
            "    {\n"
            '      "index": 0,\n'
            '      "speaker": "narrator",\n'
            '      "voice_id": "flux-...",\n'
            '      "energy": "curious|punchy|dramatic|warm|tense",\n'
            '      "trigger_word": "verbatim word from text",\n'
            '      "layout_type": "' + LAYOUT_MENU + '",\n'
            '      "show_title": true,\n'
            '      "visual_proof": "Specific subjects, place, and physical objects on screen, what they do, and what changes during this line",\n'
            '      "follows_from": "what carries over from the previous beat and why this happens next",\n'
            '      "on_screen_labels": [],\n'
            '      "text": "Spoken line for this beat"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        topic = storytelling.film_topic(brief) or brief
        user_prompt = (
            f"TOPIC: {topic}\n"
            f"DURATION: {duration} seconds | ASPECT RATIO: {aspect_ratio} | LANGUAGE: {language}\n"
            f"TARGET BEATS / SHOTS: {target_shots} | SPOKEN WORD BUDGET: {min_words}-{max_words} words.\n"
            "Create an extraordinary, subtle, visually unforgettable animated short film direction and spoken script."
        )
        if topic != brief:
            user_prompt += f"\nFULL BRIEF:\n{brief}"
        if story is not None:
            system_prompt = system_prompt.replace(voice_rule, "") + (
                "\n\nAPPROVED SCRIPT: The storyline, content_mode, spoken lines, speakers and voices are already final. "
                "Copy each beat's `text`, `speaker`, `voice_id`, `energy` and `trigger_word` exactly and in the same order. "
                "Spend your effort on staging each line, building on its `shows` note."
            )
            user_prompt += f"\nAPPROVED SCRIPT:\n{_compact_json(story)}"
        data = await self._json_completion(
            stage="creative_direction",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=8192,
        )
        if story is not None:
            data = storytelling.lock_script(data, story)

        raw_beats = data.get("beats")
        if not isinstance(raw_beats, list) or len(raw_beats) < 3:
            raise RuntimeError("Creative director must return at least 3 spoken beats")

        content_mode = normalize_content_mode(data.get("content_mode"))
        default_voice = resolve_deepgram_voice_id(requested_voice_id, language)
        beats: list[dict[str, Any]] = []
        spoken_parts: list[str] = []
        cast_voices: dict[str, str] = {}
        for member in data.get("voice_cast") if isinstance(data.get("voice_cast"), list) else []:
            if isinstance(member, dict) and member.get("speaker") and member.get("voice_id"):
                cast_voices.setdefault(str(member["speaker"]).strip(), resolve_deepgram_voice_id(str(member["voice_id"]).strip(), language))
        for item in raw_beats[:12]:
            if not isinstance(item, dict):
                continue
            text = storytelling.speakable(str(item.get("text") or "").strip(), language)
            if not text:
                continue
            speaker = str(item.get("speaker") or "narrator").strip() or "narrator"
            raw_vid = str(item.get("voice_id") or "").strip()
            if is_ai_auto_voice:
                # One voice per speaker for the whole film.
                vid = cast_voices.setdefault(speaker, resolve_deepgram_voice_id(raw_vid or requested_voice_id, language))
            else:
                vid = default_voice
            energy = str(item.get("energy") or "curious").strip().lower()
            trigger_word = storytelling.pick_trigger(text, str(item.get("trigger_word") or "").strip())
            layout_type = normalize_layout_type(item.get("layout_type"), content_mode)
            visual_proof = str(item.get("visual_proof") or item.get("visual_hook") or "").strip()
            raw_labels = item.get("on_screen_labels")
            on_screen_labels = (
                [str(lbl).strip()[:32] for lbl in raw_labels[:4] if str(lbl).strip()]
                if isinstance(raw_labels, list)
                else []
            )
            if layout_type in {"story_scene", "character_moment"}:
                on_screen_labels = []
            beat_idx = len(beats)
            show_title = _as_bool(item.get("show_title")) if "show_title" in item else (beat_idx == 0)
            beats.append({
                "index": beat_idx,
                "speaker": speaker,
                "voice_id": vid,
                "energy": energy,
                "trigger_word": trigger_word,
                "layout_type": layout_type,
                "show_title": show_title,
                "visual_proof": visual_proof,
                "follows_from": str(item.get("follows_from") or "").strip()[:240],
                "on_screen_labels": on_screen_labels,
                "story_role": str(item.get("story_role") or ""),
                "text": text,
            })
            spoken_parts.append(text)

        if len(beats) < 3:
            raise RuntimeError("Creative director produced fewer than 3 non-empty spoken beats")

        style_id = str(data.get("style_id") or "cinematic-editorial").strip()
        if style_id not in STYLE_IDS:
            style_id = explicit_style if explicit_style in STYLE_IDS else "cinematic-editorial"
        if explicit_style and explicit_style in STYLE_IDS:
            style_id = explicit_style

        for beat, role in zip(beats, storytelling.arc_for(content_mode, len(beats)), strict=True):
            beat["story_role"] = beat["story_role"] or role
        dialogue_segments = storytelling.delivery(beats, duration)
        distinct_voices = {seg["voice_id"] for seg in dialogue_segments}
        narration_mode = "multi_voice" if len(distinct_voices) > 1 else "single_narrator"
        visual_language = normalize_visual_language(
            data.get("visual_language"),
            default=infer_visual_language_from_topic(brief),
        )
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

        if not explicit_style:
            mapped_style = LANGUAGE_TO_STYLE.get(visual_language)
            if mapped_style in STYLE_IDS:
                style_id = mapped_style

        return {
            "title": str(data.get("title") or brief[:65]).strip()[:76],
            "core_premise": str(data.get("core_premise") or brief[:220]).strip(),
            "content_mode": content_mode,
            "music": normalize_mood(data.get("music"), content_mode),
            "music_shift": normalize_shift(data.get("music_shift"), normalize_mood(data.get("music"), content_mode)),
            "visual_metaphor": str(data.get("visual_metaphor") or "").strip(),
            "recurring_subjects": [
                str(x).strip()[:120] for x in data.get("recurring_subjects")[:4] if isinstance(x, str) and x.strip()
            ] if isinstance(data.get("recurring_subjects"), list) else [],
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
            "dialogue_segments": dialogue_segments,
            "storyline": story["storyline"] if story else {},
            "story_characters": story["characters"] if story else [],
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
            "ANIMATION ARCHITECTURE:\n"
            "1. WORLD, CAST, AND PER-SHOT SUBJECTS:\n"
            "   - Design **1-3 `environments`** that are real places from this topic (a bedroom, a forest path, a lab, deep space). "
            "Stay in one place for consecutive shots unless the story moves somewhere else. "
            "Keep them slightly receded so foreground subjects read clearly, and give character scenes a visible floor or ground. "
            "Each full-location environment should describe a real far plane, a midground landmark, and a near framing edge from this topic (A gradient with no shapes is not a place). Use isolated hero framing, technical diagrams, cutaways, or split comparisons when clarity benefits — do not force decorative scenery where the subject needs clean focus.\n"
            "   - Design **0-3 `characters`** only when the film needs people or creatures. Zero is correct for explainers, maps, data, diagrams, tables, lists, and shape films, and for any story whose subject is already an object or place. "
            "Use `\"characters\": []` and let the subjects, props, and scene objects carry every shot. "
            "Never invent a presenter, host, or mascot. If a beat lists no character, that shot has no character. Reuse any character speaker id from the spoken beats as that character's `id`.\n"
            "   - Design **0-3 `props`** for physical objects that appear in two or more shots (a key, a phone, a planet, a machine). "
            "Each prop is drawn once and reused, so describe its exact shape, colors, and parts. "
            "`state_start` and `state_end` describe how it can change over the film (a closed box becomes open, a seed becomes a tree). "
            "List a prop in a scene's `props` whenever it is visible there, and set its `prop_states` progress from 0 (`state_start`) to 1 (`state_end`). "
            "Objects seen in only one shot go in that scene's `scene_objects` (0-3 items), never in `props`.\n"
            "   - Small in-frame accents are optional and usually absent. Add at most 1-2 tagged `scene_objects` (`popup:`, `chat:`, `notify:`, or `color:`) only when that shot's spoken line is actually a message, chat, alert, or highlighted phrase.\n"
            f"{planner_rig_guide(creative['visual_language'])}"
            "2. MUTE-TEST VISUAL PROOF PER SHOT:\n"
            "   - Keep each beat's `layout_type` unless a better fit is obvious. `visual_proof` and `visual_description` must name the specific "
            "subjects, their physical appearance, where they are, and what they do.\n"
            "   - FULL FRAME: For scene shots, `visual_description` must say what occupies the far plane, what sits behind or beside the hero, and what frames the near edge. "
            "For a table, list, chart, map, diagram, or shape shot, fill the frame with that structure and its labels instead of extra scenery. "
            "Keep `start_state` to who is where and the condition of each object on the first frame. "
            "The hero is large and highest in contrast. Detail lives at the edges. The center stays readable. Do not stage one small object in the middle of an empty field. "
            "A `close_up`, `extreme_closeup`, or `macro` fills the frame with the subject; do not pull back to show the whole place.\n"
            "   - ENGAGEMENT: The opening shot starts on the most striking, relevant image. Every shot must produce a meaningful visual development — physical action, a reveal, progressive disclosure, a comparison, a reaction, or a purposeful hold. Never invent motion simply to make a shot feel animated. "
            "Vary `shot_scale` so the film does not sit at one distance, and make the payoff shot the largest, closest, or most dramatic moment.\n"
            "   - Describe real objects with their authentic silhouette, proportions, materials, and moving parts. "
            "NEVER fall back on generic symbols (check marks, crosses, equals signs, question marks, floating arrows, empty circles) or clipart icons.\n"
            "   - Vary framing and action across shots while keeping the same subjects. Do not switch a story or character scene into a diagram layout just for variety.\n"
            "   - When characters are on screen, they are the focus. Keep other elements beside or behind them and never cover their faces or bodies.\n"
            "   - Coordinates are normalized `0.0..1.0` (`x: 0.18..0.82`, `y: 0.22.." + safe_caption_y + "` for objects and faces). "
            "For characters, anchors mark the feet on the ground (`y: 0.76..0.82`). "
            "On `9:16` portrait frames, arrange 2+ objects vertically or diagonally across `y: 0.26..0.70` so they stay large and do not overlap.\n"
            "   - UNIVERSAL VISUAL COMPOSITION (use the full frame by meaning, not decorative clutter):\n"
            "     • First identify the *information relationship* in the line, then choose the best abstract spatial structure — circular (cycle, orbit, clock, gauge), linear (timeline, route, progression), grid (calendar, table, matrix), radial (network, hub), layered (cross-section, hierarchy), connected nodes (cause/effect, workflow), enclosed (boundary, cell, system), comparative (before/after, two states), repeating (growth, scale, quantities), spatial map (geography, journey), measurement (distance, dimensions), or magnified region (hidden detail/mechanism).\n"
            "     • Combine a strong spatial anchor with relevant information surfaces and explanatory overlays (labels, callout leaders, brackets, highlights) so the whole vertical frame teaches cleanly while keeping negative space intentional for focus.\n"
            "     • Record the chosen structure and any table, list, chart, or shape in that scene's `visual_description`, `scene_objects`, and `props` so the compiler can draw and animate them. Do not add a person to present the structure.\n"
            "     • Prefer continuous visual transformation where an existing structure evolves, highlights, or zooms into the next idea rather than switching to unrelated slides.\n"
            "     • Always animate the chosen structure across the shot (never a static diagram): progressively build/draw it on (ease-out), drive its meaningful motion synced to `trigger_word` (orbit/rotate for circular, flow/connect for nodes, fill/grow for bars/grids, slide/reveal for timelines & cutaways, focus-highlight for callouts), and settle with gentle living motion (breathing, shimmer, or slow drift).\n"
            "3. 3-STEP TIMING (fractions of the shot):\n"
            "     • `setup` (0.00-0.22): The main subject is visible immediately.\n"
            "     • `action` (0.22-0.72, synced to `trigger_word`): The subject changes in a way that matches the line: a character reacts or moves, an object transforms, or a diagram reveals its data.\n"
            "     • `settle` (0.72-1.00): Hold the result with subtle living motion.\n"
            "4. FRAMING: Vary `shot_scale` (`wide`, `medium`, `close_up`, `extreme_closeup`, `cutaway`, `macro`, `aerial`) and `transition_out` (`zoom_through`, `match_glide`, `whip_pan`, `cut`). "
            "Use `wide`, `medium`, `close_up`, or `extreme_closeup` for character shots. Reserve heavy `slamIn` + `shockwave` for 1-2 peak beats.\n"
            "5. SEQUENCE CONTINUITY (each shot is animated separately, so write the hand-off explicitly):\n"
            "   - `sequence_link` says how this shot joins the previous one: `open` (first shot), `continue` (same moment, same framing), "
            "`new_angle` (same moment, different framing), `new_place`, `time_jump`, or `insert` (a brief supporting view).\n"
            "   - `start_state` and `end_state` describe exactly what is on screen at the first and last frame: who is where, doing what, and the condition of each object.\n"
            "   - For `continue` and `new_angle`, `start_state` repeats the previous `end_state`, characters begin in their previous ending pose, "
            "and props begin at their previous ending progress. Use `cut` or `match_glide` between these shots.\n"
            "   - `entry_anchors` and `exit_anchors` place each character and prop id at the start and end of the shot. "
            "A returning subject enters where it exited. Keep characters on the same side of the frame across cuts.\n"
            "   - Follow each beat's `story_role`: `hook` opens on a striking image, `turn` is the sharpest change and a close reaction, "
            "`payoff` resolves the action, and `ending` settles and can echo the opening image.\n"
            "   - `visual_change` is the shot's meaningful visual development caused by the spoken line (action, reveal, progressive highlight, comparison, or purposeful hold), large enough to read on a phone. "
            "Give each character a new ending pose or expression when they react. `motion_fx` lists only effects that action needs.\n\n"
            "Return STRICT JSON only with this exact schema:\n"
            "{\n"
            '  "visual_bible": {\n'
            '    "environments": [\n'
            '      {"id": "snake_id", "name": "...", "design": "specific place from this topic", "background": "far plane with a real shape, sky, wall, or horizon", "midground": "landmarks the subject stands among", "foreground": "near edge that frames the shot without covering the subject", "atmosphere": "light and mood", "spatial_layout": "where the ground is and where subjects stand"}\n'
            "    ],\n"
            '    "props": [\n'
            '      {"id": "snake_id", "name": "...", "design": "exact shape, colors, and parts", "material": "...", "size": "handheld|small|medium|large", "moving_parts": ["lid"], "state_start": "appearance at progress 0", "state_end": "appearance at progress 1"}\n'
            '    ],\n'
            '    "characters": [\n'
            '      {"id": "snake_id", "name": "...", "kind": "human|pet|custom", "design": "who they are and how they look",\n'
            '       "rig": {"faceStyle": "...", "skin": "#hex", "hair": "#hex", "hairStyle": "...", "iris": "#hex", "outfit": "...", "shirt": "#hex", "accent": "#hex", "pants": "#hex", "shoe": "#hex", "build": 1.0, "height": 1.0,\n'
            '               "dna": {"headWidth": null, "headHeight": null, "jawWidth": null, "cheekFullness": null, "chinRoundness": null, "eyeShape": "...", "eyeSpacing": null, "noseShape": "...", "browWeight": null, "wrinkles": null, "mustache": "...", "beard": "...", "glasses": "...", "hat": "...", "hatColor": "#hex"}}}\n'
            "    ],\n"
            '    "mechanisms": []\n'
            "  },\n"
            '  "scenes": [\n'
            "    {\n"
            '      "index": 0,\n'
            '      "purpose": "2-4 word shot title",\n'
            '      "narration_beat": "exact spoken text from beat 0",\n'
            '      "trigger_word": "exact trigger word from beat 0",\n'
            '      "layout_type": "' + LAYOUT_MENU + '",\n'
            '      "visual_proof": "Specific subjects and physical objects on screen and what happens, readable with audio muted",\n'
            '      "on_screen_labels": [],\n'
            '      "shot_scale": "wide|medium|close_up|extreme_closeup|cutaway|aerial|macro",\n'
            '      "environment": "environment_id",\n'
            '      "characters": ["character_id"],\n'
            '      "character_acting": {"character_id": {"start": {"pose": "idle", "expr": "neutral"}, "end": {"pose": "point", "expr": "happy"}, "facing": "right", "holds": ""}},\n'
            '      "props": ["prop_id"],\n'
            '      "prop_states": {"prop_id": {"start": 0.0, "end": 0.5, "note": "what the prop does"}},\n'
            '      "scene_objects": ["one-off object seen only in this shot, with its look"],\n'
            '      "sequence_link": "open|continue|new_angle|new_place|time_jump|insert",\n'
            '      "start_state": "exactly what is on screen at the first frame",\n'
            '      "end_state": "exactly what is on screen at the last frame",\n'
            '      "visual_description": "composition, appearance of each subject, and where each one is placed",\n'
            '      "visual_change": "the exact change that happens on trigger_word",\n'
            '      "beats_timeline": {\n'
            '        "setup": "0.00-0.22: ...",\n'
            '        "action": "0.22-0.72 (on trigger_word): ...",\n'
            '        "settle": "0.72-1.00 (rest beat): ..."\n'
            "      },\n"
            '      "motion_fx": ["glide"],\n'
            '      "is_peak_accent": false,\n'
            '      "camera_motion": "camera move that fits this shot",\n'
            '      "entry_anchors": {"character_or_prop_id": {"x": 0.4, "y": 0.5, "scale": 1.0, "rot": 0.0}},\n'
            '      "exit_anchors": {"character_or_prop_id": {"x": 0.6, "y": 0.5, "scale": 1.0, "rot": 0.0}},\n'
            '      "transition_out": "zoom_through|match_glide|whip_pan|cut"\n'
            "    }\n"
            "  ]\n"
            "}"
        )

        lang_line = f"VISUAL LANGUAGE: {creative['visual_language']}"
        if creative.get("room_theme"):
            lang_line += f" | CARTOON ROOM: {creative['room_theme']}"

        topic = storytelling.film_topic(brief) or brief
        user_prompt = (
            f"TOPIC: {topic}\n"
            f"DURATION: {duration}s ({total_frames} frames @ 30 FPS) | ASPECT: {aspect_ratio} | SHOTS: {n_shots}\n"
            f"TITLE: {creative['title']}\n"
            f"CONTENT MODE: {creative.get('content_mode', 'explainer')}\n"
            f"CORE PREMISE: {creative['core_premise']}\n"
            f"STORYLINE: {_compact_json(creative.get('storyline') or {})}\n"
            f"STORY CHARACTERS (reuse these ids): {_compact_json(creative.get('story_characters') or [])}\n"
            f"EVOLVING VISUAL METAPHOR: {creative['visual_metaphor']}\n"
            f"RECURRING SUBJECTS: {_compact_json(creative.get('recurring_subjects') or [])}\n"
            f"{lang_line}\n"
            f"STYLE: {creative['style_id']} — {creative['style_notes']}\n"
            f"MOTION PERSONALITY: {_compact_json(creative['motion_personality'])}\n"
            f"VISUAL DIRECTION: {_compact_json(creative['visual_direction'])}\n"
            f"SPOKEN BEATS ({n_shots} shots — output EXACTLY {n_shots} scenes matching indices 0..{n_shots - 1}):\n"
            f"{_compact_json(beats)}"
        )
        if topic != brief:
            user_prompt += f"\nFULL BRIEF:\n{brief}"
        user_prompt += (
            "\nEach scene must show the subject of its spoken beat at a readable size. "
            "Do not return a landscape, backdrop, or decorative animation with the subject missing."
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
            "props": [p for p in raw_bible.get("props") if isinstance(p, dict)][:6] if isinstance(raw_bible.get("props"), list) else [],
            "environments": raw_bible.get("environments") if isinstance(raw_bible.get("environments"), list) else [],
            "mechanisms": raw_bible.get("mechanisms") if isinstance(raw_bible.get("mechanisms"), list) else [],
        })
        bible["visual_metaphor"] = creative["visual_metaphor"]
        bible["motion_personality"] = creative["motion_personality"]
        content_mode = normalize_content_mode(creative.get("content_mode"))
        bible["content_mode"] = content_mode
        bible["visual_language"] = creative["visual_language"]
        film_seed = uuid.uuid4().hex[:12]
        for character in bible["characters"]:
            character["kind"] = character_kind(character)
            character["face_seed"] = film_seed
        char_ids = {c["id"] for c in bible["characters"]}

        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 3:
            raise RuntimeError("Animation blueprint must return at least 3 shots")

        # Lock one scene to each spoken beat so visuals never drift from the narration.
        raw_scenes = _align_scenes_to_beats(raw_scenes, beats)
        scenes: list[dict[str, Any]] = []
        for idx, raw in enumerate(raw_scenes):
            beat = beats[idx]
            scene = dict(raw)
            scene["index"] = len(scenes)
            scene["narration_beat"] = str(beat.get("text") or scene.get("narration_beat") or "").strip()
            trigger_word = str(scene.get("trigger_word") or "").strip()
            if not trigger_word or trigger_word.lower() not in scene["narration_beat"].lower():
                trigger_word = str(beat.get("trigger_word") or trigger_word).strip()
            scene["trigger_word"] = trigger_word
            scene["props"] = [p for p in scene.get("props") or [] if isinstance(p, str)] if isinstance(scene.get("props"), list) else []
            if not scene.get("continuity_note") and beat.get("follows_from"):
                scene["continuity_note"] = beat["follows_from"]
            scene_chars = [c for c in (scene.get("characters") or []) if isinstance(c, str) and c in char_ids] if isinstance(scene.get("characters"), list) else []
            speaker = str(beat.get("speaker") or "").strip()
            if speaker in char_ids and speaker not in scene_chars:
                scene_chars.append(speaker)
            scene["characters"] = scene_chars
            scene["layout_type"] = normalize_layout_type(
                scene.get("layout_type") or beat.get("layout_type"), content_mode, bool(scene_chars),
            )
            scene["character_acting"] = normalize_acting(scene.get("character_acting"), scene_chars)
            scene["show_title"] = _as_bool(scene["show_title"]) if "show_title" in scene else bool(beat.get("show_title", len(scenes) == 0))
            scene["visual_proof"] = str(
                scene.get("visual_proof")
                or beat.get("visual_proof")
                or scene.get("visual_description")
                or beat.get("text")
                or ""
            ).strip()
            if not str(scene.get("visual_description") or "").strip():
                scene["visual_description"] = scene["visual_proof"]
            raw_sc_labels = scene.get("on_screen_labels") if isinstance(scene.get("on_screen_labels"), list) else beat.get("on_screen_labels")
            if scene["layout_type"] in {"story_scene", "character_moment"}:
                raw_sc_labels = []
            scene["on_screen_labels"] = (
                [str(lbl).strip()[:32] for lbl in raw_sc_labels[:4] if str(lbl).strip()]
                if isinstance(raw_sc_labels, list)
                else []
            )
            scene["speaking_character"] = str(beat.get("speaker") or "").strip()
            scene["energy"] = str(beat.get("energy") or "curious").strip()
            scene["entry_anchors"] = _clean_anchor_map(scene.get("entry_anchors"))
            scene["exit_anchors"] = _clean_anchor_map(scene.get("exit_anchors"))
            if not isinstance(scene.get("motion_fx"), list):
                scene["motion_fx"] = []
            scene["motion_fx"] = [str(fx).strip()[:40] for fx in scene["motion_fx"][:6] if str(fx).strip()]
            scene["is_peak_accent"] = _as_bool(scene.get("is_peak_accent", False))
            scene["story_role"] = str(beat.get("story_role") or scene.get("story_role") or "")
            scenes.append(scene)

        # Enforce Accent Budget: at most 2 peak high-impact accents in the whole film
        peak_indices = [i for i, s in enumerate(scenes) if s.get("is_peak_accent")]
        for extra_idx in peak_indices[2:]:
            scenes[extra_idx]["is_peak_accent"] = False

        link_scene_sequence(scenes, bible)
        # Keep the original inheritance for shots that are not continuous.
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
        renderer_style = requested_renderer_style(project.get("visual_style", "AI Auto"))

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

        requested_voice_id = str(project.get("voice_id") or "ai_auto")
        story = await self._write_story(
            brief=brief,
            duration=duration,
            language=language,
            target_shots=target_shots,
            minimum_scenes=minimum_scenes,
            min_words=min_words,
            max_words=max_words,
            requested_voice_id=requested_voice_id,
            optional_hint=optional_hint,
        )
        await _report(8)

        # Stage 1: Unified Creative Director, Visual Metaphor & Spoken Script
        creative = await self._plan_creative_direction(
            brief=brief,
            duration=duration,
            language=language,
            aspect_ratio=aspect_ratio,
            target_shots=target_shots,
            min_words=min_words,
            max_words=max_words,
            requested_voice_id=requested_voice_id,
            explicit_style=explicit_style,
            optional_hint=optional_hint,
            story=story,
        )
        apply_format_language_lock(
            creative,
            format_profile=format_profile,
            visual_style=project.get("visual_style"),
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

        locked_language = locked_visual_language_for_format(format_profile=format_profile)
        if locked_language and not renderer_style:
            bible["visual_language"] = locked_language
            bible["style_id"] = creative["style_id"]
            bible = apply_visual_direction(bible, None)
        else:
            bible = apply_visual_direction(bible, explicit_style)
        bible["visual_direction"] = validate_visual_direction(bible.get("visual_direction"), bible["style_id"])
        bible["video_format"] = format_profile["id"]
        bible["video_format_name"] = format_profile["name"]
        bible["caption_style"] = caption_style
        if locked_language:
            bible["visual_language"] = locked_language
            if bible.get("secondary_visual_language") and bible.get("secondary_visual_language") != locked_language:
                bible["secondary_visual_language"] = None

        art_direction = build_art_direction(
            bible["style_id"],
            requested_style=renderer_style or (creative["style_id"] if locked_language else explicit_style),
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
                scene["environment"] = bible["environments"][0]["id"] if bible["environments"] else ""
            scene["mechanism_actions"] = [
                action for action in scene.get("mechanism_actions", [])
                if action.get("mechanism_id") in mechanism_ids
                and action.get("pattern_id") in patterns_by_mechanism.get(action["mechanism_id"], set())
            ]

        return {
            "planner_version": "unified-visual-language-director-v3",
            "storyline": creative.get("storyline") or {},
            "title": creative["title"],
            "core_premise": creative["core_premise"],
            "content_mode": creative.get("content_mode", "explainer"),
            "music": creative.get("music"),
            "music_shift": creative.get("music_shift"),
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
