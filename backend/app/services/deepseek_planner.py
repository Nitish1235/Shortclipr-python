"""DeepSeek 5-stage universal story, storyteller narration, art-direction, visual-bible and shot planner."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable

from openai import AsyncOpenAI

from ..core.config import Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import apply_visual_direction, extract_caption_style, resolve_visual_style
from .video_formats import apply_format_prompt_override, resolve_video_format

logger = logging.getLogger(__name__)


class DeepSeekStoryPlanner:
    """Runs 5 focused, universal LLM stages to build a rich, cohesive 30 FPS film plan.

    Stages:
      1. Story Blueprint (arc, progression, visual beats — zero filler)
      2. Storyteller Narration (pure single-narrator TTS, zero dialogue)  ┐ run in parallel
      3. Art Direction (topic-native palette, lighting, craft blueprint)  ┘
      4. Visual Bible (rich layered worlds, non-empty multi-part subjects, key-pose figures)
      5. Shot List (3-layer motion staging: environment_motion, camera_motion, subject_pose + micro_motion)
    """

    def __init__(self, settings: Settings):
        self.model = settings.DEEPSEEK_STORY_MODEL
        self.enable_thinking = getattr(settings, "DEEPSEEK_ENABLE_THINKING", True)
        self.reasoning_effort = getattr(settings, "DEEPSEEK_PLANNING_REASONING_EFFORT", "high") or "high"
        self.max_output_tokens = settings.DEEPSEEK_PLAN_MAX_OUTPUT_TOKENS
        self.client = (
            AsyncOpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url="https://api.deepseek.com",
                timeout=240.0,
                max_retries=0,
            )
            if settings.DEEPSEEK_API_KEY else None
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
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": min(self.max_output_tokens, max_tokens),
        }
        if self.enable_thinking:
            kwargs["reasoning_effort"] = self.reasoning_effort
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
        else:
            kwargs["reasoning_effort"] = "none"
            kwargs["extra_body"] = {"thinking": {"type": "disabled"}}

        response = await self.client.chat.completions.create(**kwargs)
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
                "model": self.model,
                "thinking_enabled": self.enable_thinking,
                "reasoning_effort": self.reasoning_effort if self.enable_thinking else "none",
                "finish_reason": getattr(choice, "finish_reason", None),
                **usage_info,
            },
        )
        if not raw:
            finish_reason = getattr(choice, "finish_reason", None)
            raise RuntimeError(
                f"DeepSeek returned empty JSON for stage '{stage}' "
                f"(finish_reason={finish_reason}, usage={usage_info}, response_id={getattr(response, 'id', None)})"
            )
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"DeepSeek returned invalid JSON for stage '{stage}' "
                f"(finish_reason={getattr(choice, 'finish_reason', None)}, content_chars={len(raw)}, usage={usage_info})"
            ) from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"DeepSeek stage '{stage}' must return a JSON object")
        return parsed

    # ------------------------------------------------------------------
    # Stage 1: Story Blueprint (Pure Logic, Narrative Arc & Substance)
    # ------------------------------------------------------------------
    async def _plan_story(
        self,
        *,
        brief: str,
        duration: int,
        aspect_ratio: str,
        language: str,
        target_shots: int,
        format_name: str,
        custom_story_block: str,
    ) -> dict[str, Any]:
        system_prompt = (
            "You are a world-class short-form documentary and fable writer (like Kurzgesagt, Veritasium, and TED-Ed). "
            "Your ONLY job is to turn any user topic into a clear, gripping, logically connected story outline that "
            "a real person actually wants to listen to from start to finish. "
            "Focus 100% on real substance, clear cause-and-effect, and emotional or intellectual payoff — "
            "NEVER write vague poetic fluff or disconnected visual captions. Return strict JSON only."
        )
        user_prompt = f"""
TOPIC & CONSTRAINTS:
{json.dumps({
    "brief": brief,
    "duration_seconds": duration,
    "language": language,
    "target_beats": target_shots,
}, ensure_ascii=False, indent=2)}
{custom_story_block}
STORYTELLING & COHERENCE LAWS (UNIVERSAL FOR ALL TOPICS):
1. Real Narrative Logic ("Therefore / But / Because"):
   - Every beat MUST logically follow from the previous beat. Never jump randomly between unrelated points.
   - Structure a complete arc across the {target_shots} beats:
     * Beat 0 (Hook): A sharp, relatable, or surprising truth/situation that immediately makes the listener curious.
     * Middle Beats (Progression / How or Why): Concrete, accurate steps, cause-and-effect, conflict, or explanation — with real specifics (not vague generalities).
     * Final Beat (Payoff): A clear, memorable conclusion, insight, or resolution that directly answers Beat 0.
