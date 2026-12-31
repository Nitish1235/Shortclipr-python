"""Internal watcher hooks for the automation scheduler and READY publishing."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ..core.config import Settings, get_settings
from ..db import get_pool
from ..dependencies import internal_request
from ..services.automation.engine import AutomationEngine

router = APIRouter(prefix="/internal/automation", tags=["internal-automation"], dependencies=[Depends(internal_request)])


class ReadyNotice(BaseModel):
    projectId: UUID | None = None
    videoId: UUID | None = None


@router.post("/tick")
async def automation_tick(request: Request, settings: Settings = Depends(get_settings), pool=Depends(get_pool)):
    engine = AutomationEngine(pool, settings, getattr(request.app.state, "storage", None))
    return await engine.tick()


@router.post("/ready")
async def automation_ready(
    payload: ReadyNotice,
    request: Request,
    settings: Settings = Depends(get_settings),
    pool=Depends(get_pool),
):
    engine = AutomationEngine(pool, settings, getattr(request.app.state, "storage", None))
    if payload.videoId:
        await engine.mark_ready(payload.videoId)
    elif payload.projectId:
        await engine.on_project_complete(payload.projectId)
    else:
        await engine.sync_generation_status()
        await engine.process_ready_videos()
        await engine.process_publish_queue()
    return {"ok": True}
