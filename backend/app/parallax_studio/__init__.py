"""Parallax Studio: a data-driven 2.5D animation engine with its own prompt system."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOCAB = json.loads((ROOT / "vocabulary.json").read_text(encoding="utf-8"))
CLIP_TYPE = "Parallax Studio"
ENGINE = "parallax-studio"


def is_parallax(project: dict) -> bool:
    return str(project.get("clip_type") or "") == CLIP_TYPE


STORY_MODES = ("auto", "narrative", "dialogue", "montage")


def parse_options(visual_style: str | None) -> dict:
    """Read the studio options stored in the project's visual_style field."""
    raw: dict[str, str] = {}
    for part in str(visual_style or "").split("|")[1:]:
        key, _, value = part.partition(":")
        raw[key.strip()] = value.strip()
    fmt = raw.get("format", "auto")
    look = raw.get("look", "auto")
    story = raw.get("story", "auto")
    palette = raw.get("palette", "auto")
    return {
        "format": fmt if fmt in VOCAB["formats"] else "auto",
        "look": look if look in VOCAB["looks"] else "auto",
        "palette": palette if palette in VOCAB["palettes"] else "auto",
        "story": story if story in STORY_MODES else "auto",
        "captions": raw.get("captions", "on") != "off",
        "sound": raw.get("sound", "on") != "off",
    }