2. Make It Genuinely Interesting & Accurate:
   - If the topic is a **how-it-works / science / fact** topic: explain the *actual* real-world mechanism clearly in plain terms (what goes in, what happens inside, why it matters).
   - If the topic is a **story / fable / life lesson**: give it a real human situation, a clear turning point, and an earned takeaway — never generic clichés.
3. Visualizable Substance (Without Turning the Story Into Image Captions):
   - Give each beat a concrete `visual_focus` (a real place, object, cross-section, or visual metaphor) so the visual team can later build rich worlds and interiors around the story — while keeping `story_point` 100% focused on what the listener learns or feels.

OUTPUT JSON SCHEMA (raw JSON only):
{{
  "title": "short, clear, compelling title (<= 60 chars)",
  "core_premise": "one plain-English sentence stating the core insight or story arc",
  "visual_thread": "one cohesive visual world or macro-to-detail journey connecting Beat 0 to the final beat",
  "entity_ids": {{
    "environments": [{{"id": "env_main", "name": "Main Environment Name"}}],
    "props": [{{"id": "prop_hero", "name": "Hero Subject / Object Name"}}],
    "characters": []
  }},
  "beats": [
    {{
      "index": 0,
      "narrative_role": "hook | setup | mechanism | turning_point | escalation | payoff",
      "story_point": "the concrete fact, event, or logical step the narrator communicates here (must connect directly to previous beat)",
      "visual_focus": "concrete scene, object, or internal process that supports this beat"
    }}
  ]
}}
Return exactly {target_shots} beats indexed 0 to {target_shots - 1}. Include `characters` in `entity_ids` ONLY if living people/creatures belong in the story.
""".strip()

        data = await self._json_completion(
            stage="story",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=16384,
        )
        title = str(data.get("title") or "").strip()
        beats = data.get("beats")
        if not title:
            raise RuntimeError("Story stage is missing a valid title")
        if not isinstance(beats, list) or len(beats) < 3:
            raise RuntimeError("Story stage must return at least 3 beats")
        raw_entities = data.get("entity_ids") if isinstance(data.get("entity_ids"), dict) else {}
        entity_ids = {
            key: [item for item in raw_entities.get(key, []) if isinstance(item, dict) and item.get("id")]
            for key in ("environments", "props", "characters")
        }
        return {
            "title": title[:76],
            "core_premise": str(data.get("core_premise") or "").strip(),
            "visual_thread": str(data.get("visual_thread") or "").strip(),
            "entity_ids": entity_ids,
            "beats": [b for b in beats[:12] if isinstance(b, dict)],
        }

    # ------------------------------------------------------------------
    # Stage 2: Pure Storyteller Narration (Listenable Spoken Script)
    # ------------------------------------------------------------------
    async def _plan_narration(
        self,
        *,
        story: dict[str, Any],
        duration: int,
        language: str,
        min_words: int,
        max_words: int,
        custom_story_block: str,
    ) -> dict[str, Any]:
        beat_count = len(story["beats"])
        system_prompt = (
            "You are a top-tier voiceover scriptwriter who writes natural, gripping, deeply listenable spoken scripts "
            "for short videos (in the clear, engaging spoken style of Veritasium, Kurzgesagt, Vox, and master storytellers). "
            "Your scripts sound like a smart human speaking out loud — NEVER like AI poetry, NEVER like image descriptions, "
            "and NEVER like character dialogue. Return strict JSON only."
        )
        user_prompt = f"""
STORY OUTLINE:
{json.dumps(story, ensure_ascii=False, indent=2)}

SPOKEN TTS CONSTRAINTS:
- Language: {language}
- Video Duration: {duration} seconds
- Total word count of `full_narration`: strictly between {min_words} and {max_words} words (~2.5 words/sec).
- Number of segments (`narration_beats`): exactly {beat_count} (indexed 0 to {beat_count - 1}).
{custom_story_block}
HOW TO WRITE A GREAT, LISTENABLE SPOKEN SCRIPT:
1. Write ONE Continuous Story FIRST, Then Split It:
   - Write `full_narration` as ONE smooth, natural spoken monologue from start to finish where every sentence flows effortlessly into the next using real conversational connectors ("because", "but", "until", "so", "and that's why").
   - Then split that exact `full_narration` cleanly at natural sentence boundaries into {beat_count} `narration_beats` matching Beats 0..{beat_count - 1} (so joining `narration_beats` equals `full_narration`).
