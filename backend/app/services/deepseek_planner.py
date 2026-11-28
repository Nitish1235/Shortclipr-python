"""DeepSeek story, narration, visual-bible and beat-synced shot planner."""
from __future__ import annotations

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from ..core.config import Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import apply_visual_direction, resolve_visual_style

logger = logging.getLogger(__name__)


class DeepSeekStoryPlanner:
    """Creates the factual story, topic-native visual bible and beat-synced 30 FPS shot plan."""

    def __init__(self, settings: Settings):
        self.model = settings.DEEPSEEK_STORY_MODEL
        self.enable_thinking = getattr(settings, "DEEPSEEK_ENABLE_THINKING", True)
        self.reasoning_effort = getattr(settings, "DEEPSEEK_PLANNING_REASONING_EFFORT", "low") or "low"
        self.max_output_tokens = settings.DEEPSEEK_PLAN_MAX_OUTPUT_TOKENS
        self.client = (
            AsyncOpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url="https://api.deepseek.com",
                timeout=180.0,
                max_retries=0,
            )
            if settings.DEEPSEEK_API_KEY else None
        )

    async def plan(self, project: dict[str, Any]) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")

        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        target_shots = max(3, min(8, round(duration / 5)))
        minimum_scenes = max(3, min(target_shots, duration // 4 if duration >= 12 else 3))
        min_words = max(20, int(duration * 2.35))
        max_words = max(26, int(duration * 2.65))
        styles = sorted(STYLE_IDS)
        requested_style = resolve_visual_style(project.get("visual_style", "AI Auto"))
        style_instruction = (
            f"MANDATORY USER SELECTION: use style_id '{requested_style}'."
            if requested_style else
            f"Choose the single best fitting style_id from: {', '.join(styles)} "
            "(prefer rich full-color styles like 'cinematic-editorial', 'paper-cutout', 'layered-paper', "
            "'70s-poster', 'risograph', or 'comic'; reserve 'blueprint', 'isometric-technical', 'line', "
            "'engraving', and 'pixel-art' strictly for topics that are explicitly technical schematics, "
            "etchings, or retro pixel art)."
        )

        prompt = f"""
ROLE
You are ShortClipr's film director and visual storyboard writer. Plan a compelling,
coherent {duration}-second short film for a pure 2D Canvas renderer.

PROJECT:
{json.dumps({
    "brief": project.get("brief", ""),
    "clip_type": project.get("clip_type", ""),
    "language": project.get("language", "en"),
    "visual_style": project.get("visual_style", "AI Auto"),
    "duration_seconds": duration,
    "aspect_ratio": project.get("aspect_ratio", "9:16"),
}, ensure_ascii=False)}

CORE RULES
1. Topic-First Visuals (No Forced Tropes):
   - Serve the user's exact topic. Only include `characters` when the story genuinely involves
     people or living actors; for nature, space, machines, or abstract processes set `characters: []`.
   - NEVER inject stickmen, floating diagram boxes, UI cards, comparison tables, or title cards
     unless the topic itself explicitly calls for them.
   - {style_instruction}
   - Craft a 6-color hex `palette` (`bg`, `bg2`, `ink`, `primary`, `accent`, `secondary`) whose
     colors naturally belong to this subject and keep strong contrast between subject and background.
2. Beat-Synced Narration:
   - Write in `{project.get("language", "en")}`. For English/European languages, the combined
     `narration_beat`s across all shots must total {min_words}–{max_words} words (~2.5 words/sec)
     so spoken TTS fills the {duration}s runtime cleanly with no awkward silent gaps.
   - Start with an immediate hook in Shot 0 (already in motion at frame 0), progress through clear
     cause-and-effect beats, and end on a clear visual payoff. Never invent dates, quotes, or stats.
3. Natural Cinematography, Zooms & Cutaways:
   - Plan {target_shots} contiguous shots covering 0..{total_frames} frames at 30 FPS.
   - Design each shot as a full-bleed physical environment or edge-to-edge macro cross-section
     (NEVER a floating rectangular diagram box hovering in empty space) around ONE clear physical
     state change (`visual_change`).
   - Use motivated camera progression across shots (`camera`, `shot_scale`, `camera_angle`,
     `continuity_note`): e.g. wide/medium establishing shot -> smooth camera zoom-in onto the exact
     focal part (a painful knee joint, a glacier base, an engine chamber) with an anatomical or
     structural cutaway reveal -> macro internal view (branching veins with pulsing blood cells,
     pressurized meltwater over bedrock, moving internal parts) -> zoom-out resolution.
   - Keep JSON strings concise and concrete (1–2 sentences max per field).

OUTPUT JSON ONLY (no Markdown):
{{
  "title": "short film title",
  "narration": "full spoken narration joining all shot narration_beats",
  "visual_bible": {{
    "style_id": "one allowed style",
    "style_notes": "concise art direction & lighting mood for this topic",
    "visual_direction": {{
      "palette": {{"bg":"#102030","bg2":"#1c344d","ink":"#f4f1ea","primary":"#38bdf8","accent":"#ff6b35","secondary":"#a855f7"}},
      "lighting_mood": "warm_sunlit_shadows",
      "camera_style": "multiplane_parallax",
      "motion_feel": "smooth_fluid"
    }},
    "characters": [{{"id":"char_id","name":"Name","design":{{"silhouette":"...","face":"...","clothing":"...","palette":["#..."],"proportions":"..."}},"poses":["..."],"expressions":["..."]}}],
    "props": [{{"id":"prop_id","name":"Name","design":"concrete 2D shape & material"}}],
    "environments": [{{"id":"env_id","name":"Name","design":"full-bleed place","foreground":"...","midground":"...","background":"...","atmosphere":"..."}}],
    "mechanisms": []
  }},
  "scenes": [{{
    "index": 0,
    "start_frame": 0,
    "end_frame": 150,
    "narration_beat": "exact spoken words for this shot",
    "purpose": "why this shot exists",
    "visual_description": "concrete scene, objects, and lighting",
    "visual_objective": "single clear visual takeaway",
    "composition": "spatial framing and focal placement",
    "shot_scale": "wide",
    "camera_angle": "eye_level",
    "depth_layers": ["background", "midground subject", "foreground"],
    "focal_entity": "entity_id_or_subject",
    "visual_change": "start state -> physical transformation -> end state",
    "continuity_note": "what visually carries into/from adjacent shots",
    "characters": [],
    "props": ["prop_id"],
    "environment": "env_id",
    "action": "primary visible motion/action",
    "camera": "concrete camera framing & movement (e.g. smooth zoom-in toward knee)",
    "transition_out": "cut"
  }}]
}}
""".strip()

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": "Create the topic-driven story, visual bible, and beat-synced shot plan JSON."},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": self.max_output_tokens,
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
            "deepseek.story.response",
            extra={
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
                f"DeepSeek returned empty story-plan JSON "
                f"(finish_reason={finish_reason}, usage={usage_info}, response_id={getattr(response, 'id', None)})"
            )
        try:
            plan = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"DeepSeek returned invalid story-plan JSON "
                f"(finish_reason={getattr(choice, 'finish_reason', None)}, content_chars={len(raw)}, usage={usage_info})"
            ) from exc
        if not isinstance(plan, dict):
            raise RuntimeError("DeepSeek story plan must be an object")
        if not isinstance(plan.get("title"), str) or not plan["title"].strip():
            raise RuntimeError("DeepSeek story plan is missing title")

        scenes = plan.get("scenes")
        if not isinstance(scenes, list) or len(scenes) < minimum_scenes:
            raise RuntimeError(f"DeepSeek must return at least {minimum_scenes} shots")
        if len(scenes) > 12:
            scenes = scenes[:12]
            plan["scenes"] = scenes

        for scene in scenes:
            if not isinstance(scene, dict):
                raise RuntimeError("DeepSeek returned a malformed shot")

        # Assemble narration from per-shot beats when available so TTS and visual cuts stay synced.
        beats = [
            str(scene.get("narration_beat") or "").strip()
            for scene in scenes
        ]
        if sum(1 for b in beats if b) >= max(1, len(scenes) // 2):
            joined_narration = " ".join(b for b in beats if b).strip()
            if len(joined_narration) >= 12:
                plan["narration"] = joined_narration

        if not isinstance(plan.get("narration"), str) or len(plan["narration"].strip()) < 12:
            raise RuntimeError("DeepSeek story plan is missing usable narration")

        raw_bible = plan.get("visual_bible")
        if isinstance(raw_bible, dict):
            if requested_style is not None:
                raw_bible["style_id"] = requested_style
            elif raw_bible.get("style_id") not in STYLE_IDS:
                raw_bible["style_id"] = "cinematic-editorial"
        bible = validate_visual_bible(raw_bible)
        # Explicit UI selections are authoritative even if the model drifts.
        bible = apply_visual_direction(bible, requested_style)
        bible["visual_direction"] = validate_visual_direction(bible.get("visual_direction"), bible["style_id"])
        art_direction = build_art_direction(
            bible["style_id"],
            requested_style=requested_style,
            style_notes=bible.get("style_notes", ""),
        )

        use_beat_weights = all(bool(b) for b in beats)
        weights: list[int] = []
        for scene, beat in zip(scenes, beats, strict=True):
            if use_beat_weights:
                weights.append(max(3, len(beat.split())))
            else:
                try:
                    weights.append(max(1, int(scene["end_frame"]) - int(scene["start_frame"])))
                except (KeyError, TypeError, ValueError):
                    weights.append(1)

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
            scene.setdefault("action", scene["visual_description"])
            scene.setdefault("camera", "purposeful 2D framing")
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

        plan["visual_bible"] = bible
        plan["art_direction"] = art_direction
        plan["scenes"] = scenes
        return plan
