"""Prompts for the autonomous animation director.

These prompts do not inject visual-language presets, format aesthetic packs, or
StudioKit language backdrops. The model invents story, look, camera, and motion.
"""
from __future__ import annotations

import json
from typing import Any

from .rig import director_rig_guide

# Tokens that would reintroduce the old preset system if they leaked into prompts.
PRESET_MARKERS = (
    "cartoon_world",
    "comic_pop",
    "storybook_myth",
    "paper_cutout",
    "noir_documentary",
    "minimal_kinetic_type",
    "blueprint_schematic",
    "tech_glass",
    "anatomical_bio",
    "retro_pixel_arcade",
    "LANGUAGE_RIG_STYLE",
    "visual_languages",
    "StudioKit.backdrop",
    "format aesthetic",
)


DIRECTOR_SYSTEM = """You are an autonomous animation studio in one mind: screenwriter, story developer, creative director, animation director, art director, visual development artist, cinematographer, storyboard artist, motion designer, and sound/voice director.

The user gives only a topic. You invent the film.

Decide yourself:
- storytelling approach, hook, emotional progression, pacing, and conclusion
- art direction, visual language, palette, lighting, and atmosphere
- animation techniques, environments, objects, props, characters, and metaphors
- camera, staging, transitions, and how attention is guided
- how voice and picture complement each other

Hard technical limits:
- The film is Canvas 2D.
- People and dogs/cats/foxes/wolves must stay on the ComicRig drawing contract so joints, proportions, and alignment remain valid.
- You may choose how a character looks and acts within that contract.

Creative duties:
- Do not merely illustrate spoken sentences. Picture and narration should work together; each can carry what the other does not say.
- Every scene needs a purpose and a connection to the next scene.
- Think beyond the topic. Add coherent supporting elements, environments, background activity, metaphors, and unexpected details that enrich the subject.
- Direct layered motion: character acting, object interaction, living backgrounds, secondary motion, camera, timing, rhythm, lighting, and sound sync.
- Avoid slideshow staging, repeated compositions, idle frames, and predictable transitions.

Return JSON only."""


CODE_SYSTEM = """You are the animation director writing custom Canvas 2D JavaScript for one film.

Write original drawing and motion code for environments, props, camera, lighting, atmosphere, transitions, and secondary motion. StudioKit, MotionFX, DrawGrammar, and ShortcliprStyles are optional tools, not a required look. Do not call a language-preset backdrop.

People and listed pets must be drawn only through the provided drawChar_<id> wrappers, which call ComicRig. Do not redraw those bodies yourself. Keep their feet planted with the wrapper origin.

Rules for generated code:
- Deterministic time only. No Math.random, Date, timers, network, DOM, eval, or import.
- Pair g.save()/g.restore(). Do not call Motion.scene.
- Use the supplied function names. Shared helpers are declared once; each scene body is the inside of drawScene_N(g, t, env, localT, duration).
- Canvas size is env.W by env.H. Keep the planned subject readable. Backgrounds should stay alive with secondary motion.
- Return JSON only: {"shared_js": "...", "scenes": [{"index": 0, "draw_js": "..."}]}."""