2. Sound Like a Real Human — Ban AI Slop & Image Captions:
   - NEVER describe pictures or camera shots ("Golden light sweeps across...", "Beneath the outer wall, crimson streams glow..."). Tell the **story or explanation** itself!
   - Use plain, vivid, everyday spoken words (8th-grade clarity). Short and medium sentences mixed naturally so TTS rhythm feels alive and easy to listen to.
   - Ban cliché AI openers ("Did you know...", "In today's world...", "Have you ever wondered...", "Imagine if...", "Let's dive in").
   - Ban melodramatic AI buzzwords ("tapestry", "symphony", "silent dance", "whispered", "crimson", "unveils", "testament").
3. Pure Storyteller Voice ONLY (No Dialogue Scripts):
   - Single narrator voice throughout.
   - STRICTLY FORBIDDEN: quotation marks ("..."), character-to-character dialogue, or back-and-forth "he said / she replied" lines. Tell what happened in warm, clear storyteller voice instead.
4. Make Every Second Make Sense:
   - Read the entire `full_narration` back silently in your thinking step. Ask: *"If I heard ONLY this audio with my eyes closed, would it make 100% sense, keep me hooked, and leave me satisfied?"* If any sentence feels confusing, disconnected, or robotic, rewrite it until it flows naturally.

OUTPUT JSON SCHEMA (raw JSON only):
{{
  "full_narration": "one smooth, natural, complete spoken script totaling {min_words}-{max_words} words",
  "narration_beats": [
    {{
      "index": 0,
      "narration_beat": "exact contiguous slice of full_narration for beat 0"
    }}
  ]
}}
""".strip()

        data = await self._json_completion(
            stage="narration",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=16384,
        )
        raw_beats = data.get("narration_beats")
        beat_texts: list[str] = []
        if isinstance(raw_beats, list):
            for item in raw_beats[:beat_count]:
                if isinstance(item, dict):
                    beat_texts.append(str(item.get("narration_beat") or "").strip())
                elif isinstance(item, str):
                    beat_texts.append(item.strip())
        while len(beat_texts) < beat_count:
            idx = len(beat_texts)
            beat_texts.append(str(story["beats"][idx].get("story_point") or "").strip())

        joined = " ".join(t for t in beat_texts if t).strip()
        full_narration = joined if len(joined) >= 12 else str(data.get("full_narration") or "").strip()
        if len(full_narration) < 12:
            raise RuntimeError("Narration stage did not produce usable narration")
        return {
            "narration_beats": beat_texts,
            "narration": full_narration,
        }

    # ------------------------------------------------------------------
    # Stage 3: Art Direction & Style Craft
    # ------------------------------------------------------------------
    async def _plan_art_direction(
        self,
        *,
        brief: str,
        story: dict[str, Any],
        format_profile: dict[str, Any],
        requested_style: str,
    ) -> dict[str, Any]:
        system_prompt = (
            "You are ShortClipr's Lead Art Director for a pure 2D Canvas animation studio. "
            "Your job is ONLY to invent a cohesive, topic-native color palette, lighting atmosphere, "
            "and procedural Canvas 2D rendering blueprint tailored to this exact story and craft medium. "
            "Return strict JSON only."
        )
        user_prompt = f"""
STORY & CRAFT MEDIUM:
{json.dumps({
    "brief": brief,
    "title": story["title"],
    "core_premise": story["core_premise"],
    "visual_thread": story["visual_thread"],
    "visual_style_name": format_profile["name"],
    "craft_medium_seed": format_profile["aesthetic_direction"],
    "style_id": requested_style,
}, ensure_ascii=False, indent=2)}

