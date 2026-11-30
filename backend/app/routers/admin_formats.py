"""Admin endpoints for viewing, editing, and resetting Visual Format prompts."""
from __future__ import annotations

from datetime import datetime

import asyncpg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from ..db import get_pool
from ..dependencies import CurrentUser, admin_user
from ..models.schemas import ApiModel
from ..services.video_formats import (
    PROMPT_PLACEHOLDERS,
    list_admin_format_prompts,
    reset_admin_format_prompt,
    upsert_admin_format_prompt,
)

router = APIRouter(prefix="/v1/admin/format-prompts", tags=["admin-format-prompts"])


class FormatPromptUpdateRequest(ApiModel):
    aesthetic_direction: str = Field(default="", max_length=6000)
    story_prompt_addon: str = Field(default="", max_length=6000)
    coder_prompt_addon: str = Field(default="", max_length=6000)


class FormatPromptItem(ApiModel):
    format_id: str
    name: str
    style_id: str
    department: str
    aesthetic_direction: str
    default_aesthetic_direction: str
    story_prompt_addon: str = ""
    coder_prompt_addon: str = ""
    is_customized: bool = False
    updated_by: str | None = None
    updated_at: datetime | None = None


class FormatPromptPlaceholder(ApiModel):
    token: str
    description: str


class FormatPromptsListResponse(ApiModel):
    formats: list[FormatPromptItem]
    placeholders: list[FormatPromptPlaceholder]


@router.get("", response_model=FormatPromptsListResponse)
async def get_format_prompts(
    _: CurrentUser = Depends(admin_user),
    pool: asyncpg.Pool = Depends(get_pool),
):
    formats = await list_admin_format_prompts(pool)
    return {"formats": formats, "placeholders": list(PROMPT_PLACEHOLDERS)}


@router.put("/{format_id}", response_model=FormatPromptItem)
async def update_format_prompt(
    format_id: str,
    payload: FormatPromptUpdateRequest,
    user: CurrentUser = Depends(admin_user),
    pool: asyncpg.Pool = Depends(get_pool),
):
    try:
        return await upsert_admin_format_prompt(
            pool,
            format_id,
            aesthetic_direction=payload.aesthetic_direction,
            story_prompt_addon=payload.story_prompt_addon,
            coder_prompt_addon=payload.coder_prompt_addon,
            updated_by=user.email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{format_id}", response_model=FormatPromptItem)
async def delete_format_prompt_override(
    format_id: str,
    _: CurrentUser = Depends(admin_user),
    pool: asyncpg.Pool = Depends(get_pool),
):
    try:
        return await reset_admin_format_prompt(pool, format_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
