"""Structured gpt-6-luna calls for topic, script, and platform metadata."""

from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from ...core.config import LUNA_MODEL, Settings
from ...core.log import get_logger
from .constants import MAX_TOPIC_RETRIES
from .schemas import SchemaError, parse_json_object

logger = get_logger("shortclipr.automation.luna")


class LunaClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model = LUNA_MODEL
        self.client = (
            AsyncOpenAI(api_key=settings.OPENAI_API_KEY, timeout=90.0, max_retries=0)
            if settings.OPENAI_API_KEY
            else None
        )

    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        if not self.client:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        response = await self.client.chat.completions.create(
            model=self.model,
            reasoning_effort=self.settings.OPENAI_REASONING_EFFORT_LUNA or "none",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        content = response.choices[0].message.content or "{}"
        return parse_json_object(content)

    async def complete_validated(self, system: str, user: str, validator, retries: int = MAX_TOPIC_RETRIES):
        last_error: Exception | None = None
        prompt = user
        for attempt in range(1, retries + 1):
            try:
                payload = await self.complete_json(system, prompt)
                return validator(payload)
            except (SchemaError, RuntimeError, json.JSONDecodeError) as error:
                last_error = error
                logger.warning(
                    "automation.luna_retry",
                    extra={"attempt": attempt, "error": str(error)[:300], "model": self.model},
                )
                prompt = (
                    f"{user}\n\nThe previous JSON was rejected: {error}. "
                    "Return a complete valid JSON object only."
                )
        raise SchemaError(str(last_error) if last_error else "Model output failed validation")