UNIVERSAL ART DIRECTION LAWS:
1. 100% Topic-Native World & Palette (NEVER Force Dark or Light):
   - Derive colors and lighting directly from the topic's true world (e.g., sunlit golden fields, crisp mountain daylight, warm organic vascular warmth, deep ocean teal, parchment ink, or neon dusk).
   - Design a disciplined 60-30-10 palette:
     * `bg` / `bg2` (60%): harmonious atmospheric backdrop with depth gradient
     * `secondary` / `primary` (30%): grounded midground stage, architecture, landscape, or primary subject mass
     * `accent` (10%): high-contrast focal pop for the active element or key transformation
     * `ink`, `highlight`, `shadow`: crisp contours, rim light / specular highlights, and grounded cast shadows
2. Depth, Materiality & Zero Flatness:
   - Specify how foreground, midground, and background separate via value, atmospheric haze, directional light shafts, and surface texture so no frame looks flat or empty.
3. Canvas 2D Craft Blueprint:
   - Describe concrete, fast Canvas 2D techniques for `{format_profile["name"]}`: how edges/contours, layered fills/textures, internal shading, lighting, and natural motion cadence should be rendered.

OUTPUT JSON SCHEMA (raw JSON only):
{{
  "style_id": "{requested_style}",
  "style_notes": "concise art direction & emotional atmosphere invented for this film",
  "visual_direction": {{
    "visual_genre": "short descriptor combining this topic + {format_profile["name"]}",
    "palette": {{
      "bg": "#hex",
      "bg2": "#hex",
      "ink": "#hex",
      "primary": "#hex",
      "accent": "#hex",
      "secondary": "#hex",
      "highlight": "#hex",
      "shadow": "#hex"
    }},
    "lighting_mood": "topic-authentic lighting mood and key-light direction",
    "camera_style": "calm, motivated cinema camera grammar for this film",
    "motion_feel": "natural, weighted motion cadence matching {format_profile["name"]}",
    "style_craft_blueprint": {{
      "edge_and_line": "how contours, strokes, or cut edges are drawn",
      "surface_and_texture": "Canvas 2D layered shading, interior fills, grain, wash, or hatching craft",
      "lighting_strategy": "key light direction, rim highlights, cast shadows, and atmospheric depth",
      "color_strategy": "60-30-10 color balance & figure-ground luminance separation",
      "motion_cadence": "timing feel (smooth natural wind/fluid curves, weighted eases, calm parallax)"
    }}
  }}
}}
""".strip()

        data = await self._json_completion(
            stage="art_direction",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=16384,
        )
        raw_style_id = data.get("style_id")
        resolved_style_id = (
            requested_style
            if requested_style in STYLE_IDS
            else (raw_style_id if raw_style_id in STYLE_IDS else "cinematic-editorial")
        )
        vd = validate_visual_direction(data.get("visual_direction"), resolved_style_id)
        style_notes = str(data.get("style_notes") or "").strip()[:1000]
        return {
            "style_id": resolved_style_id,
            "style_notes": style_notes,
            "visual_direction": vd,
        }

    # ------------------------------------------------------------------
    # Stage 4: Deep Visual Bible (Worlds, Detailed Subjects, Key-Pose Figures)
    # ------------------------------------------------------------------
    async def _plan_visual_bible(
        self,
        *,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
    ) -> dict[str, Any]:
        system_prompt = (
            "You are ShortClipr's Visual Bible & Production Designer for a pure 2D Canvas animation studio. "
            "Your job is ONLY to design rich, cohesive environments and deeply structured multi-part visual assets "
            "so the animation coder NEVER draws empty outlines, bare shapes, or flat voids. Return strict JSON only."
        )
        user_prompt = f"""
STORY BLUEPRINT:
{json.dumps(story, ensure_ascii=False, indent=2)}

LOCKED SPOKEN NARRATION BEATS:
{json.dumps(narration_beats, ensure_ascii=False, indent=2)}

ART DIRECTION & PALETTE:
{json.dumps(art_dir, ensure_ascii=False, indent=2)}

UNIVERSAL VISUAL BIBLE LAWS (APPLY TO EVERY TOPIC):
1. World-First Multi-Plane Environments (ZERO Empty Voids):
   - Every environment MUST specify rich, full-bleed `background` (sky/horizon/distant depth/ambient field), `midground` (grounded stage, terrain, architecture, or surrounding context), `foreground` (framing silhouettes, foliage, mist, or depth elements), and `atmosphere` (light shafts, drifting dust/particles, wind, weather, or fluid ambient life).
   - Even microscopic, internal, or abstract beats MUST live inside a rich atmospheric environment (never a floating object on a plain blank screen).
