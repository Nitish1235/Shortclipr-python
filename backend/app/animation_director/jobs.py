"""Adapters between the animation director and the shared job pipeline."""
from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import LUNA_MODEL
from app.services.deepseek_animation import DeepSeekAnimationCompiler
from app.services.film_sound import soundtrack_for_plan

from . import ENGINE
from .compiler import compile_fallback_program
from .director import AnimationDirector
from .plan import is_cached_director_plan, soundtrack_plan

logger = logging.getLogger("shortclipr.animation_director")


def _load(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


async def plan_job(
    project: dict,
    artifacts: dict,
    storage,
    synthesize_and_upload,
    save,
    progress,
    speech=None,
    director: AnimationDirector | None = None,
) -> tuple[dict, dict, list[dict], str, str]:
    del storage, speech
    cached_plan = _load(artifacts.get("story_plan"))
    cached_program = _load(artifacts.get("animation_program"))
    director = director or AnimationDirector()

    if is_cached_director_plan(cached_plan):
        plan = cached_plan
        logger.info("director.plan_reused")
    else:
        await progress(16)
        plan = await director.build_production_plan(project)
        await save(story_plan=json.dumps(plan))
        await progress(28)

    if artifacts.get("audio_object") and artifacts.get("timestamps_object"):
        audio_object = artifacts["audio_object"]
        timestamps_object = artifacts["timestamps_object"]
    else:
        voice_id = (plan.get("voice_over") or {}).get("voice_id") or project.get("voice_id")
        audio_object, timestamps_object, _raw = await synthesize_and_upload({
            "narration": plan["narration"],
            "voice_id": voice_id,
        })
    await progress(36)

    reused = (
        isinstance(cached_program, dict)
        and cached_program.get("engine") == ENGINE
        and isinstance(cached_program.get("scene_js"), str)
        and cached_program.get("scene_js")
    )
    if reused:
        program = cached_program
        try:
            DeepSeekAnimationCompiler.validate_compiled_program(program)
        except (TypeError, ValueError, KeyError, IndexError):
            reused = False
    if not reused:
        try:
            program = await director.write_animation_code(plan)
        except Exception:
            logger.warning("director.coding_failed_using_fallback", exc_info=True)
            program = compile_fallback_program(plan)
        program["soundtrack"] = soundtrack_for_plan(
            soundtrack_plan(plan),
            float(project["duration_seconds"]),
            f"{project.get('id')}:{plan.get('title') or ''}",
        )
        await save(story_plan=json.dumps(plan), animation_program=json.dumps(program))
    elif not program.get("soundtrack"):
        program["soundtrack"] = soundtrack_for_plan(
            soundtrack_plan(plan),
            float(project["duration_seconds"]),
            f"{project.get('id')}:{plan.get('title') or ''}",
        )

    await progress(46)
    total_frames = int(project["duration_seconds"]) * 30
    scenes = [{
        "index": 0,
        "start_frame": 0,
        "end_frame": total_frames,
        "complexity": "heavy",
        "assigned_model": LUNA_MODEL,
        **program,
        "scene_js": program["scene_js"],
        "style": program.get("style", "director"),
    }]
    return plan, program, scenes, audio_object, timestamps_object
