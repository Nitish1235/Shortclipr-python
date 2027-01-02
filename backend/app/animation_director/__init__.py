"""Autonomous animation director: a parallel 2D generation path.

The existing planner, storytelling, visual-language, automation, and Drawn-by-Code
entry points stay on their current jobs. This package is selected only when a
project uses the director clip type.
"""
from __future__ import annotations

CLIP_TYPE = "Autonomous Animation Director"
ENGINE = "animation-director"
PLAN_VERSION = "autonomous-animation-director-v1"


def is_director(project: dict) -> bool:
    return str(project.get("clip_type") or "") == CLIP_TYPE