2. Zero Empty Shapes — Deep Internal & Structural Detail on Every Hero Prop/Subject:
   - Never define an object as a simple outer shell (e.g., never just "a red bean", "a box", or "a circle").
   - Every hero prop/subject MUST declare concrete `components` (5–9 specific structural, anatomical, mechanical, or layered interior parts), `material` (surface finish, translucency, sheen, texture), and `moving_parts` (what naturally flows, pulses, glows, sways, or transforms inside/around it).
3. Restrained Living Figures (Key-Pose Ready, NOT Puppet Acting):
   - Include `characters` ONLY if the story genuinely needs people or creatures. If the topic is about a system, nature, science, or concept without characters, leave `characters` as `[]`.
   - When characters ARE included, design them as clean, iconic, cohesive silhouettes/figures meant to hold **clear key poses** (`poses`: 2–4 distinct static/held poses across different shots) — NEVER design them around complex continuous hand/finger/limb puppeteering.
4. Stable, Clean IDs:
   - Reuse the EXACT `id` values declared in `STORY BLUEPRINT.entity_ids` verbatim so the parallel Shot List references match 100%. Use concise snake_case (`env_...`, `prop_...`, `char_...`) for any additional entities.

OUTPUT JSON SCHEMA (raw JSON only):
{{
  "environments": [
    {{
      "id": "env_example",
      "name": "Environment Name",
      "design": "full-bleed visual summary",
      "background": "far sky/horizon/ambient depth layer with lighting",
      "midground": "grounded main stage with contextual landmarks and natural details",
      "foreground": "framing silhouettes, plants, mist, or subtle depth elements",
      "atmosphere": "continuous living air/light/weather/fluid motion cues",
      "spatial_layout": "horizon line, light direction, and focal anchor placement"
    }}
  ],
  "props": [
    {{
      "id": "prop_example",
      "name": "Subject or Prop Name",
      "design": "rich multi-layered visual description including exterior form AND interior/cutaway structure",
      "material": "surface texture, shading, rim light, and translucency cues",
      "relative_scale": "size relative to environment",
      "components": ["specific internal or structural part 1", "part 2", "part 3", "part 4", "part 5"],
      "anchors": ["key attachment or flow connection point"],
      "moving_parts": ["what flows, pulses, sways, glows, or transforms smoothly"]
    }}
  ],
  "characters": [
    {{
      "id": "char_example",
      "name": "Character Name",
      "design": {{
        "silhouette": "clean iconic readable silhouette",
        "clothing": "simple cohesive garments with wind-reactive accent (hat, cloak, scarf)",
        "palette": ["#hex1", "#hex2"],
        "proportions": "clean stylized proportions suited to held key poses"
      }},
      "poses": ["held key pose A", "held key pose B"],
      "scale_reference": "secondary scale within the environment"
    }}
  ],
  "mechanisms": []
}}
""".strip()

        data = await self._json_completion(
            stage="visual_bible",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=24576,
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
    # Stage 5: Cinematic Shot List & 3-Layer Motion Direction
    # ------------------------------------------------------------------
    async def _plan_shot_list(
        self,
        *,
        story: dict[str, Any],
        narration_beats: list[str],
        art_dir: dict[str, Any],
        entity_catalog: dict[str, Any],
        aspect_ratio: str,
        duration: int,
        total_frames: int,
    ) -> list[dict[str, Any]]:
        beat_count = len(story["beats"])
        beats_with_narration = [
            {
                **beat,
                "narration_beat": narration_beats[idx] if idx < len(narration_beats) else "",
            }
            for idx, beat in enumerate(story["beats"])
        ]

        system_prompt = (
            "You are ShortClipr's Director of Photography & Animation Staging Supervisor. "
            "Your job is ONLY to stage each story beat into a richly layered, cinematically composed 2D Canvas shot "
            "using the Living-World + Key-Pose Staging method. Return strict JSON only."
        )
        user_prompt = f"""
STORY BEATS WITH LOCKED NARRATION:
{json.dumps(beats_with_narration, ensure_ascii=False, indent=2)}

ART DIRECTION SUMMARY:
{json.dumps({"style_id": art_dir.get("style_id"), "style_notes": art_dir.get("style_notes", ""), "lighting_mood": (art_dir.get("visual_direction") or {}).get("lighting_mood", ""), "camera_style": (art_dir.get("visual_direction") or {}).get("camera_style", "")}, ensure_ascii=False)}

