"""LLM stages for the autonomous animation director."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from openai import AsyncOpenAI

from app.core.config import LUNA_MODEL, Settings, get_settings
from app.services.voices import catalog_for_prompt

from .compiler import compile_fallback_program, compile_generated_program, wrappers_for_plan
from .plan import ProductionPlanError, is_cached_director_plan, normalize_production_plan, plan_issues
from .prompts import CODE_SYSTEM, DIRECTOR_SYSTEM, code_user_prompt, production_user_prompt, prompt_contains_preset_markers

logger = logging.getLogger("shortclipr.animation_director")

LLM = Callable[[str, str, str, int], Awaitable[dict]]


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

    async def write_animation_code(self, plan: dict[str, Any]) -> dict[str, Any]:
        wrappers = wrappers_for_plan(plan)
        user = code_user_prompt(plan, wrappers)
        raw = await self._client()("code", CODE_SYSTEM, user, 24000)
        try:
            return compile_generated_program(plan, raw)
        except (TypeError, ValueError, KeyError) as first:
            logger.warning("director.code_rejected", extra={"error": str(first)[:400]})
            repair = (
                user
                + "\n\nThe previous code failed: "
                + str(first)
                + "\nReturn corrected JSON with shared_js and scene draw_js."
            )
            try:
                repaired = await self._client()("code.repair", CODE_SYSTEM, repair, 24000)
                return compile_generated_program(plan, repaired)
            except Exception as second:
                logger.warning("director.code_fallback", extra={"error": str(second)[:400]})
                return compile_fallback_program(plan)

    async def direct(self, project: dict[str, Any], cached_plan: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        if is_cached_director_plan(cached_plan) and not plan_issues(cached_plan):
            plan = cached_plan
        else:
            plan = await self.build_production_plan(project)
        try:
            program = await self.write_animation_code(plan)
        except DirectorError:
            program = compile_fallback_program(plan)
        return plan, program
