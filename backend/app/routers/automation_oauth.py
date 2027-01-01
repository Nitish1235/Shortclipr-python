"""Legacy Google YouTube callback. Channel connections now return through Post for Me."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse

from ..core.config import Settings, get_settings

router = APIRouter(tags=["automation-oauth"])


@router.get("/v1/automation/youtube/callback")
async def youtube_callback(settings: Settings = Depends(get_settings)):
    frontend = settings.FRONTEND_URL.rstrip("/")
    return RedirectResponse(
        f"{frontend}/admin/automation?provider=youtube&isSuccess=false&error=YouTube+now+connects+through+Post+for+Me"
    )