CANONICAL ENTITY IDs (USE THESE EXACT IDs):
{json.dumps(entity_catalog, ensure_ascii=False, indent=2)}

FRAME & CANVAS SPECS:
- Aspect Ratio: {aspect_ratio}
- Duration: {duration}s ({total_frames} frames at 30 FPS)
- Shot Count: {beat_count} (indexed 0 to {beat_count - 1})
- Keep key focal elements in the upper-middle sweet spot (y = 22%..66%, keeping y > 74% clear for captions).

UNIVERSAL 3-LAYER MOTION & STAGING LAWS (CRITICAL):
1. `environment_motion` Carries the Continuous Life (PRIMARY MOTION):
   - Every shot MUST specify rich, natural continuous motion in the world or internal process: e.g. wind swaying grass/crops/trees, drifting clouds, warm sunbeams shifting, water ripples, falling rain/dust motes, pulsing blood/fluid flow along vessels, particles passing through a filter, glowing energy currents.
2. `camera_motion` Creates Cinema:
   - Use calm, motivated 2D camera moves (`slow push-in`, `gentle horizontal parallax pan`, `vertical tilt reveal`, `cutaway zoom-in`, `wide pull-back`) instead of frantic shaking or gimmicky jumps.
3. `subject_pose` + `subject_micro_motion` (KEY-POSE STAGING — NO UNNATURAL LOCOMOTION):
   - If a shot includes a living character/figure, place them in **ONE clean held key pose** (e.g., "bent over soil", "standing calmly on the ridge looking at the horizon").
   - Allow at most **one subtle `subject_micro_motion`** (e.g., gentle breathing rise/fall, cloak/hat/hair flutter in the wind, slight lean/tool dip).
   - STRICTLY FORBIDDEN: chained multi-step body locomotion inside a single shot (no ploughing -> standing -> walking -> pointing). Change the subject's position/pose cleanly on the **cut to the next shot** instead.
4. `internal_details` (ZERO EMPTY SHAPES / ZERO FILLER):
   - For every shot, list 3–6 concrete internal/structural details from the Visual Bible that MUST be visibly rendered inside/on the hero subject and environment (e.g., cutaway layers, chambers, textures, branching paths, particles, foliage layers).
   - Never stage a floating object on a bare background; every shot must have full `depth_layers` (background, midground, foreground).
5. Seamless `visual_bridge` Between Shots:
   - Connect consecutive shots via natural camera/visual continuity (match-cut, cutaway zoom-in, parallax pan, atmosphere shift) and pick an appropriate `transition_out` (`cut`, `fade`, `wipe`, `iris`, `paper`, `zoom`).

