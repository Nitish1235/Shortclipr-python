"""OAuth return handlers for YouTube channel connections."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from ..core.config import Settings, get_settings
from ..db import get_pool
from ..services.automation.engine import AutomationEngine
from ..services.automation.isolation import IsolationError
from ..services.automation.youtube import YouTubeError, exchange_code

router = APIRouter(tags=["automation-oauth"])


@router.get("/v1/automation/youtube/callback")
async def youtube_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
    pool=Depends(get_pool),
):
    frontend = settings.FRONTEND_URL.rstrip("/")
    if error or not code or not state:
        return RedirectResponse(f"{frontend}/admin/automation?youtube=error")
    try:
        channel_id = UUID(state)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid OAuth state") from None
    engine = AutomationEngine(pool, settings, request.app.state.storage)
    try:
        tokens = await exchange_code(settings, code)
        await engine.save_youtube_connection(channel_id, tokens)
    except (YouTubeError, IsolationError, KeyError):
        return RedirectResponse(f"{frontend}/admin/automation?youtube=error")
    return RedirectResponse(f"{frontend}/admin/automation?youtube=connected")
