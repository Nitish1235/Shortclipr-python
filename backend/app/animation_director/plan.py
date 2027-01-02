"""Production-plan schema, continuity, and visual-beyond-narration checks."""
from __future__ import annotations

import re
from typing import Any

from app.services.animation_contracts import ASPECT_LOGICAL

from . import ENGINE, PLAN_VERSION
from .prompts import scene_count_range, word_budget
from .rig import normalize_director_character, sanitize_scene_acting

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_WORD = re.compile(r"[a-z0-9']+")

SCENE_FIELDS = (
    "objective",
    "narration",
    "composition",
    "characters",
    "objects",
    "environment",
    "movement",
    "camera",
    "timing",
    "transition_out",
    "sound",
    "connection_to_next",
)


class ProductionPlanError(ValueError):
    """The director plan cannot be produced as specified."""


def _text(value: Any, limit: int = 800) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _hex(value: Any, default: str) -> str:
    raw = str(value or "").strip()
    return raw if _HEX.match(raw) else default


def _tokens(text: str) -> set[str]:
    return {tok for tok in _WORD.findall(text.lower()) if len(tok) > 2}


def visual_goes_beyond_narration(scene: dict[str, Any]) -> bool:
    """True when picture direction adds material the spoken line does not name."""
    narration = _text(scene.get("narration"), 500)
    supporting = scene.get("supporting_elements")
    extras = [str(item).strip() for item in supporting] if isinstance(supporting, list) else []
    extras = [item for item in extras if item]
    visual = " ".join(
        [
            _text(scene.get("visual_direction"), 800),
            _text(scene.get("composition"), 400),
            _text(scene.get("environment"), 200),
            _text(scene.get("movement"), 400),
            " ".join(extras),
        ]
    )
    if not narration or not visual:
        return False
    if extras:
        extra_tokens = _tokens(" ".join(extras) + " " + _text(scene.get("visual_direction"), 800))
        spoken = _tokens(narration)
        if extra_tokens - spoken:
            return True
    visual_tokens = _tokens(visual)
    spoken = _tokens(narration)
    return bool(visual_tokens - spoken) and visual.lower() != narration.lower()


def _palette(raw: Any) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    return {
        "bg": _hex(data.get("bg"), "#1b2430"),
        "bg2": _hex(data.get("bg2"), "#314155"),
        "ink": _hex(data.get("ink"), "#f4efe6"),
        "primary": _hex(data.get("primary"), "#e07a5f"),
        "accent": _hex(data.get("accent"), "#f2cc8f"),
        "secondary": _hex(data.get("secondary"), "#81b29a"),
    }


def _entities(raw: Any, kind: str) -> list[dict[str, Any]]:
    items = raw if isinstance(raw, list) else []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        eid = re.sub(r"[^a-zA-Z0-9_]+", "_", str(item.get("id") or item.get("name") or kind)).strip("_").lower()
        if not eid or eid in seen:
            continue
        seen.add(eid)
        entry = {
            "id": eid,
            "name": _text(item.get("name") or eid, 80),
            "design": _text(item.get("design") or item.get("description"), 500),
        }
        if kind == "environment":
            entry["life"] = _text(item.get("life") or item.get("background_activity"), 400)
        if kind == "prop":
            entry["motion"] = _text(item.get("motion"), 240)
        if kind == "character":
            entry["kind"] = item.get("kind")
            entry["role"] = _text(item.get("role"), 120)
            entry["rig"] = item.get("rig") if isinstance(item.get("rig"), dict) else {}
            entry = normalize_director_character(entry)
        out.append(entry)
    return out


def _id_list(raw: Any) -> list[str]:
    if isinstance(raw, str) and raw.strip():
        return [re.sub(r"[^a-zA-Z0-9_]+", "_", raw).strip("_").lower()]
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        value = item.get("id") if isinstance(item, dict) else item
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", str(value or "")).strip("_").lower()
        if slug:
            out.append(slug)
    return out


