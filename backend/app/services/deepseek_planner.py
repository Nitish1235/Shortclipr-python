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
        default_palette_json = json.dumps(format_profile["default_palette"], ensure_ascii=False, separators=(",", ":"))
        custom_story_block = (
            f"\nADMIN CUSTOM FORMAT STORY DIRECTIVE:\n{format_profile['story_prompt_addon']}\n"
            if format_profile.get("story_prompt_addon") else ""
        )

        system_prompt = """
You are ShortClipr's Film Director and Visual Storyboard Architect for a pure 2D Canvas animation engine.
Ground every story and visual plan in universal first principles of human visual perception, dual-coding
storytelling, and spatial continuity. Output valid JSON only.
""".strip()

        user_prompt = f"""
PROJECT BRIEF & FORMAT:
{json.dumps({
    "brief": project.get("brief", ""),
    "visual_format": format_profile["name"],
    "aesthetic_direction": format_profile["aesthetic_direction"],
    "style_id": requested_style,
    "language": project.get("language", "en"),
    "duration_seconds": duration,
    "aspect_ratio": project.get("aspect_ratio", "9:16"),
    "target_shots": target_shots,
    "total_frames_at_30fps": total_frames,
    "total_word_budget": f"{min_words}-{max_words} words",
}, ensure_ascii=False, indent=2)}
{custom_story_block}
UNIVERSAL FIRST PRINCIPLES OF VISUAL STORYTELLING (Apply autonomously to any topic):
1. Silhouette & Context Recognition First (The Mute Test on Shot 0):
   - The human visual cortex identifies outer contours and real-world context before internal details.
   - Open Shot 0 (0.0s–2.0s) showing the recognizable whole subject in its natural context with an immediate, dramatic action already underway at frame 0, paired with a curiosity-spiking opening `narration_beat`.
   - Ensure the hero subject's outer silhouette is immediately identifiable even with the sound muted.
2. The Context-to-Detail Funnel & Persistent Spatial Identity:
   - Guide the viewer's eye smoothly from macro context -> focal mechanism/detail -> resolved whole.
   - When multiple shots explore the same subject, preserve its recognizable outer boundary, orientation, and spatial anchor (`continuity_note`) across cuts and camera zooms so internal or close-up actions remain visually anchored inside or around the recognizable subject.
3. Dual-Coding Synchresis (Voice & Screen Co-Authored):
   - Write in `{project.get("language", "en")}` totaling {min_words}–{max_words} words across all {target_shots} `narration_beat`s (~2.5 words/sec).
   - Every `narration_beat` must name concrete physical entities and transformations that are visibly happening in that shot's `visual_change`.
   - Freely include characters, cutaways, maps, props, or scale comparisons in any shot whenever that visual best proves the spoken beat.
4. Topic-Driven Visual World — 60-30-10 Color, Value Separation & Environmental Storytelling:
   - Let the **topic itself** dictate whether the world is bright sunlit daylight, crisp snow, warm golden sunset, parchment/studio paper, underwater teal, or dark space/night — NEVER force dark or light colors that don't belong to the topic.
   - Apply the **60-30-10 Rule & Squint-Test Value Separation**: 60% harmonious topic-authentic background canvas (`bg`, `bg2`), 30% supporting midground environment/structure, and 10% high-contrast focal accent (`accent`, `primary`) on the single dominant `focal_entity` in the upper-middle frame (`y = 25%..65%`, keeping `y > 74%` clean for captions). If the topic's background is bright, make the Hero Subject rich/darker for instant separation; if the background is dark, make the Hero Subject luminous/bright.
   - Environmental Depth & Atmospheric Perspective: Dress every `environment` and shot with multi-plane depth (`distant horizon/vista` softened toward the ambient air/haze color -> `midground stage & story clues` -> `foreground framing silhouette` + subtle ambient air/light cues) so the world feels lived-in without cluttering the hero.
   - Volumetric Multi-Part Objects & Pacing: Describe every `prop` and `character` with concrete visual sub-parts, directional lighting, and a recognizable outer silhouette; vary shot scale (`wide`, `medium`, `close_up`) and framing across cuts so the viewer's eye stays engaged every 2–3 seconds.

DIRECTOR SELF-CRITIQUE (Execute inside your thinking phase before outputting JSON):
- Test 1 (2-Second Scroll-Stop): If a viewer sees Shot 0 on mute, do they immediately recognize the real-world subject from its outer silhouette and feel compelled to watch what happens next? If Shot 0 is too abstract or zoomed into an unidentifiable surface, re-stage it to show the recognizable subject in context.
- Test 2 (Spatial Continuity): Looking from Shot 0 through Shot {target_shots - 1}, does the viewer always stay oriented to where they are relative to the main subject, without the subject unexpectedly vanishing or flipping orientation?
- Test 3 (Audio-Visual Lock): Does every single `narration_beat` have a matching, unmistakable physical transformation (`visual_change`) on screen?

OUTPUT JSON SCHEMA (Return raw JSON only):
{{
  "title": "short film title",
  "narration": "full spoken narration joining all shot narration_beats",
  "visual_bible": {{
    "style_id": "{requested_style}",
    "style_notes": "concise art direction & lighting mood for this topic",
    "visual_direction": {{
      "palette": {default_palette_json},
      "lighting_mood": "{format_profile["lighting_mood"]}",
      "camera_style": "{format_profile["camera_style"]}",
      "motion_feel": "{format_profile["motion_feel"]}"
    }},
    "characters": [{{"id":"char_id","name":"Name","design":{{"silhouette":"...","face":"...","clothing":"...","palette":["#..."],"proportions":"..."}},"poses":["..."],"expressions":["..."]}}],
    "props": [{{"id":"prop_id","name":"Name","design":"concrete multi-part 2D silhouette, sub-components & material"}}],
    "environments": [{{"id":"env_id","name":"Name","design":"full-bleed place","foreground":"...","midground":"...","background":"...","atmosphere":"..."}}],
    "mechanisms": []
  }},
  "scenes": [{{
    "index": 0,
    "start_frame": 0,
    "end_frame": 150,
    "narration_beat": "exact spoken words for this shot",
    "purpose": "why this shot exists",
    "visual_description": "concrete scene, recognizable silhouettes, sub-parts, and lighting",
    "visual_objective": "single clear visual takeaway",
    "composition": "spatial framing and focal placement",
    "shot_scale": "wide",
    "camera_angle": "eye_level",
    "depth_layers": ["background", "midground hero subject", "foreground"],
    "focal_entity": "entity_id_or_subject",
    "visual_change": "start state -> physical transformation -> end state",
    "continuity_note": "how the subject silhouette, orientation, and spatial anchor connect to adjacent shots",
    "characters": [],
    "props": ["prop_id"],
    "environment": "env_id",
    "action": "primary visible motion/action",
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
            pal = vd.get("palette") if isinstance(vd.get("palette"), dict) else {}
            # Fill only missing keys from format defaults; always preserve the topic-driven palette chosen by the planner.
            vd["palette"] = {**format_profile["default_palette"], **pal}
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
