"""Validate structured Luna JSON before any generation or publishing work."""

from __future__ import annotations

import json
import re
from typing import Any
from uuid import UUID

from .constants import (
    FORBIDDEN_CLIP_MARKERS,
    HEALTH_SLOT,
    INSTAGRAM_METADATA_FIELDS,
    SCRIPT_REQUIRED_FIELDS,
    TOPIC_REQUIRED_FIELDS,
    YOUTUBE_METADATA_FIELDS,
)


class SchemaError(ValueError):
    pass


def parse_json_object(raw: str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).removesuffix("```").strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise SchemaError("Model output was not valid JSON") from error
    if not isinstance(payload, dict):
        raise SchemaError("Model output must be a JSON object")
    return payload


def _require_text(payload: dict[str, Any], field: str, *, minimum: int = 3) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or len(value.strip()) < minimum:
        raise SchemaError(f"Missing or incomplete field: {field}")
    return value.strip()


def _forbid_3d(text: str) -> None:
    lowered = text.lower()
    for marker in FORBIDDEN_CLIP_MARKERS:
        if marker in lowered:
            raise SchemaError("Automation is 2D only; 2.5D and 3D directions are rejected")


# Unambiguous duration text: a number, optionally followed by a seconds unit.
_DURATION_TEXT = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(?:s|sec|secs|second|seconds)?\s*$",
    re.IGNORECASE,
)


def _duration_number(value: Any) -> float:
    """Accept a JSON number, numeric string, or '52 seconds'-style text.

    Reject ranges, phrases, null, lists, objects, and booleans. Those are the
    values that produced `proposed_duration must be an integer` in production
    when `int()` could not coerce the model reply.
    """
    if isinstance(value, bool) or value is None:
        raise SchemaError("proposed_duration must be an integer")
    if isinstance(value, int):
        return float(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise SchemaError("proposed_duration must be an integer")
        return value
    if isinstance(value, str):
        match = _DURATION_TEXT.fullmatch(value)
        if not match:
            raise SchemaError("proposed_duration must be an integer")
        return float(match.group(1))
    raise SchemaError("proposed_duration must be an integer")


def snap_duration(value: Any) -> int:
    duration = int(_duration_number(value))
    if duration < 45 or duration > 60:
        raise SchemaError("Duration must be between 45 and 60 seconds")
    return 45 if duration < 53 else 60


WEAK_TOPICS = {
    "benefits of exercise",
    "interesting facts",
    "science facts",
    "technology news",
    "health tips",
}


def validate_topic(payload: dict[str, Any], *, channel_id: UUID, slot: int, history: list[str]) -> dict[str, Any]:
    data = parse_json_object(payload)
    for field in TOPIC_REQUIRED_FIELDS:
        if field not in data:
            raise SchemaError(f"Topic JSON missing {field}")
    claimed = str(data.get("channel_id") or "")
    if claimed and claimed != str(channel_id):
        raise SchemaError("Topic channel_id does not match the assigned channel")
    topic = _require_text(data, "topic", minimum=12)
    if topic.lower() in WEAK_TOPICS or topic.lower().startswith("benefits of "):
        raise SchemaError("Topic is too generic")
    history_l = {item.strip().lower() for item in history if item}
    if topic.lower() in history_l:
        raise SchemaError("Topic repeats channel history")
    duration = snap_duration(data.get("proposed_duration"))
    claims = data.get("factual_claims")
    if not isinstance(claims, list):
        raise SchemaError("factual_claims must be a list")
    visual = _require_text(data, "visual_direction", minimum=8)
    _forbid_3d(visual)
    _forbid_3d(_require_text(data, "narrative_direction", minimum=8))
    if slot == HEALTH_SLOT:
        joined = " ".join(str(item) for item in claims).lower() + " " + topic.lower()
        banned = ("cure cancer", "guaranteed to", "doctors hate", "miracle")
        if any(phrase in joined for phrase in banned):
            raise SchemaError("Health topics cannot include unsupported medical claims")
    return {
        "channel_id": str(channel_id),
        "topic": topic,
        "category": _require_text(data, "category"),
        "content_angle": _require_text(data, "content_angle", minimum=8),
        "target_audience": _require_text(data, "target_audience"),
        "hook": _require_text(data, "hook", minimum=8),
        "story_concept": _require_text(data, "story_concept", minimum=12),
        "proposed_duration": duration,
        "narrative_direction": data["narrative_direction"].strip(),
        "visual_direction": visual,
        "factual_claims": [str(item).strip() for item in claims if str(item).strip()],
    }


def validate_script(payload: dict[str, Any], duration_seconds: int) -> dict[str, Any]:
    data = parse_json_object(payload)
    for field in SCRIPT_REQUIRED_FIELDS:
        if field not in data:
            raise SchemaError(f"Script JSON missing {field}")
    narration = _require_text(data, "narration", minimum=40)
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) < 3:
        raise SchemaError("Script needs a scene breakdown with at least 3 scenes")
    style = _require_text(data, "animation_style", minimum=3)
    _forbid_3d(style)
    _forbid_3d(_require_text(data, "visual_instructions", minimum=8))
    snapped = snap_duration(data.get("duration_seconds") or duration_seconds)
    if snapped != duration_seconds:
        snapped = duration_seconds
    subtitles = data.get("subtitles")
    if not isinstance(subtitles, list) or not subtitles:
        raise SchemaError("Subtitle text and timing are required")
    return {
        "hook": _require_text(data, "hook", minimum=8),
        "narration": narration,
        "scenes": scenes,
        "visual_instructions": data["visual_instructions"].strip(),
        "characters": data.get("characters") if isinstance(data.get("characters"), list) else [],
        "objects": data.get("objects") if isinstance(data.get("objects"), list) else [],
        "animation_instructions": _require_text(data, "animation_instructions", minimum=8),
        "dialogue": data.get("dialogue") if isinstance(data.get("dialogue"), list) else [],
        "subtitles": subtitles,
        "ending": _require_text(data, "ending", minimum=8),
        "duration_seconds": snapped,
        "animation_style": style,
    }