def allocate_frames(scenes: list[dict[str, Any]], duration: int) -> None:
    total = duration * 30
    weights = []
    for scene in scenes:
        try:
            seconds = float(scene.get("duration_seconds") or 0)
        except (TypeError, ValueError):
            seconds = 0
        weights.append(seconds if seconds > 0.4 else 1.0)
    weight_sum = sum(weights) or float(len(scenes))
    cursor = 0
    remaining = len(scenes)
    for index, (scene, weight) in enumerate(zip(scenes, weights, strict=True)):
        remaining -= 1
        if index == len(scenes) - 1:
            end = total
        else:
            span = max(24, round(total * (weight / weight_sum)))
            max_end = total - remaining * 24
            end = min(max_end, cursor + span)
            end = max(cursor + 24, end)
        scene["start_frame"] = cursor
        scene["end_frame"] = end
        scene["duration_seconds"] = round((end - cursor) / 30, 3)
        cursor = end
    if scenes:
        scenes[-1]["end_frame"] = total
        scenes[-1]["duration_seconds"] = round((total - scenes[-1]["start_frame"]) / 30, 3)


def normalize_production_plan(raw: dict[str, Any], project: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ProductionPlanError("Production plan must be an object")
    duration = int(project.get("duration_seconds") or raw.get("duration_seconds") or 30)
    aspect = str(project.get("aspect_ratio") or raw.get("aspect_ratio") or "9:16")
    logical = ASPECT_LOGICAL.get(aspect)
    if not logical:
        raise ProductionPlanError(f"Unsupported aspect ratio: {aspect}")

    characters = _entities(raw.get("characters"), "character")
    environments = _entities(raw.get("environments"), "environment")
    props = _entities(raw.get("props"), "prop")
    if not environments:
        environments = [{"id": "main_world", "name": "Main world", "design": _text(raw.get("storyline"), 240), "life": "Background motion continues through the scene."}]

    scenes_in = raw.get("scenes") if isinstance(raw.get("scenes"), list) else []
    lo, hi = scene_count_range(duration)
    scenes: list[dict[str, Any]] = []
    for index, item in enumerate(scenes_in):
        if not isinstance(item, dict):
            continue
        narration = _text(item.get("narration") or item.get("voice_over"), 420)
        scene = {
            "index": index,
            "name": _text(item.get("name") or f"Scene {index + 1}", 80),
            "objective": _text(item.get("objective") or item.get("purpose"), 280),
            "narration": narration,
            "composition": _text(item.get("composition"), 400),
            "characters": _id_list(item.get("characters")),
            "objects": _id_list(item.get("objects") or item.get("props")),
            "environment": (_id_list([item.get("environment")]) or [environments[0]["id"]])[0],
            "supporting_elements": [
                _text(value, 160) for value in (item.get("supporting_elements") or []) if _text(value, 160)
            ][:8],
            "visual_direction": _text(item.get("visual_direction") or item.get("picture"), 800),
            "movement": _text(item.get("movement"), 500),
            "camera": _text(item.get("camera"), 280),
            "timing": _text(item.get("timing"), 240),
            "duration_seconds": item.get("duration_seconds") or 0,
            "transition_in": _text(item.get("transition_in") or "continue", 80),
            "transition_out": _text(item.get("transition_out") or "carry", 80),
            "sound": _text(item.get("sound"), 240),
            "connection_to_next": _text(item.get("connection_to_next"), 280),
        }
        scene["character_acting"] = sanitize_scene_acting(item, scene["characters"] or [c["id"] for c in characters])
        scenes.append(scene)

    if len(scenes) < lo:
        raise ProductionPlanError(f"Need at least {lo} scenes for a {duration}s film")
    if len(scenes) > hi:
        scenes = scenes[:hi]
        for index, scene in enumerate(scenes):
            scene["index"] = index

    narration = _text((raw.get("voice_over") or {}).get("script") if isinstance(raw.get("voice_over"), dict) else "", 2400)
    joined = " ".join(scene["narration"] for scene in scenes if scene["narration"]).strip()
    if not narration:
        narration = joined
    if not narration:
        raise ProductionPlanError("Production plan is missing a voice-over script")

    art = raw.get("art_direction") if isinstance(raw.get("art_direction"), dict) else {}
    voice = raw.get("voice_over") if isinstance(raw.get("voice_over"), dict) else {}
    plan = {
        "engine": ENGINE,
        "planner_version": PLAN_VERSION,
        "title": _text(raw.get("title") or project.get("brief") or "Untitled", 76),
        "concept": _text(raw.get("concept"), 400),
        "hook": _text(raw.get("hook"), 280),
        "storyline": _text(raw.get("storyline"), 800),
        "conclusion": _text(raw.get("conclusion"), 400),
        "emotional_progression": _text(raw.get("emotional_progression"), 400),
        "pacing": _text(raw.get("pacing"), 240),
        "narration": narration,
        "voice_over": {
            "script": narration,
            "voice_id": _text(voice.get("voice_id") or project.get("voice_id") or "ai_auto", 80),
            "delivery": _text(voice.get("delivery"), 240),
        },
        "art_direction": {
            "visual_language": _text(art.get("visual_language") or art.get("look"), 400),
            "palette": _palette(art.get("palette")),
            "lighting": _text(art.get("lighting"), 240),
            "atmosphere": _text(art.get("atmosphere"), 240),
            "materials": _text(art.get("materials"), 240),
        },
        "music": _text(raw.get("music") or "cinematic", 40),
        "characters": characters,
        "environments": environments,
        "props": props,
        "scenes": scenes,
        "duration_seconds": duration,
        "aspect_ratio": aspect,
        "logical": logical,
        "topic": _text(project.get("brief"), 1600),
    }
    allocate_frames(plan["scenes"], duration)
    issues = plan_issues(plan)
    if issues:
        raise ProductionPlanError("; ".join(issues[:8]))
    return plan


def plan_issues(plan: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    scenes = plan.get("scenes") if isinstance(plan.get("scenes"), list) else []
    if not scenes:
        return ["Production plan has no scenes"]
    spoken = 0
    for index, scene in enumerate(scenes):
        for field in SCENE_FIELDS:
            value = scene.get(field)
            if field in {"characters", "objects"}:
                continue
            if field == "connection_to_next" and index == len(scenes) - 1:
                continue
            if not value:
                issues.append(f"Scene {index} is missing {field}")
        if not scene.get("visual_direction") and not scene.get("supporting_elements"):
            issues.append(f"Scene {index} needs visual direction beyond the spoken line")
        elif not visual_goes_beyond_narration(scene):
            issues.append(f"Scene {index} picture only repeats the narration")
        spoken += len(str(scene.get("narration") or "").split())
        if index < len(scenes) - 1 and not scene.get("connection_to_next"):
            issues.append(f"Scene {index} does not connect to the next scene")
    budget = word_budget(int(plan.get("duration_seconds") or 30))
    if spoken and spoken > budget * 1.55:
        issues.append("Spoken script is too long for the duration")
    if not _text(plan.get("concept")):
        issues.append("Missing central concept")
    if not _text(plan.get("hook")):
        issues.append("Missing hook")
    return issues


def is_cached_director_plan(value: Any) -> bool:
    return isinstance(value, dict) and value.get("engine") == ENGINE and isinstance(value.get("scenes"), list)


def soundtrack_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Adapt a director plan to the existing soundtrack builder."""
    scenes = []
    for scene in plan.get("scenes") or []:
        scenes.append({
            **scene,
            "narration_beat": scene.get("narration"),
            "visual_description": " ".join(
                [
                    str(scene.get("visual_direction") or ""),
                    str(scene.get("movement") or ""),
                    " ".join(scene.get("supporting_elements") or []),
                ]
            ),
            "story_role": "hook" if scene.get("index") == 0 else ("payoff" if scene.get("index") == len(plan["scenes"]) - 1 else "setup"),
            "transition_out": scene.get("transition_out") or "cut",
        })
    return {
        "scenes": scenes,
        "visual_bible": {"environments": plan.get("environments") or []},
        "music": plan.get("music") or "cinematic",
        "content_mode": "story",
    }
