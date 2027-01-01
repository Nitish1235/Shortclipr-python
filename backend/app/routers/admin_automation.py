"""Admin-only control plane for the five-channel 2D automation studio."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from ..core.config import Settings, get_settings
from ..db import get_pool
from ..dependencies import CurrentUser, admin_user
from ..services.automation.engine import AutomationEngine
from ..services.automation.isolation import IsolationError
from ..services.storage import ObjectStorage

router = APIRouter(prefix="/v1/admin/automation", tags=["admin-automation"])


class ChannelPatch(BaseModel):
    name: str | None = None
    niche: str | None = None
    audience: str | None = None
    topics_focus: str | None = Field(default=None, alias="topicsFocus")
    topics_avoid: str | None = Field(default=None, alias="topicsAvoid")
    language: str | None = None
    storytelling_personality: str | None = Field(default=None, alias="storytellingPersonality")
    tone: str | None = None
    creative_instructions: str | None = Field(default=None, alias="creativeInstructions")
    visual_direction: str | None = Field(default=None, alias="visualDirection")
    generation_enabled: bool | None = Field(default=None, alias="generationEnabled")
    instagram_publish_enabled: bool | None = Field(default=None, alias="instagramPublishEnabled")
    youtube_publish_enabled: bool | None = Field(default=None, alias="youtubePublishEnabled")
    youtube_privacy: str | None = Field(default=None, alias="youtubePrivacy")
    instagram_share_to_feed: bool | None = Field(default=None, alias="instagramShareToFeed")
    paused: bool | None = None

    model_config = {"populate_by_name": True}


class SchedulerPatch(BaseModel):
    interval_minutes: int | None = Field(default=None, alias="intervalMinutes")
    paused: bool | None = None
    run_now: bool | None = Field(default=None, alias="runNow")

    model_config = {"populate_by_name": True}


def engine_for(request: Request, settings: Settings) -> AutomationEngine:
    return AutomationEngine(request.app.state.db, settings, request.app.state.storage)


@router.get("/dashboard")
async def dashboard(
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
    pool=Depends(get_pool),
):
    try:
        return await engine_for(request, settings).dashboard()
    except Exception as error:
        if "automation_channels" in str(error):
            raise HTTPException(status_code=503, detail="Automation schema is missing — run migration 0020") from error
        raise


@router.get("/channels/{channel_id}")
async def get_channel(
    channel_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).get_channel(channel_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Channel not found") from None


@router.patch("/channels/{channel_id}")
async def patch_channel(
    channel_id: UUID,
    payload: ChannelPatch,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    data = payload.model_dump(exclude_none=True)
    try:
        return await engine_for(request, settings).update_channel(channel_id, data)
    except KeyError:
        raise HTTPException(status_code=404, detail="Channel not found") from None


@router.patch("/scheduler")
async def patch_scheduler(
    payload: SchedulerPatch,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).update_scheduler(payload.model_dump(exclude_none=True))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/scheduler/run")
async def run_scheduler(
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    return await engine_for(request, settings).tick(force=True)


@router.post("/channels/{channel_id}/instagram/connect")
async def connect_instagram(
    channel_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).connect_instagram_url(channel_id, None)
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/channels/{channel_id}/instagram/refresh")
async def refresh_instagram(
    channel_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).refresh_instagram_connection(channel_id)
    except (IsolationError, RuntimeError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/channels/{channel_id}/youtube/connect")
async def connect_youtube(
    channel_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).connect_youtube_url(channel_id, None)
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/channels/{channel_id}/youtube/refresh")
async def refresh_youtube(
    channel_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).refresh_youtube_connection(channel_id)
    except (IsolationError, RuntimeError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/channels/{channel_id}/{platform}/disconnect")
async def disconnect_platform(
    channel_id: UUID,
    platform: str,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    if platform not in {"instagram", "youtube"}:
        raise HTTPException(status_code=400, detail="Unknown platform")
    return await engine_for(request, settings).disconnect(channel_id, platform)


@router.post("/publish-jobs/{job_id}/retry")
async def retry_publish(
    job_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).retry_publish(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Publish job not found") from None


@router.post("/videos/{video_id}/publish")
async def manual_publish(
    video_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    settings: Settings = Depends(get_settings),
):
    try:
        return await engine_for(request, settings).manual_publish_video(video_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Video not found") from None
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/videos/{video_id}/media")
async def video_media(
    video_id: UUID,
    request: Request,
    _: CurrentUser = Depends(admin_user),
    pool=Depends(get_pool),
):
    row = await pool.fetchrow(
        """SELECT p.output_object FROM automation_videos v
           JOIN projects p ON p.id=v.project_id WHERE v.id=$1""",
        video_id,
    )
    if not row or not row["output_object"]:
        raise HTTPException(status_code=409, detail="The final video is not ready yet")
    storage: ObjectStorage = request.app.state.storage
    signed = await storage.generate_signed_url(row["output_object"], expiration_minutes=30)
    if signed:
        return RedirectResponse(url=signed, status_code=307)
    content_type, size = await storage.private_object_info(row["output_object"])
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=120"}
    if size is not None:
        headers["Content-Length"] = str(size)
    return StreamingResponse(storage.stream_private(row["output_object"]), media_type=content_type, headers=headers)