def _hashtags(value: Any) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in re.split(r"[\s,]+", value) if part.strip()]
    elif isinstance(value, list):
        items = [str(part).strip() for part in value if str(part).strip()]
    else:
        raise SchemaError("hashtags must be a list")
    cleaned = []
    for item in items:
        tag = item if item.startswith("#") else f"#{item.lstrip('#')}"
        if len(tag) > 2:
            cleaned.append(tag)
    if len(cleaned) < 3:
        raise SchemaError("Need at least 3 niche hashtags")
    return cleaned[:12]


def validate_instagram_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    data = parse_json_object(payload)
    for field in INSTAGRAM_METADATA_FIELDS:
        if field not in data:
            raise SchemaError(f"Instagram metadata missing {field}")
    caption = _require_text(data, "caption", minimum=20)
    if len(caption) > 2100:
        raise SchemaError("Instagram caption is too long")
    return {
        "caption": caption,
        "short_description": _require_text(data, "short_description", minimum=8),
        "hashtags": _hashtags(data.get("hashtags")),
        "cta": str(data.get("cta") or "").strip(),
    }


def validate_youtube_metadata(payload: dict[str, Any], instagram_caption: str | None = None) -> dict[str, Any]:
    data = parse_json_object(payload)
    for field in YOUTUBE_METADATA_FIELDS:
        if field not in data:
            raise SchemaError(f"YouTube metadata missing {field}")
    title = _require_text(data, "title", minimum=8)
    if len(title) > 100:
        title = title[:97] + "..."
    description = _require_text(data, "description", minimum=24)
    if instagram_caption and description.strip() == instagram_caption.strip():
        raise SchemaError("YouTube description must not copy the Instagram caption")
    tags = data.get("tags")
    if not isinstance(tags, list) or len(tags) < 3:
        raise SchemaError("YouTube tags must include at least 3 items")
    return {
        "title": title,
        "description": description,
        "hashtags": _hashtags(data.get("hashtags")),
        "category": _require_text(data, "category"),
        "tags": [str(tag).strip() for tag in tags if str(tag).strip()][:15],
    }
