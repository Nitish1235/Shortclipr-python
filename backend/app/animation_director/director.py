"""LLM stages for the autonomous animation director."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from openai import AsyncOpenAI

from app.core.config import LUNA_MODEL, Settings, get_settings
from app.services.voices import catalog_for_prompt

from .compiler import (
    compile_generated_program,
    scene_draws_planned_cast,
    scene_stages_planned_world,
    validate_scene_body,
    validate_shared_js,
    wrappers_for_plan,
)
from .plan import ProductionPlanError, is_cached_director_plan, normalize_production_plan, plan_issues
from .prompts import (
    CODE_SYSTEM,
    DIRECTOR_SYSTEM,
    code_user_prompt,
    production_user_prompt,
    prompt_contains_preset_markers,
    scene_code_prompt,
    shared_code_prompt,
)

logger = logging.getLogger("shortclipr.animation_director")

LLM = Callable[[str, str, str, int], Awaitable[dict]]
CODE_REPAIRS = 2


class DirectorError(RuntimeError):
    """Director planning or coding failed."""


class LunaDirectorClient:
    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        if not settings.OPENAI_API_KEY:
            raise DirectorError("OPENAI_API_KEY is not configured")
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, timeout=240.0, max_retries=1)
        self.reasoning = True

    async def __call__(self, stage: str, system: str, user: str, max_tokens: int) -> dict:
        kwargs: dict[str, Any] = {
            "model": LUNA_MODEL,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": max_tokens,
        }
        last: Exception | None = None
        for _ in range(3):
            if self.reasoning:
                kwargs["reasoning_effort"] = "medium" if stage.startswith("plan") else "low"
            else:
                kwargs.pop("reasoning_effort", None)
            try:
                response = await self.client.chat.completions.create(**kwargs)
            except Exception as err:
                if self.reasoning and "reasoning_effort" in str(err):
                    self.reasoning = False
                    continue
                last = err
                await asyncio.sleep(1.2)
                continue
            choice = response.choices[0] if response.choices else None
            text = (choice.message.content or "") if choice else ""
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError as err:
                last = err
        raise DirectorError(f"{stage} stage failed: {last}")


def assert_prompts_are_preset_free() -> None:
    samples = [
        DIRECTOR_SYSTEM,
        CODE_SYSTEM,
        production_user_prompt({"brief": "How a harbor tide clock works", "duration_seconds": 15, "aspect_ratio": "9:16", "language": "en"}, []),
        code_user_prompt({"title": "Tide", "scenes": [], "art_direction": {}}, "function drawChar_a() {}"),
    ]
    leaked = []
    for sample in samples:
        leaked.extend(prompt_contains_preset_markers(sample))
    if leaked:
        raise DirectorError("Director prompts leaked style presets: " + ", ".join(sorted(set(leaked))))


class AnimationDirector:
    def __init__(self, llm: LLM | None = None, settings: Settings | None = None):
        self.settings = settings
        self.llm = llm

    def _client(self) -> LLM:
        if self.llm is not None:
            return self.llm
        return LunaDirectorClient(self.settings)

    async def build_production_plan(self, project: dict[str, Any]) -> dict[str, Any]:
        assert_prompts_are_preset_free()
        topic = str(project.get("brief") or "").strip()
        if len(topic) < 3:
            raise DirectorError("A topic is required")
        voices = catalog_for_prompt(str(project.get("language") or "en"))
        user = production_user_prompt(project, voices)
        raw = await self._client()("plan", DIRECTOR_SYSTEM, user, 12000)
        try:
            return normalize_production_plan(raw, project)
        except ProductionPlanError as first:
            repair = (
                user
                + "\n\nThe previous plan failed these checks: "
                + str(first)
                + "\nPrevious JSON:\n"
                + json.dumps(raw, ensure_ascii=False)[:12000]
                + "\nReturn a corrected production plan."
            )
            repaired = await self._client()("plan.repair", DIRECTOR_SYSTEM, repair, 12000)
            return normalize_production_plan(repaired, project)

    async def _repair_loop(self, stage: str, prompt: str, tokens: int, check) -> Any:
        last_error: Exception | None = None
        user = prompt
        for attempt in range(CODE_REPAIRS + 1):
            label = stage if attempt == 0 else f"{stage}.repair{attempt}"
            raw = await self._client()(label, CODE_SYSTEM, user, tokens)
            try:
                return check(raw)
            except (TypeError, ValueError, KeyError) as err:
                last_error = err
                logger.warning("director.code_rejected", extra={"stage": label, "error": str(err)[:400]})
                user = (
                    prompt
                    + "\n\nThe previous code failed: "
                    + str(err)
                    + "\nPrevious JSON:\n"
                    + json.dumps(raw, ensure_ascii=False)[:8000]
                    + "\nReturn corrected JSON."
                )
        raise DirectorError(f"{stage} failed after repair: {last_error}")

    async def write_animation_code(self, plan: dict[str, Any]) -> dict[str, Any]:
        wrappers = wrappers_for_plan(plan)

        def check_shared(raw: dict[str, Any]) -> str:
            return validate_shared_js(str(raw.get("shared_js") or ""))

        shared = await self._repair_loop("code.shared", shared_code_prompt(plan, wrappers), 16000, check_shared)
        bodies: list[dict[str, Any]] = []
        for scene in plan["scenes"]:
            index = int(scene["index"])

            def check_scene(raw: dict[str, Any], scene=scene, index=index) -> str:
                body = validate_scene_body(str(raw.get("draw_js") or raw.get("js") or ""), index)
                scene_draws_planned_cast(body, scene, plan.get("characters") or [])
                scene_stages_planned_world(body, scene)
                return body

            body = await self._repair_loop(
                f"code.scene.{index}",
                scene_code_prompt(plan, wrappers, index, shared),
                12000,
                check_scene,
            )
            bodies.append({"index": index, "draw_js": body})
        return compile_generated_program(plan, {"shared_js": shared, "scenes": bodies})

    async def direct(self, project: dict[str, Any], cached_plan: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        if is_cached_director_plan(cached_plan) and not plan_issues(cached_plan):
            plan = cached_plan
        else:
            plan = await self.build_production_plan(project)
        program = await self.write_animation_code(plan)
        return plan, program