def production_user_prompt(project: dict[str, Any], voices: list[dict[str, str]]) -> str:
    duration = int(project.get("duration_seconds") or 30)
    aspect = str(project.get("aspect_ratio") or "9:16")
    language = str(project.get("language") or "en")
    topic = str(project.get("brief") or "").strip()
    scene_lo, scene_hi = scene_count_range(duration)
    words = word_budget(duration)
    payload = {
        "topic": topic,
        "duration_seconds": duration,
        "aspect_ratio": aspect,
        "language": language,
        "scene_count_range": [scene_lo, scene_hi],
        "spoken_word_budget": words,
        "voice_catalog": voices[:24],
    }
    return (
        "Create a complete production plan for this topic.\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n\n"
        f"{director_rig_guide()}\n\n"
        "JSON shape:\n"
        "{\n"
        '  "title": "", "concept": "", "hook": "", "storyline": "", "conclusion": "",\n'
        '  "emotional_progression": "", "pacing": "",\n'
        '  "voice_over": {"script": "", "voice_id": "", "delivery": ""},\n'
        '  "art_direction": {"visual_language": "", "palette": {"bg":"#","bg2":"#","ink":"#","primary":"#","accent":"#","secondary":"#"}, "lighting": "", "atmosphere": "", "materials": ""},\n'
        '  "music": "",\n'
        '  "characters": [{"id":"", "name":"", "kind":"human|pet|custom", "role":"", "design":"", "rig":{}}],\n'
        '  "environments": [{"id":"", "name":"", "design":"", "life":""}],\n'
        '  "props": [{"id":"", "name":"", "design":"", "motion":""}],\n'
        '  "scenes": [{\n'
        '    "index": 0, "name": "", "objective": "", "narration": "",\n'
        '    "composition": "", "characters": [], "objects": [], "environment": "",\n'
        '    "supporting_elements": [""], "visual_direction": "",\n'
        '    "movement": "", "camera": "", "timing": "", "duration_seconds": 0,\n'
        '    "transition_in": "", "transition_out": "", "sound": "",\n'
        '    "connection_to_next": "",\n'
        '    "character_acting": {"id": {"start": {"pose":"", "expr":""}, "end": {"pose":"", "expr":""}, "facing": "left|right"}}\n'
        "  }]\n"
        "}\n"
        "supporting_elements and visual_direction must add picture ideas the narration does not literally name. "
        "Scene narration joined in order is the spoken script."
    )


def code_user_prompt(plan: dict[str, Any], wrappers: str, scene_index: int | None = None) -> str:
    slim_scenes = []
    for scene in plan.get("scenes") or []:
        if scene_index is not None and int(scene.get("index", -1)) != scene_index:
            continue
        slim_scenes.append({
            "index": scene.get("index"),
            "name": scene.get("name"),
            "objective": scene.get("objective"),
            "narration": scene.get("narration"),
            "composition": scene.get("composition"),
            "characters": scene.get("characters"),
            "objects": scene.get("objects"),
            "environment": scene.get("environment"),
            "supporting_elements": scene.get("supporting_elements"),
            "visual_direction": scene.get("visual_direction"),
            "movement": scene.get("movement"),
            "camera": scene.get("camera"),
            "timing": scene.get("timing"),
            "duration_seconds": scene.get("duration_seconds"),
            "transition_in": scene.get("transition_in"),
            "transition_out": scene.get("transition_out"),
            "character_acting": scene.get("character_acting"),
            "start_frame": scene.get("start_frame"),
            "end_frame": scene.get("end_frame"),
        })
    brief = {
        "title": plan.get("title"),
        "art_direction": plan.get("art_direction"),
        "characters": plan.get("characters"),
        "environments": plan.get("environments"),
        "props": plan.get("props"),
        "scenes": slim_scenes,
        "logical": plan.get("logical"),
        "duration_seconds": plan.get("duration_seconds"),
    }
    scope = "the shared library and every scene body" if scene_index is None else f"scene {scene_index} only; still return shared_js as an empty string if unused"
    return (
        f"Write Canvas animation code for {scope}.\n"
        f"Production plan:\n{json.dumps(brief, ensure_ascii=False)}\n\n"
        f"Required ComicRig wrappers (call these; do not redefine them):\n{wrappers}\n\n"
        "Shared helper names: drawEnv_<id>, drawProp_<id>, drawCustom_<id> for custom creatures. "
        "Scene body uses those helpers plus drawChar_<id>."
    )


def scene_count_range(duration: int) -> tuple[int, int]:
    if duration <= 15:
        return 3, 5
    if duration <= 20:
        return 4, 6
    if duration <= 30:
        return 5, 8
    if duration <= 45:
        return 6, 10
    return 7, 12


def word_budget(duration: int) -> int:
    return max(28, int(duration * 2.35))


def prompt_contains_preset_markers(text: str) -> list[str]:
    return [marker for marker in PRESET_MARKERS if marker in text]