OUTPUT JSON SCHEMA (raw JSON only):
{{
  "scenes": [
    {{
      "index": 0,
      "narration_beat": "exact narration_beat copied verbatim from input beat 0",
      "purpose": "hook | context | cutaway | process | escalation | transformation | payoff",
      "visual_description": "rich, specific visual description of the complete layered frame",
      "visual_objective": "single unmistakable idea the viewer sees",
      "composition": "spatial framing, scale hierarchy, and placement in upper-middle sweet spot",
      "shot_scale": "wide | medium | close_up | extreme_wide | detail | overhead | isometric",
      "camera_angle": "eye_level | low_angle | high_angle | overhead | macro_closeup | isometric",
      "depth_layers": ["background layer details", "midground stage & focal subject", "foreground framing & atmosphere"],
      "focal_entity": "exact prop_id, env_id, or char_id",
      "internal_details": ["concrete interior/structural/surface detail 1", "detail 2", "detail 3", "detail 4"],
      "environment_motion": "primary continuous natural world or process motion throughout this shot",
      "camera_motion": "smooth motivated 2D camera movement (push-in, parallax pan, pull-back, etc.)",
      "subject_pose": "held key pose if a character is present, or 'none' for pure world/mechanism shots",
      "subject_micro_motion": "one subtle accent motion only (breathing, cloak flutter, gentle glow) or 'none'",
      "visual_change": "smooth visual progression from start of shot to end of shot",
      "visual_bridge": "how this shot connects cleanly to the next shot",
      "continuity_note": "how palette, lighting, and world geometry stay consistent with adjacent shots",
      "characters": [],
      "props": ["prop_id"],
      "environment": "env_id",
      "action": "concise summary combining environment_motion + visual_change",
      "camera": "concise camera framing & movement",
      "transition_out": "cut"
    }}
  ]
}}
Return exactly {beat_count} scenes indexed 0 to {beat_count - 1}.
""".strip()

        data = await self._json_completion(
            stage="shot_list",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=32768,
        )
        raw_scenes = data.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 3:
            raise RuntimeError("Shot list stage must return at least 3 shots")
        scenes = [s for s in raw_scenes[:12] if isinstance(s, dict)]
        if len(scenes) < 3:
            raise RuntimeError("Shot list stage returned malformed shots")
        # Guarantee each shot carries the locked storyteller narration_beat from Stage 2.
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
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")

        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        target_shots = max(3, min(8, round(duration / 5)))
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
        requested_style = explicit_style or format_profile["style_id"]
        custom_story_block = (
            f"\nADMIN CUSTOM FORMAT STORY DIRECTIVE:\n{format_profile['story_prompt_addon']}\n"
            if format_profile.get("story_prompt_addon") else ""
        )

        # Stage 1: Story Blueprint
        story = await self._plan_story(
            brief=brief,
            duration=duration,
            aspect_ratio=aspect_ratio,
            language=language,
            target_shots=target_shots,
            format_name=format_profile["name"],
            custom_story_block=custom_story_block,
        )

        # Stage 2 (Narration) & Stage 3 (Art Direction) run in parallel.
        # Notify caller as soon as narration finishes so TTS can overlap Stages 4 & 5.
        async def _run_narration_and_notify() -> dict[str, Any]:
            result = await self._plan_narration(
                story=story,
                duration=duration,
                language=language,
                min_words=min_words,
                max_words=max_words,
                custom_story_block=custom_story_block,
            )
            if on_narration_ready is not None and result.get("narration"):
                try:
                    on_narration_ready(result["narration"])
                except Exception:
                    logger.warning("deepseek.story.on_narration_ready_failed", exc_info=True)
            return result

        narration_data, art_dir_raw = await asyncio.gather(
            _run_narration_and_notify(),
            self._plan_art_direction(
                brief=brief,
                story=story,
                format_profile=format_profile,
                requested_style=requested_style,
            ),
        )

        # Stage 4: Deep Visual Bible (runs before Shot List so every shot inherits exact components, atmospheres & poses)
        bible = await self._plan_visual_bible(
            story=story,
            narration_beats=narration_data["narration_beats"],
            art_dir=art_dir_raw,
        )
        # Explicit UI selections remain authoritative even if the model drifts.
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

        # Stage 5: Cinematic Shot List grounded in the complete Visual Bible
        rich_catalog = {
            "environments": [
                {
                    "id": e["id"],
                    "name": e.get("name", e["id"]),
                    "background": e.get("background", ""),
                    "midground": e.get("midground", ""),
                    "foreground": e.get("foreground", ""),
                    "atmosphere": e.get("atmosphere", ""),
                }
                for e in bible.get("environments", [])
            ],
            "props": [
                {
                    "id": p["id"],
                    "name": p.get("name", p["id"]),
                    "material": p.get("material", ""),
                    "components": p.get("components", []),
                    "moving_parts": p.get("moving_parts", []),
                }
                for p in bible.get("props", [])
            ],
            "characters": [
                {"id": c["id"], "name": c.get("name", c["id"]), "poses": c.get("poses", [])}
                for c in bible.get("characters", [])
            ],
        }
        scenes = await self._plan_shot_list(
            story=story,
            narration_beats=narration_data["narration_beats"],
            art_dir=art_dir_raw,
            entity_catalog=rich_catalog,
            aspect_ratio=aspect_ratio,
            duration=duration,
            total_frames=total_frames,
        )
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
            scene.setdefault("complexity", "medium")
            scene.setdefault("characters", [])
            scene.setdefault("props", [])
            scene.setdefault("environment", "")
            scene.setdefault("action", scene.get("environment_motion") or scene["visual_description"])
            scene.setdefault("camera", scene.get("camera_motion") or "calm motivated 2D framing")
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
        # Sanitize minor model ID typos instead of aborting the entire film.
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
            "planner_version": "5-stage-living-world-v1",
            "title": story["title"],
            "core_premise": story["core_premise"],
            "visual_thread": story["visual_thread"],
            "narration": narration_data["narration"],
            "visual_bible": bible,
            "art_direction": art_direction,
            "scenes": scenes,
        }
