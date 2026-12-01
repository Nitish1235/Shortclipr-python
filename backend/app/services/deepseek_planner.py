"""DeepSeek story, narration, visual-bible and beat-synced shot planner."""
from __future__ import annotations

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from ..core.config import Settings
from .animation_contracts import STYLE_IDS, validate_scene_plan, validate_visual_bible, validate_visual_direction
from .art_direction import build_art_direction
from .style_registry import apply_visual_direction, extract_caption_style, resolve_visual_style
from .video_formats import apply_format_prompt_override, resolve_video_format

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

    async def plan(
        self,
        project: dict[str, Any],
        format_overrides: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("DEEPSEEK_API_KEY is not configured")

        duration = int(project["duration_seconds"])
        total_frames = duration * 30
        target_shots = max(3, min(8, round(duration / 5)))
        minimum_scenes = max(3, min(target_shots, duration // 4 if duration >= 12 else 3))
        min_words = max(20, int(duration * 2.35))
        max_words = max(26, int(duration * 2.65))
        caption_style = extract_caption_style(project.get("visual_style", "AI Auto"))
        format_profile = resolve_video_format(
            clip_type=project.get("clip_type"),
            brief=project.get("brief"),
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

        system_prompt = """
You are ShortClipr's Viral Short-Form Film Director and Self-Generating Visual System Architect for a pure 2D Canvas animation engine.
Your mission: turn any topic into an unforgettable, high-retention animated short that viewers watch from second 0 to the final frame — NOT a generic slideshow.
You invent 100% of the color palette, lighting, environment, objects, characters, and style-specific rendering craft directly from the topic and requested visual craft medium. Output valid JSON only.
""".strip()

        user_prompt = f"""
PROJECT BRIEF & VISUAL CRAFT MEDIUM:
{json.dumps({
    "brief": project.get("brief", ""),
    "visual_style_name": format_profile["name"],
    "craft_medium_seed": format_profile["aesthetic_direction"],
    "style_id": requested_style,
    "language": project.get("language", "en"),
    "duration_seconds": duration,
    "aspect_ratio": project.get("aspect_ratio", "9:16"),
    "target_shots": target_shots,
    "total_frames_at_30fps": total_frames,
    "total_word_budget": f"{min_words}-{max_words} words",
}, ensure_ascii=False, indent=2)}
{custom_story_block}
VIRAL SHORT-FORM RETENTION & SELF-GENERATING VISUAL LAWS:
1. Frame-0 Pattern Interrupt + The Mute Test (0.0s–2.0s):
   - 60–70% of viewers swipe in the first 2 seconds. Open Shot 0 MID-ACTION with an unmistakable real-world silhouette + visual anomaly, dramatic contrast, or scale shock at frame 0 (NEVER a blank build-in, generic icon, or slow intro).
   - Ban cliché AI openings ("Did you know...", "In today's world...", "Have you ever wondered...", "Let's dive in", "Imagine if..."). Open with a punchy Curiosity Gap or Contrarian Hook in the first 6 spoken words.
2. 2–3 Second Visual Stimulus Reset ("Dopamine Stacking" — Zero Dead Frames):
   - Every shot MUST specify a `mid_shot_twist` — a concrete visual escalation happening halfway through the shot (cutaway peel, 15% camera punch-in, scale jump, character expression flip, fracture, or transformation) so the screen never sits static.
3. Topic-Driven World & Self-Generated Style Craft (NEVER Force Light or Dark):
   - Let the **topic itself** dictate 100% of the world: sunlit daylight, crisp snow, warm golden hour, cream parchment, underwater teal, neon dusk, or midnight space. NEVER force dark or light tones that clash with the topic.
   - Invent a bespoke 60-30-10 color `palette` (`bg`, `bg2`, `ink`, `primary`, `accent`, `secondary`, `highlight`, `shadow`) with strong **Squint-Test luminance separation** between the single dominant `focal_entity` (upper-middle `y = 22%..64%`, keeping `y > 74%` clean for captions) and its immediate backdrop.
   - Invent `style_craft_blueprint` describing exactly how `{format_profile["name"]}` should render edges, fills/textures, lighting/shadows, color harmony, and motion cadence for THIS topic.
4. Virtual Cinematography, Scale Shifts & Visual Bridges (No Slideshow Cuts):
   - Vary shot scales (`wide`, `medium`, `close_up`, `cutaway`, `scale_pullback`) and camera moves (push-in, tracking pan, zoom-through) across shots while preserving spatial continuity (`continuity_note`).
   - Connect adjacent shots via `visual_bridge` (match-cut silhouette, zoom-through cutaway, pan-follow, or shape morph) instead of abrupt disconnected cuts.
   - Dress every `environment` with multi-plane depth (`background` softened by atmospheric perspective -> `midground` stage with 3–5 contextual story props -> `foreground` framing & living air/particles).
5. Dual-Coding Spoken Cadence & Closing Payoff / Re-Watch Loop:
   - Write in `{project.get("language", "en")}` totaling {min_words}–{max_words} words across all {target_shots} `narration_beat`s (~2.5 words/sec), short spoken sentences, 8th-grade clarity, zero filler.
   - Every `narration_beat` must visibly happen on screen via concrete physical metaphors (show, don't lecture).
   - Final shot must resolve Shot 0's open loop with a crisp visual payoff and motion that loops cleanly toward Frame 0.

DIRECTOR SELF-CRITIQUE (Execute silently in thinking before outputting JSON):
- Test 1 (Mute Scroll-Stop): Does Shot 0 grab attention in <0.5s on mute with a recognizable silhouette already in dramatic motion?
- Test 2 (Zero Dead Frames): Does every shot have both a clear `visual_change` AND a distinct `mid_shot_twist`?
- Test 3 (Topic-Native Palette & Craft): Are the palette, lighting, and `style_craft_blueprint` genuinely born from the topic + `{format_profile["name"]}` (not generic defaults)?

OUTPUT JSON SCHEMA (Return raw JSON only):
{{
  "title": "short punchy film title",
  "narration": "full spoken narration joining all shot narration_beats",
  "visual_bible": {{
    "style_id": "{requested_style}",
    "style_notes": "concise art direction & emotional atmosphere invented for this topic",
    "visual_direction": {{
      "visual_genre": "short descriptor combining this topic + {format_profile["name"]}",
      "palette": {{
        "bg": "#hex_for_topic_primary_backdrop",
        "bg2": "#hex_for_topic_secondary_backdrop",
        "ink": "#hex_for_crisp_contours_and_contrast",
        "primary": "#hex_for_main_subject_mass",
        "accent": "#hex_for_10pct_high_contrast_focal_pop",
        "secondary": "#hex_for_supporting_midground_elements",
        "highlight": "#hex_for_rim_light_or_specular",
        "shadow": "#hex_for_grounded_cast_shadows"
      }},
      "lighting_mood": "topic-authentic lighting mood (e.g. crisp morning sunlight, misty golden dusk, backlit amber glow)",
      "camera_style": "motivated virtual camera grammar for this film",
      "motion_feel": "expressive motion cadence matching {format_profile["name"]}",
      "style_craft_blueprint": {{
        "edge_and_line": "how contours, strokes, or crisp grid/cut edges are drawn in {format_profile["name"]}",
        "surface_and_texture": "fast Canvas 2D shading/wash/hatching/overprint/pixel/paper technique for this style",
        "lighting_strategy": "key light direction, rim highlights, cast shadows, and atmospheric depth for this topic",
        "color_strategy": "60-30-10 color balance & figure-ground value separation for this topic",
        "motion_cadence": "timing feel (snappy springs, smooth parallax, 12fps comic holds, pixel-snapped steps, etc.)"
      }}
    }},
    "characters": [{{"id":"char_id","name":"Name","design":{{"silhouette":"...","face":"...","clothing":"...","palette":["#..."],"proportions":"..."}},"poses":["..."],"expressions":["..."]}}],
    "props": [{{"id":"prop_id","name":"Name","design":"concrete multi-part 2D silhouette, 5-9 sub-components & material"}}],
    "environments": [{{"id":"env_id","name":"Name","design":"full-bleed place","foreground":"...","midground":"...","background":"...","atmosphere":"..."}}],
    "mechanisms": []
  }},
  "scenes": [{{
    "index": 0,
    "start_frame": 0,
    "end_frame": 150,
    "narration_beat": "exact punchy spoken words for this shot",
    "purpose": "viral narrative role (hook / escalation / reveal / scale_shift / payoff_loop)",
    "visual_description": "concrete scene, recognizable silhouettes, compound sub-parts, and topic lighting",
    "visual_objective": "single unmistakable visual takeaway",
    "composition": "spatial framing and focal placement in upper-middle sweet spot",
    "shot_scale": "wide",
    "camera_angle": "eye_level",
    "depth_layers": ["background", "midground hero subject", "foreground"],
    "focal_entity": "entity_id_or_subject",
    "visual_change": "start state at t=0 -> physical transformation -> end state",
    "mid_shot_twist": "2-3s mid-shot visual stimulus reset (camera punch-in, cutaway peel, scale jump, or reaction flip)",
    "visual_bridge": "how this shot visually bridges into the next shot (match-cut, zoom-through, pan-follow, or loop back to Shot 0)",
    "continuity_note": "how the subject silhouette, orientation, and spatial anchor connect to adjacent shots",
    "characters": [],
    "props": ["prop_id"],
    "environment": "env_id",
    "action": "primary visible motion/action already live at t=0",
    "camera": "concrete camera framing & movement",
    "transition_out": "cut"
  }}]
}}
""".strip()

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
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
            vd = raw_bible.get("visual_direction")
            if not isinstance(vd, dict):
                vd = {}
                raw_bible["visual_direction"] = vd
        bible = validate_visual_bible(raw_bible)
        # Explicit UI selections are authoritative even if the model drifts.
        bible = apply_visual_direction(bible, requested_style)
        bible["visual_direction"] = validate_visual_direction(bible.get("visual_direction"), bible["style_id"])
        bible["video_format"] = format_profile["id"]
        bible["video_format_name"] = format_profile["name"]
        bible["caption_style"] = extract_caption_style(project.get("visual_style", "AI Auto"))
        art_direction = build_art_direction(
            bible["style_id"],
            requested_style=requested_style,
            style_notes=bible.get("style_notes", ""),
            craft_blueprint=bible["visual_direction"].get("style_craft_blueprint"),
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
