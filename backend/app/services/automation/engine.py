"""Persistent automation engine: topics, 2D generation, READY publishing."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import asyncpg

from ...core.config import Settings
from ...core.log import get_logger
from ...services.credits import estimate_credits
from ...services.storage import ObjectStorage
from .batches import plan_assignments
from .constants import (
    AUTOMATION_ASPECT_RATIO,
    AUTOMATION_CLIP_TYPE,
    AUTOMATION_NOTIFY_CHANNEL,
    DEFAULT_INTERVAL_MINUTES,
    FAILED_CYCLE_RETRY_SECONDS,
    HEALTH_SLOT,
    PUBLISH_BACKOFF_SECONDS,
    START_RETRY_SECONDS,
    WATCHER_TICK_INTERVAL_SECONDS,
)
from .isolation import (
    IsolationError,
    assert_account_available,
    assert_same_channel,
    backoff_seconds,
    youtube_connected_via_postforme,
)
from .luna import LunaClient
from .postforme import PostForMeClient, PostForMeError
from .schedule import cycle_is_due, interval_minutes, public_scheduler
from .schemas import (
    SchemaError,
    validate_instagram_metadata,
    validate_script,
    validate_topic,
    validate_youtube_metadata,
)
from .youtube import YouTubeError, _category_id

logger = get_logger("shortclipr.automation")

AUTOMATION_OWNER_EMAIL = "automation@shortclipr.internal"


def _json(value: Any) -> str:
    return json.dumps(value, default=str)


def _text(value: Any) -> str:
    return str(value or "").strip()


def _row(row: Any, key: str, default: Any = "") -> Any:
    if row is None:
        return default
    if isinstance(row, dict):
        value = row.get(key, default)
    else:
        try:
            value = row[key]
        except (KeyError, IndexError, TypeError):
            return default
    return default if value is None else value


def _claims_text(topic: Any) -> str:
    value = _row(topic, "factual_claims", [])
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return _text(value)
        value = parsed
    if isinstance(value, list):
        return "; ".join(_text(item) for item in value if _text(item))
    return _text(value)


def build_project_brief(channel: Any, topic: Any, script: dict[str, Any] | None = None) -> str:
    """Build a planner brief from the selected topic and channel fields.

    A channel has no user-typed brief, so topic selection still happens first.
    The existing API worker planner writes the story from this text. `script` is
    ignored; generation no longer waits on a separate Luna script.
    """
    del script
    duration = _row(topic, "proposed_duration", "")
    audience = _text(_row(topic, "target_audience")) or _text(_row(channel, "audience"))
    sections = [
        f"TOPIC: {_text(_row(topic, 'topic'))}",
        f"ANGLE: {_text(_row(topic, 'content_angle'))}",
        f"CATEGORY: {_text(_row(topic, 'category'))}",
        f"AUDIENCE: {audience}",
        f"CHANNEL AUDIENCE: {_text(_row(channel, 'audience'))}",
        f"HOOK: {_text(_row(topic, 'hook'))}",
        f"STORY CONCEPT: {_text(_row(topic, 'story_concept'))}",
        f"NARRATIVE DIRECTION: {_text(_row(topic, 'narrative_direction'))}",
        f"TOPIC VISUAL DIRECTION: {_text(_row(topic, 'visual_direction'))}",
        f"CHANNEL VISUAL DIRECTION: {_text(_row(channel, 'visual_direction'))}",
        f"LANGUAGE: {_text(_row(channel, 'language')) or 'en'}",
        f"DURATION: {duration} seconds" if duration != "" else "",
        "MODE: 2D animation only. Do not use 2.5D, 3D, mixed visual modes, UGC, talking head, live action, or screen recording.",
        f"CHANNEL: {_text(_row(channel, 'name'))}",
        f"NICHE: {_text(_row(channel, 'niche'))}",
        f"TONE: {_text(_row(channel, 'tone'))}",
        f"PERSONALITY: {_text(_row(channel, 'storytelling_personality'))}",
        f"CREATIVE INSTRUCTIONS: {_text(_row(channel, 'creative_instructions'))}",
        f"FACTUAL CLAIMS: {_claims_text(topic)}" if _claims_text(topic) else "",
    ]
    return "\n".join(section for section in sections if section)


def _as_dict(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    return {}


class AutomationEngine:
    def __init__(self, pool: asyncpg.Pool, settings: Settings, storage: ObjectStorage | None = None):
        self.pool = pool
        self.settings = settings
        self.storage = storage
        self.luna = LunaClient(settings)
        self.postforme = PostForMeClient(settings)

    async def ensure_schema_seed(self) -> None:
        exists = await self.pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM pg_class WHERE relname='automation_channels' AND relkind='r')"
        )
        if not exists:
            return
        await self.pool.execute(
            """INSERT INTO automation_social_connections(channel_id, platform)
               SELECT c.id, p.platform FROM automation_channels c
               CROSS JOIN (VALUES ('instagram'),('youtube')) AS p(platform)
               ON CONFLICT (channel_id, platform) DO NOTHING"""
        )

    async def owner_user_id(self) -> UUID:
        row = await self.pool.fetchrow("SELECT id FROM users WHERE email=$1", AUTOMATION_OWNER_EMAIL)
        if row:
            await self._ensure_owner_credits(row["id"])
            return row["id"]
        user_id = uuid4()
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute(
                    """INSERT INTO users(id,email,full_name,plan,subscription_status)
                       VALUES($1,$2,'ShortClipr Automation','studio','active')
                       ON CONFLICT (email) DO NOTHING""",
                    user_id, AUTOMATION_OWNER_EMAIL,
                )
                owner = await connection.fetchval("SELECT id FROM users WHERE email=$1", AUTOMATION_OWNER_EMAIL)
                await self._ensure_owner_credits(owner, connection)
                return owner

    async def _ensure_owner_credits(self, user_id: UUID, connection: asyncpg.Connection | None = None) -> None:
        executor = connection or self.pool
        await executor.execute(
            """INSERT INTO credit_accounts(user_id,total_credits,cycle_started_at,cycle_ends_at)
               VALUES($1, 1000000, date_trunc('month', now()), date_trunc('month', now()) + interval '10 years')
               ON CONFLICT (user_id) DO UPDATE SET
                 total_credits=GREATEST(credit_accounts.total_credits, 1000000),
                 cycle_ends_at=GREATEST(credit_accounts.cycle_ends_at, now() + interval '1 year')""",
            user_id,
        )

    async def dashboard(self) -> dict[str, Any]:
        await self.ensure_schema_seed()
        scheduler = await self.refresh_overdue_scheduler()
        channels = await self.pool.fetch("SELECT * FROM automation_channels ORDER BY slot")
        cards = []
        totals = {"generated": 0, "published": 0, "pending": 0, "failed": 0}
        for channel in channels:
            card = await self.channel_card(channel)
            cards.append(card)
            totals["generated"] += card["generated_count"]
            totals["published"] += card["published_count"]
            totals["pending"] += card["pending_jobs"]
            totals["failed"] += card["failed_jobs"]
        jobs = await self.pool.fetch(
            """SELECT j.*, c.name AS channel_name, c.slot
               FROM automation_generation_jobs j
               JOIN automation_channels c ON c.id=j.channel_id
               ORDER BY j.created_at DESC LIMIT 50"""
        )
        publish = await self.pool.fetch(
            """SELECT p.*, c.name AS channel_name, c.slot
               FROM automation_publish_jobs p
               JOIN automation_channels c ON c.id=p.channel_id
               ORDER BY p.created_at DESC LIMIT 50"""
        )
        workers = await self.available_capacity()
        return {
            "scheduler": public_scheduler(scheduler),
            "channels": cards,
            "totals": totals,
            "generation_jobs": [dict(row) for row in jobs],
            "publish_jobs": [self._public_publish(row) for row in publish],
            "workers": workers,
            "model": self.luna.model,
            "missing_secrets": self.missing_secrets(),
        }

    def missing_secrets(self) -> list[str]:
        missing = []
        if not self.settings.OPENAI_API_KEY:
            missing.append("OPENAI_API_KEY")
        if not self.settings.POSTFORME_API_KEY:
            missing.append("POSTFORME_API_KEY")
        return missing

    async def channel_card(self, channel: asyncpg.Record) -> dict[str, Any]:
        connections = await self.pool.fetch(
            "SELECT * FROM automation_social_connections WHERE channel_id=$1", channel["id"]
        )
        by_platform = {row["platform"]: row for row in connections}
        generated = await self.pool.fetchval(
            "SELECT count(*) FROM automation_videos WHERE channel_id=$1 AND status IN ('ready','publishing','published')",
            channel["id"],
        )
        published = await self.pool.fetchval(
            """SELECT count(*) FROM automation_publish_jobs
               WHERE channel_id=$1 AND status='published'""",
            channel["id"],
        )
        pending = await self.pool.fetchval(
            """SELECT
                 (SELECT count(*) FROM automation_generation_jobs WHERE channel_id=$1 AND status IN ('queued','assigned','running'))
               + (SELECT count(*) FROM automation_publish_jobs WHERE channel_id=$1 AND status IN ('queued','running'))""",
            channel["id"],
        )
        failed = await self.pool.fetchval(
            """SELECT
                 (SELECT count(*) FROM automation_videos WHERE channel_id=$1 AND status='failed')
               + (SELECT count(*) FROM automation_publish_jobs WHERE channel_id=$1 AND status='failed')""",
            channel["id"],
        )
        return {
            **self._public_channel(channel),
            "instagram": self._public_connection(by_platform.get("instagram")),
            "youtube": self._public_connection(by_platform.get("youtube"), platform="youtube"),
            "generated_count": int(generated or 0),
            "published_count": int(published or 0),
            "pending_jobs": int(pending or 0),
            "failed_jobs": int(failed or 0),
        }

    def _public_channel(self, channel: asyncpg.Record) -> dict[str, Any]:
        data = dict(channel)
        data.pop("encrypted_refresh_token", None)
        return data

    def _public_connection(self, row: asyncpg.Record | None, *, platform: str | None = None) -> dict[str, Any]:
        if not row:
            return {"status": "disconnected", "permission_status": "unknown"}
        # Keep leftover Google YouTube rows readable, but show them as disconnected
        # until the channel reconnects through Post for Me.
        if platform == "youtube" and row["encrypted_refresh_token"] and row["status"] == "connected":
            return {
                "status": "disconnected",
                "display_name": None,
                "handle": None,
                "external_account_id": None,
                "permission_status": "unknown",
                "token_expires_at": None,
                "connected_at": None,
                "last_error": row["last_error"],
                "has_refresh_token": False,
            }
        return {
            "status": row["status"],
            "display_name": row["display_name"],
            "handle": row["handle"],
            "external_account_id": row["external_account_id"],
            "permission_status": row["permission_status"],
            "token_expires_at": row["token_expires_at"],
            "connected_at": row["connected_at"],
            "last_error": row["last_error"],
            "has_refresh_token": bool(row["encrypted_refresh_token"]),
        }

    def _public_publish(self, row: asyncpg.Record) -> dict[str, Any]:
        data = dict(row)
        return data

    async def get_channel(self, channel_id: UUID) -> dict[str, Any]:
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", channel_id)
        if not channel:
            raise KeyError("Channel not found")
        card = await self.channel_card(channel)
        topics = await self.pool.fetch(
            "SELECT * FROM automation_topics WHERE channel_id=$1 ORDER BY created_at DESC LIMIT 40",
            channel_id,
        )
        videos = await self.pool.fetch(
            """SELECT v.*, p.status AS project_status, p.output_object, p.narration_script, p.title
               FROM automation_videos v
               LEFT JOIN projects p ON p.id=v.project_id
               WHERE v.channel_id=$1 ORDER BY v.created_at DESC LIMIT 40""",
            channel_id,
        )
        card["topics"] = [dict(row) for row in topics]
        card["videos"] = [self._public_video(row) for row in videos]
        return card

    def _public_video(self, row: asyncpg.Record) -> dict[str, Any]:
        data = dict(row)
        data["script_payload"] = _as_dict(data.get("script_payload"))
        data["instagram_metadata"] = _as_dict(data.get("instagram_metadata"))
        data["youtube_metadata"] = _as_dict(data.get("youtube_metadata"))
        if data.get("project_id"):
            data["preview_url"] = f"/v1/admin/automation/videos/{data['id']}/media"
        return data

    async def update_channel(self, channel_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "name", "niche", "audience", "topics_focus", "topics_avoid", "language",
            "storytelling_personality", "tone", "creative_instructions", "visual_direction",
            "generation_enabled", "instagram_publish_enabled", "youtube_publish_enabled",
            "youtube_privacy", "instagram_share_to_feed", "paused",
        }
        fields = {key: value for key, value in patch.items() if key in allowed}
        if not fields:
            return await self.get_channel(channel_id)
        assignments = ", ".join(f"{key}=${index}" for index, key in enumerate(fields, start=2))
        await self.pool.execute(
            f"UPDATE automation_channels SET {assignments} WHERE id=$1",
            channel_id, *fields.values(),
        )
        return await self.get_channel(channel_id)

    async def update_scheduler(self, patch: dict[str, Any]) -> dict[str, Any]:
        interval = patch.get("interval_minutes")
        paused = patch.get("paused")
        if interval is not None:
            interval = int(interval)
            if interval < 15 or interval > 1440:
                raise ValueError("Interval must be between 15 and 1440 minutes")
            await self.pool.execute(
                "UPDATE automation_scheduler_state SET interval_minutes=$1 WHERE id=1", interval
            )
        if paused is not None:
            await self.pool.execute(
                "UPDATE automation_scheduler_state SET paused=$1 WHERE id=1", bool(paused)
            )
        if patch.get("run_now"):
            await self.pool.execute(
                "UPDATE automation_scheduler_state SET next_run_at=now(), paused=false WHERE id=1"
            )
            return public_scheduler(await self.pool.fetchrow("SELECT * FROM automation_scheduler_state WHERE id=1"))
        return public_scheduler(await self.pool.fetchrow("SELECT * FROM automation_scheduler_state WHERE id=1"))

    async def refresh_overdue_scheduler(self) -> asyncpg.Record | None:
        """Return the saved schedule without consuming a due cycle.

        The dashboard may display the next future cadence slot, but a due
        `next_run_at` must stay due until the watcher tick actually runs it.
        """
        return await self.pool.fetchrow("SELECT * FROM automation_scheduler_state WHERE id=1")

    async def available_capacity(self) -> dict[str, int]:
        render = await self.pool.fetchrow(
            """SELECT COALESCE(sum(capacity),0)::int AS capacity,
                      COALESCE((SELECT count(*) FROM job_attempts
                                WHERE job_class='render' AND status IN ('leased','running')
                                  AND lease_expires_at>now()),0)::int AS assigned
               FROM worker_region_state WHERE job_class='render'"""
        )
        api = await self.pool.fetchrow(
            """SELECT COALESCE(sum(capacity),0)::int AS capacity,
                      COALESCE((SELECT count(*) FROM job_attempts
                                WHERE job_class='api' AND status IN ('leased','running')
                                  AND lease_expires_at>now()),0)::int AS assigned
               FROM worker_region_state WHERE job_class='api'"""
        )
        render_available = max(0, int(render["capacity"] or 0) - int(render["assigned"] or 0)) if render else 0
        api_available = max(0, int(api["capacity"] or 0) - int(api["assigned"] or 0)) if api else 0
        # If worker state is empty (local/dev), keep a conservative default of 2.
        if (render and render["capacity"] == 0) and (api and api["capacity"] == 0):
            available = 2
        else:
            available = min(render_available or api_available, api_available or render_available, 2)
            if available == 0 and (render_available + api_available) == 0:
                available = 0
        queued = await self.pool.fetchval(
            "SELECT count(*) FROM automation_generation_jobs WHERE status IN ('queued','assigned','running')"
        )
        return {
            "available": available,
            "render_available": render_available,
            "api_available": api_available,
            "queued_generation": int(queued or 0),
        }

    async def tick(self, *, force: bool = False) -> dict[str, Any]:
        await self.ensure_schema_seed()
        await self.sync_generation_status()
        await self.process_ready_videos()
        await self.process_publish_queue()
        scheduler = await self.pool.fetchrow("SELECT * FROM automation_scheduler_state WHERE id=1")
        if not scheduler:
            return {"ran": False, "reason": "schema_missing"}
        now = datetime.now(timezone.utc)
        if scheduler["paused"] and not force:
            return {"ran": False, "reason": "paused"}
        if not force and not cycle_is_due(scheduler, now):
            launched = await self.assign_queued_jobs()
            return {"ran": False, "reason": "not_due", "assigned": launched}
        result = await self.run_cycle(force=force)
        interval = interval_minutes(scheduler["interval_minutes"])
        created = result.get("created") or []
        attempted = int(result.get("attempted_channels") or 0)
        failed_channels = int(result.get("failed_channels") or 0)
        all_attempts_failed = attempted > 0 and not created and failed_channels >= attempted
        if all_attempts_failed:
            # Keep last_error. Do not stamp last_success_at. The watcher ticks
            # every 1-10s, so leaving next_run_at due would retry immediately.
            retry_seconds = max(FAILED_CYCLE_RETRY_SECONDS, WATCHER_TICK_INTERVAL_SECONDS + 1)
            await self.pool.execute(
                """UPDATE automation_scheduler_state
                   SET last_run_at=now(),
                       next_run_at=now() + ($1 * interval '1 second')
                   WHERE id=1""",
                retry_seconds,
            )
            result["ok"] = False
            return result
        await self.pool.execute(
            """UPDATE automation_scheduler_state
               SET last_run_at=now(), last_success_at=now(), last_error=NULL,
                   next_run_at=now() + ($1 * interval '1 minute')
               WHERE id=1""",
            interval,
        )
        result["ok"] = True
        return result

    async def run_cycle(self, *, force: bool = False) -> dict[str, Any]:
        channels = await self.pool.fetch(
            """SELECT * FROM automation_channels
               WHERE generation_enabled AND NOT paused
               ORDER BY slot"""
        )
        created = []
        attempted_channels = 0
        failed_channels = 0
        for channel in channels:
            if not force and channel["next_run_at"] and channel["next_run_at"] > datetime.now(timezone.utc):
                continue
            active = await self.pool.fetchval(
                """SELECT 1 FROM automation_videos
                   WHERE channel_id=$1 AND status IN ('queued','generating')""",
                channel["id"],
            )
            if active:
                continue
            attempted_channels += 1
            try:
                video = await self.create_generation_job(channel)
                created.append(video)
            except Exception as error:
                failed_channels += 1
                logger.exception("automation.topic_or_queue_failed")
                await self.pool.execute(
                    "UPDATE automation_scheduler_state SET last_error=$1 WHERE id=1",
                    str(error)[:500],
                )
        assigned = await self.assign_queued_jobs()
        return {
            "ran": True,
            "created": created,
            "assigned": assigned,
            "attempted_channels": attempted_channels,
            "failed_channels": failed_channels,
        }

    async def create_generation_job(self, channel: asyncpg.Record) -> dict[str, Any]:
        history_rows = await self.pool.fetch(
            """SELECT topic FROM automation_topics WHERE channel_id=$1
               ORDER BY created_at DESC LIMIT 80""",
            channel["id"],
        )
        history = [row["topic"] for row in history_rows]
        pending = await self.pool.fetch(
            """SELECT topic FROM automation_topics
               WHERE channel_id=$1 AND status IN ('selected','generating','rejected')""",
            channel["id"],
        )
        history.extend(row["topic"] for row in pending)
        topic = await self.select_topic(channel, history)
        topic_id = uuid4()
        video_id = uuid4()
        from .batches import batch_for_slot
        batch = batch_for_slot(channel["slot"])
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                await connection.execute(
                    """INSERT INTO automation_topics(
                         id,channel_id,topic,category,content_angle,target_audience,hook,story_concept,
                         proposed_duration,narrative_direction,visual_direction,factual_claims,payload,status)
                       VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13::jsonb,'selected')""",
                    topic_id, channel["id"], topic["topic"], topic["category"], topic["content_angle"],
                    topic["target_audience"], topic["hook"], topic["story_concept"], topic["proposed_duration"],
                    topic["narrative_direction"], topic["visual_direction"], _json(topic["factual_claims"]),
                    _json(topic),
                )
                await connection.execute(
                    """INSERT INTO automation_videos(id,channel_id,topic_id,batch_index,status)
                       VALUES($1,$2,$3,$4,'queued')""",
                    video_id, channel["id"], topic_id, batch["index"],
                )
                await connection.execute(
                    """INSERT INTO automation_generation_jobs(channel_id,video_id,batch_index,status)
                       VALUES($1,$2,$3,'queued')""",
                    channel["id"], video_id, batch["index"],
                )
        return {"video_id": str(video_id), "channel_id": str(channel["id"]), "topic": topic["topic"]}

    async def select_topic(self, channel: asyncpg.Record, history: list[str]) -> dict[str, Any]:
        health_rule = ""
        if channel["slot"] == HEALTH_SLOT:
            health_rule = (
                "This is a health channel. Avoid unsupported medical claims, diagnosis, or treatment advice. "
                "List every factual claim that needs verification."
            )
        system = (
            "You select original short-form 2D animation topics. Return JSON only. "
            "Never repeat prior topics. Prefer curiosity, a strong hook, and a fresh angle. "
            "proposed_duration must be a JSON integer from 45 to 60. "
            "Do not return a range, phrase, null, list, or object. "
            "Visuals must be 2D only."
        )
        user = _json({
            "channel_id": str(channel["id"]),
            "name": channel["name"],
            "niche": channel["niche"],
            "audience": channel["audience"],
            "topics_focus": channel["topics_focus"],
            "topics_avoid": channel["topics_avoid"],
            "language": channel["language"],
            "personality": channel["storytelling_personality"],
            "tone": channel["tone"],
            "creative_instructions": channel["creative_instructions"],
            "visual_direction": channel["visual_direction"],
            "history": history[:60],
            "health_rule": health_rule,
            "proposed_duration_rule": "JSON integer 45-60 inclusive, for example 45 or 60",
            "required_fields": [
                "channel_id", "topic", "category", "content_angle", "target_audience", "hook",
                "story_concept", "proposed_duration", "narrative_direction", "visual_direction",
                "factual_claims",
            ],
        })
        return await self.luna.complete_validated(
            system, user,
            lambda payload: validate_topic(payload, channel_id=channel["id"], slot=channel["slot"], history=history),
        )

    async def assign_queued_jobs(self) -> list[dict[str, Any]]:
        capacity = await self.available_capacity()
        available = capacity["available"]
        running = await self.pool.fetch(
            """SELECT c.slot FROM automation_generation_jobs j
               JOIN automation_channels c ON c.id=j.channel_id
               WHERE j.status IN ('assigned','running')"""
        )
        active_slots = {row["slot"] for row in running}
        available = max(0, available - len(active_slots))
        queued = await self.pool.fetch(
            """SELECT j.*, c.slot, c.language, v.topic_id
               FROM automation_generation_jobs j
               JOIN automation_channels c ON c.id=j.channel_id
               JOIN automation_videos v ON v.id=j.video_id
               WHERE j.status='queued' AND j.due_at<=now()
               ORDER BY j.batch_index, c.slot, j.created_at"""
        )
        eligible = [row["slot"] for row in queued]
        planned = plan_assignments(eligible, available if available else 0, active_slots)
        launched = []
        by_slot = {row["slot"]: row for row in queued}
        for item in planned:
            job = by_slot[item["slot"]]
            try:
                started = await self.start_generation(job, item["worker_slot"])
            except Exception as error:
                try:
                    await self._record_start_failure(job, error)
                except Exception:
                    logger.exception("automation.start_failure_record_failed")
                continue
            if started:
                launched.append(started)
        return launched

    async def _record_start_failure(self, job: asyncpg.Record, error: Exception) -> None:
        logger.exception(
            "automation.start_generation_failed",
            extra={"job_id": str(job["id"]), "video_id": str(job["video_id"]), "error": str(error)[:300]},
        )
        await self.pool.execute(
            """UPDATE automation_generation_jobs
               SET last_error=$2, due_at=now() + ($3 * interval '1 second')
               WHERE id=$1 AND status='queued'""",
            job["id"], str(error)[:500], START_RETRY_SECONDS,
        )
        await self.pool.execute(
            "UPDATE automation_scheduler_state SET last_error=$1 WHERE id=1",
            str(error)[:500],
        )

    async def start_generation(self, job: asyncpg.Record, worker_slot: int) -> dict[str, Any] | None:
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", job["channel_id"])
        topic = await self.pool.fetchrow("SELECT * FROM automation_topics WHERE id=$1", job["topic_id"])
        video = await self.pool.fetchrow("SELECT * FROM automation_videos WHERE id=$1", job["video_id"])
        if not channel or not topic or not video:
            return None
        brief = self._brief_from(channel, topic)
        owner_id = await self.owner_user_id()
        duration = int(topic["proposed_duration"])
        credits = estimate_credits(AUTOMATION_CLIP_TYPE, duration, "AI Auto")
        project_id = uuid4()
        attempt_id = uuid4()
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                current = await connection.fetchrow(
                    "SELECT status FROM automation_generation_jobs WHERE id=$1 FOR UPDATE", job["id"]
                )
                if not current or current["status"] != "queued":
                    return None
                await connection.execute(
                    """INSERT INTO projects(
                         id,user_id,title,brief,clip_type,department,language,voice_id,visual_style,
                         duration_seconds,aspect_ratio,status,progress,credits_reserved)
                       VALUES($1,$2,$3,$4,$5,'learn',$6,'ai_auto','AI Auto',$7,$8,'queued',2,$9)""",
                    project_id, owner_id, topic["topic"][:76], brief, AUTOMATION_CLIP_TYPE,
                    channel["language"], duration, AUTOMATION_ASPECT_RATIO, credits,
                )
                await connection.execute(
                    "UPDATE credit_accounts SET reserved_credits=reserved_credits+$2 WHERE user_id=$1",
                    owner_id, credits,
                )
                await connection.execute(
                    """INSERT INTO credit_ledger(user_id,project_id,entry_type,amount,idempotency_key)
                       VALUES($1,$2,'reserve',$3,$4) ON CONFLICT DO NOTHING""",
                    owner_id, project_id, credits, f"project:{project_id}:v0:reserve",
                )
                await connection.execute(
                    "INSERT INTO job_attempts(id,project_id,job_class,status) VALUES($1,$2,'api','ready')",
                    attempt_id, project_id,
                )
                await connection.execute(
                    "INSERT INTO project_events(project_id,event_type,stage,progress) VALUES($1,'queued','api',2)",
                    project_id,
                )
                await connection.execute("SELECT pg_notify('shortclipr_jobs',$1)", str(attempt_id))
                await connection.execute(
                    """UPDATE automation_generation_jobs
                       SET status='running', worker_slot=$2 WHERE id=$1""",
                    job["id"], worker_slot,
                )
                await connection.execute(
                    """UPDATE automation_videos
                       SET status='generating', project_id=$2 WHERE id=$1""",
                    video["id"], project_id,
                )
                await connection.execute(
                    "UPDATE automation_topics SET status='generating' WHERE id=$1", topic["id"]
                )
                await connection.execute(
                    "UPDATE automation_channels SET last_generation_at=now() WHERE id=$1", channel["id"]
                )
        logger.info(
            "automation.generation_started",
            extra={"channel_slot": channel["slot"], "project_id": str(project_id), "video_id": str(video["id"])},
        )
        return {"project_id": str(project_id), "video_id": str(video["id"]), "slot": channel["slot"]}

    async def write_script(self, channel: asyncpg.Record, topic: asyncpg.Record) -> dict[str, Any]:
        system = (
            "You write a 45-60s 2D animated short. JSON only. No filler. "
            "Pick a fitting 2D look for this topic. Never request 2.5D or 3D."
        )
        user = _json({
            "channel": {
                "name": channel["name"], "niche": channel["niche"], "audience": channel["audience"],
                "personality": channel["storytelling_personality"], "tone": channel["tone"],
                "creative_instructions": channel["creative_instructions"],
                "visual_direction": channel["visual_direction"], "language": channel["language"],
            },
            "topic": dict(topic),
            "requirements": {
                "aspect_ratio": "9:16",
                "duration_seconds": topic["proposed_duration"],
                "mode": "2D only",
            },
        })
        duration = int(topic["proposed_duration"])
        return await self.luna.complete_validated(
            system, user, lambda payload: validate_script(payload, duration)
        )

    def _brief_from(self, channel: asyncpg.Record, topic: asyncpg.Record) -> str:
        return build_project_brief(channel, topic)

    async def sync_generation_status(self) -> None:
        rows = await self.pool.fetch(
            """SELECT v.id, v.channel_id, v.topic_id, v.project_id, p.status AS project_status, p.error_message
               FROM automation_videos v
               JOIN projects p ON p.id=v.project_id
               WHERE v.status='generating'"""
        )
        for row in rows:
            if row["project_status"] == "complete":
                await self.mark_ready(row["id"])
            elif row["project_status"] in {"failed", "cancelled"}:
                await self.pool.execute(
                    "UPDATE automation_videos SET status='failed', error_message=$2 WHERE id=$1",
                    row["id"], (row["error_message"] or "Generation failed")[:500],
                )
                await self.pool.execute(
                    "UPDATE automation_generation_jobs SET status='failed', last_error=$2 WHERE video_id=$1",
                    row["id"], (row["error_message"] or "Generation failed")[:500],
                )
                if row["topic_id"]:
                    await self.pool.execute(
                        "UPDATE automation_topics SET status='failed' WHERE id=$1", row["topic_id"]
                    )

    async def mark_ready(self, video_id: UUID) -> None:
        video = await self.pool.fetchrow("SELECT * FROM automation_videos WHERE id=$1", video_id)
        if not video or video["status"] in {"ready", "publishing", "published"}:
            if video and video["status"] == "ready":
                await self.process_ready_video(video_id)
            return
        project = await self.pool.fetchrow("SELECT * FROM projects WHERE id=$1", video["project_id"])
        if not project or project["status"] != "complete" or not project["output_object"]:
            return
        if project["aspect_ratio"] != "9:16" or project["clip_type"] != AUTOMATION_CLIP_TYPE:
            await self.pool.execute(
                "UPDATE automation_videos SET status='failed', error_message=$2 WHERE id=$1",
                video_id, "READY validation failed: video is not a 9:16 2D export",
            )
            return
        await self.pool.execute(
            "UPDATE automation_videos SET status='ready', ready_at=now() WHERE id=$1", video_id
        )
        await self.pool.execute(
            "UPDATE automation_generation_jobs SET status='complete' WHERE video_id=$1", video_id
        )
        if video["topic_id"]:
            await self.pool.execute("UPDATE automation_topics SET status='generated' WHERE id=$1", video["topic_id"])
        await self.pool.execute("SELECT pg_notify($1,$2)", AUTOMATION_NOTIFY_CHANNEL, str(video_id))
        await self.process_ready_video(video_id)

    async def on_project_complete(self, project_id: UUID) -> None:
        video = await self.pool.fetchrow(
            "SELECT id FROM automation_videos WHERE project_id=$1", project_id
        )
        if video:
            await self.mark_ready(video["id"])

    async def process_ready_videos(self) -> None:
        rows = await self.pool.fetch("SELECT id FROM automation_videos WHERE status='ready'")
        for row in rows:
            await self.process_ready_video(row["id"])

    async def process_ready_video(self, video_id: UUID) -> None:
        video = await self.pool.fetchrow("SELECT * FROM automation_videos WHERE id=$1", video_id)
        if not video or video["status"] not in {"ready", "publishing"}:
            return
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", video["channel_id"])
        topic = await self.pool.fetchrow("SELECT * FROM automation_topics WHERE id=$1", video["topic_id"]) if video["topic_id"] else None
        project = await self.pool.fetchrow("SELECT * FROM projects WHERE id=$1", video["project_id"])
        if not channel or not project or project["status"] != "complete":
            return
        try:
            instagram_meta = _as_dict(video["instagram_metadata"])
            youtube_meta = _as_dict(video["youtube_metadata"])
            if not instagram_meta or not youtube_meta:
                instagram_meta, youtube_meta = await self.generate_metadata(channel, topic, project, video)
                await self.pool.execute(
                    """UPDATE automation_videos
                       SET instagram_metadata=$2::jsonb, youtube_metadata=$3::jsonb, status='publishing'
                       WHERE id=$1""",
                    video_id, _json(instagram_meta), _json(youtube_meta),
                )
            await self.enqueue_publish_jobs(channel, video_id)
            await self.process_publish_queue()
        except Exception as error:
            logger.exception("automation.ready_processing_failed")
            await self.pool.execute(
                "UPDATE automation_videos SET error_message=$2 WHERE id=$1",
                video_id, str(error)[:500],
            )

    async def generate_metadata(self, channel, topic, project, video) -> tuple[dict, dict]:
        script = _as_dict(video["script_payload"])
        system_ig = "Write Instagram Reel metadata for this exact video. JSON only. Niche hashtags. No clickbait."
        system_yt = (
            "Write YouTube Shorts metadata for this exact video. JSON only. "
            "Do not copy an Instagram caption. Title must be accurate."
        )
        context = _json({
            "channel": channel["name"], "niche": channel["niche"], "audience": channel["audience"],
            "topic": topic["topic"] if topic else project["title"],
            "hook": topic["hook"] if topic else "",
            "narration": script.get("narration") or project["narration_script"] or project["brief"],
        })
        instagram = await self.luna.complete_validated(system_ig, context, validate_instagram_metadata)
        youtube = await self.luna.complete_validated(
            system_yt, context, lambda payload: validate_youtube_metadata(payload, instagram["caption"])
        )
        return instagram, youtube

    async def enqueue_publish_jobs(self, channel: asyncpg.Record, video_id: UUID) -> None:
        if channel["instagram_publish_enabled"]:
            await self.pool.execute(
                """INSERT INTO automation_publish_jobs(channel_id,video_id,platform,idempotency_key)
                   VALUES($1,$2,'instagram',$3)
                   ON CONFLICT (video_id, platform) DO NOTHING""",
                channel["id"], video_id, f"{video_id}:instagram",
            )
        if channel["youtube_publish_enabled"]:
            await self.pool.execute(
                """INSERT INTO automation_publish_jobs(channel_id,video_id,platform,idempotency_key)
                   VALUES($1,$2,'youtube',$3)
                   ON CONFLICT (video_id, platform) DO NOTHING""",
                channel["id"], video_id, f"{video_id}:youtube",
            )

    async def process_publish_queue(self) -> None:
        jobs = await self.pool.fetch(
            """SELECT * FROM automation_publish_jobs
               WHERE status='queued' AND due_at<=now()
               ORDER BY due_at, created_at LIMIT 10"""
        )
        for job in jobs:
            await self.run_publish_job(job["id"])

    def _provider_post_id(self, job: Any) -> str | None:
        value = job["provider_post_id"] if job is not None else None
        text = str(value or "").strip()
        return text or None

    async def _remember_provider_post(self, job_id: UUID, post_id: str) -> None:
        await self.pool.execute(
            """UPDATE automation_publish_jobs
               SET provider_post_id=$2, provider_request_id=$2
               WHERE id=$1""",
            job_id, post_id,
        )

    async def run_publish_job(self, job_id: UUID, *, manual: bool = False) -> dict[str, Any]:
        async with self.pool.acquire() as connection:
            async with connection.transaction():
                job = await connection.fetchrow(
                    "SELECT * FROM automation_publish_jobs WHERE id=$1 FOR UPDATE", job_id
                )
                if not job:
                    raise KeyError("Publish job not found")
                if job["status"] == "published":
                    return dict(job)
                # A running job already owns this publish. Overlapping ticks must
                # not start a second Post for Me create for the same video.
                if job["status"] == "running":
                    return dict(job)
                if job["status"] not in {"queued", "failed"} and not manual:
                    return dict(job)
                claimed = await connection.fetchrow(
                    """UPDATE automation_publish_jobs
                       SET status='running'
                       WHERE id=$1 AND status IN ('queued','failed')
                       RETURNING *""",
                    job_id,
                )
                if not claimed:
                    current = await connection.fetchrow(
                        "SELECT * FROM automation_publish_jobs WHERE id=$1", job_id
                    )
                    return dict(current or job)
        job = await self.pool.fetchrow("SELECT * FROM automation_publish_jobs WHERE id=$1", job_id)
        video = await self.pool.fetchrow("SELECT * FROM automation_videos WHERE id=$1", job["video_id"])
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", job["channel_id"])
        connection = await self.pool.fetchrow(
            "SELECT * FROM automation_social_connections WHERE channel_id=$1 AND platform=$2",
            job["channel_id"], job["platform"],
        )
        try:
            if not video or not channel or not connection:
                raise IsolationError("Publish job is missing channel assignment")
            assert_same_channel(video["channel_id"], job["channel_id"], connection["channel_id"])
            if video["status"] not in {"ready", "publishing", "published"}:
                raise RuntimeError("Video is not READY")
            if connection["status"] != "connected" or not connection["external_account_id"]:
                raise RuntimeError(f"{job['platform']} is not connected for this channel")
            if job["platform"] == "youtube" and not youtube_connected_via_postforme(connection):
                raise RuntimeError("YouTube is not connected for this channel")
            project = await self.pool.fetchrow("SELECT * FROM projects WHERE id=$1", video["project_id"])
            if not project or not project["output_object"]:
                raise RuntimeError("Final video is missing")
            if job["platform"] == "instagram":
                result = await self._publish_instagram(channel, connection, video, project, job)
            else:
                result = await self._publish_youtube(channel, connection, video, project, job)
            await self.pool.execute(
                """UPDATE automation_publish_jobs
                   SET status='published', provider_post_id=$2, publication_url=$3,
                       provider_request_id=$4, last_error=NULL
                   WHERE id=$1""",
                job_id, result.get("post_id"), result.get("url"), result.get("request_id"),
            )
            await self.pool.execute(
                "UPDATE automation_channels SET last_publish_at=now() WHERE id=$1", channel["id"]
            )
            remaining = await self.pool.fetchval(
                """SELECT count(*) FROM automation_publish_jobs
                   WHERE video_id=$1 AND status <> 'published'""",
                video["id"],
            )
            if remaining == 0:
                await self.pool.execute(
                    "UPDATE automation_videos SET status='published' WHERE id=$1", video["id"]
                )
                if video["topic_id"]:
                    await self.pool.execute(
                        "UPDATE automation_topics SET status='published' WHERE id=$1", video["topic_id"]
                    )
            return {"status": "published", **result}
        except (PostForMeError, YouTubeError, IsolationError, RuntimeError, SchemaError) as error:
            job = await self.pool.fetchrow("SELECT * FROM automation_publish_jobs WHERE id=$1", job_id) or job
            if isinstance(error, (PostForMeError, YouTubeError)):
                retryable = bool(getattr(error, "retryable", False))
            else:
                retryable = isinstance(error, RuntimeError)
            auth = getattr(error, "auth", False)
            confirmed_failed = bool(getattr(error, "confirmed_failed", False))
            attempts = int(job["attempts"] or 0)
            if confirmed_failed:
                await self.pool.execute(
                    "UPDATE automation_publish_jobs SET provider_post_id=NULL WHERE id=$1",
                    job_id,
                )
                job = {**dict(job), "provider_post_id": None}
            awaiting_confirmation = bool(self._provider_post_id(job)) and not confirmed_failed
            if auth:
                await self.pool.execute(
                    """UPDATE automation_social_connections
                       SET status='expired', last_error=$3, permission_status='reauth_required'
                       WHERE channel_id=$1 AND platform=$2""",
                    job["channel_id"], job["platform"], str(error)[:400],
                )
            if awaiting_confirmation and not auth:
                delay = backoff_seconds(max(attempts, 1), PUBLISH_BACKOFF_SECONDS)
                await self.pool.execute(
                    """UPDATE automation_publish_jobs
                       SET status='queued', due_at=now()+($2 * interval '1 second'), last_error=$3
                       WHERE id=$1""",
                    job_id, delay, str(error)[:500],
                )
            elif retryable and attempts < int(job["max_attempts"] or 5) and not auth:
                delay = backoff_seconds(max(attempts, 1), PUBLISH_BACKOFF_SECONDS)
                await self.pool.execute(
                    """UPDATE automation_publish_jobs
                       SET status='queued', due_at=now()+($2 * interval '1 second'), last_error=$3
                       WHERE id=$1""",
                    job_id, delay, str(error)[:500],
                )
            else:
                await self.pool.execute(
                    "UPDATE automation_publish_jobs SET status='failed', last_error=$2 WHERE id=$1",
                    job_id, str(error)[:500],
                )
            logger.warning(
                "automation.publish_failed",
                extra={"job_id": str(job_id), "platform": job["platform"], "error": str(error)[:300]},
            )
            return {"status": "failed", "error": str(error)}

    async def _publish_instagram(self, channel, connection, video, project, job) -> dict[str, Any]:
        existing = self._provider_post_id(job)
        if existing:
            url = await self._confirm_postforme_publish(existing, platform="Instagram")
            return {"post_id": existing, "url": url, "request_id": existing}
        metadata = _as_dict(video["instagram_metadata"])
        caption = metadata.get("caption") or project["title"]
        tags = " ".join(metadata.get("hashtags") or [])
        if tags:
            caption = f"{caption}\n\n{tags}"
        media_url = None
        if self.storage:
            media_url = await self.storage.generate_signed_url(project["output_object"], expiration_minutes=120)
        if not media_url:
            raise RuntimeError("A signed video URL is required for Instagram publishing")
        await self.pool.execute(
            "UPDATE automation_publish_jobs SET attempts=attempts+1 WHERE id=$1",
            job["id"],
        )
        created = await self.postforme.publish_reel(
            account_id=connection["external_account_id"],
            video_url=media_url,
            caption=caption[:2100],
            share_to_feed=bool(channel["instagram_share_to_feed"]),
        )
        post_id = str(created.get("id"))
        await self._remember_provider_post(job["id"], post_id)
        url = created.get("url") or created.get("platform_url")
        if not url:
            url = await self._confirm_postforme_publish(post_id, platform="Instagram")
        return {"post_id": post_id, "url": url, "request_id": post_id}

    async def _confirm_postforme_publish(self, post_id: str, *, platform: str) -> str | None:
        url = None
        results = []
        try:
            results = await self.postforme.get_results(post_id)
        except PostForMeError:
            results = []
        for item in results:
            url = item.get("platform_url") or item.get("url") or url
            status = str(item.get("status") or "").lower()
            if status in {"failed", "error"}:
                raise PostForMeError(
                    item.get("error") or f"{platform} publish failed",
                    retryable=True,
                    confirmed_failed=True,
                )
        if url:
            return url
        post = await self.postforme.get_post(post_id)
        url = post.get("url") or post.get("platform_url")
        status = str(post.get("status") or "").lower()
        if status in {"failed", "error"}:
            raise PostForMeError(
                post.get("error") or f"{platform} publish failed",
                retryable=True,
                confirmed_failed=True,
            )
        if status not in {"published", "success", "completed", "posted"} and not url:
            raise PostForMeError(f"{platform} publish is not confirmed yet", retryable=True)
        return url

    async def _publish_youtube(self, channel, connection, video, project, job) -> dict[str, Any]:
        if not youtube_connected_via_postforme(connection):
            raise RuntimeError("YouTube is not connected for this channel")
        existing = self._provider_post_id(job)
        if existing:
            url = await self._confirm_postforme_publish(existing, platform="YouTube")
            return {"post_id": existing, "url": url, "request_id": existing}
        metadata = _as_dict(video["youtube_metadata"])
        title = metadata.get("title") or project["title"]
        description = metadata.get("description") or title
        hashtags = " ".join(metadata.get("hashtags") or [])
        if hashtags:
            description = f"{description}\n\n{hashtags}"
        media_url = None
        if self.storage:
            media_url = await self.storage.generate_signed_url(project["output_object"], expiration_minutes=120)
        if not media_url:
            raise RuntimeError("A signed video URL is required for YouTube publishing")
        await self.pool.execute(
            "UPDATE automation_publish_jobs SET attempts=attempts+1 WHERE id=$1",
            job["id"],
        )
        created = await self.postforme.publish_youtube(
            account_id=connection["external_account_id"],
            video_url=media_url,
            title=str(title)[:100],
            description=str(description),
            tags=list(metadata.get("tags") or []),
            category_id=_category_id(str(metadata.get("category") or "27")),
            privacy=str(channel["youtube_privacy"] or "public"),
        )
        post_id = str(created.get("id"))
        await self._remember_provider_post(job["id"], post_id)
        url = created.get("url") or created.get("platform_url")
        if not url:
            url = await self._confirm_postforme_publish(post_id, platform="YouTube")
        return {"post_id": post_id, "url": url, "request_id": post_id}

    async def retry_publish(self, job_id: UUID) -> dict[str, Any]:
        job = await self.pool.fetchrow("SELECT * FROM automation_publish_jobs WHERE id=$1", job_id)
        if not job:
            raise KeyError("Publish job not found")
        if job["status"] == "published":
            return dict(job)
        if job["status"] == "running":
            return dict(job)
        await self.pool.execute(
            "UPDATE automation_publish_jobs SET status='queued', due_at=now() WHERE id=$1 AND status <> 'published'",
            job_id,
        )
        return await self.run_publish_job(job_id, manual=True)

    async def manual_publish_video(self, video_id: UUID) -> dict[str, Any]:
        video = await self.pool.fetchrow("SELECT * FROM automation_videos WHERE id=$1", video_id)
        if not video:
            raise KeyError("Video not found")
        if video["status"] not in {"ready", "publishing", "published"}:
            raise RuntimeError("Only READY videos can be published")
        await self.process_ready_video(video_id)
        return await self.get_video(video_id)

    async def get_video(self, video_id: UUID) -> dict[str, Any]:
        row = await self.pool.fetchrow(
            """SELECT v.*, p.status AS project_status, p.output_object, p.narration_script, p.title
               FROM automation_videos v LEFT JOIN projects p ON p.id=v.project_id
               WHERE v.id=$1""",
            video_id,
        )
        if not row:
            raise KeyError("Video not found")
        data = self._public_video(row)
        jobs = await self.pool.fetch("SELECT * FROM automation_publish_jobs WHERE video_id=$1", video_id)
        data["publish_jobs"] = [dict(job) for job in jobs]
        return data

    async def connect_instagram_url(self, channel_id: UUID, redirect_url: str | None) -> dict[str, str]:
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", channel_id)
        if not channel:
            raise KeyError("Channel not found")
        url = await self.postforme.create_auth_url(external_id=str(channel_id), redirect_url=redirect_url)
        await self.pool.execute(
            """UPDATE automation_social_connections
               SET status='pending', last_error=NULL WHERE channel_id=$1 AND platform='instagram'""",
            channel_id,
        )
        return {"url": url}

    async def refresh_instagram_connection(self, channel_id: UUID) -> dict[str, Any]:
        accounts = await self.postforme.list_instagram_accounts(external_id=str(channel_id))
        if not accounts:
            raise RuntimeError("No Instagram account is connected for this channel yet")
        account = accounts[0]
        account_id = str(account.get("id"))
        existing = await self.pool.fetchrow(
            """SELECT channel_id FROM automation_social_connections
               WHERE platform='instagram' AND external_account_id=$1""",
            account_id,
        )
        assert_account_available(existing["channel_id"] if existing else None, channel_id)
        detail = account
        try:
            detail = await self.postforme.get_account(account_id)
        except PostForMeError:
            detail = account
        await self.pool.execute(
            """UPDATE automation_social_connections
               SET status='connected', external_account_id=$2, display_name=$3, handle=$4,
                   permission_status=$5, connected_at=now(), last_error=NULL
               WHERE channel_id=$1 AND platform='instagram'""",
            channel_id, account_id,
            detail.get("name") or detail.get("username") or detail.get("display_name") or "Instagram account",
            detail.get("username") or detail.get("handle") or "",
            detail.get("status") or "connected",
        )
        return await self.get_channel(channel_id)

    async def connect_youtube_url(self, channel_id: UUID, redirect_url: str | None = None) -> dict[str, str]:
        channel = await self.pool.fetchrow("SELECT * FROM automation_channels WHERE id=$1", channel_id)
        if not channel:
            raise KeyError("Channel not found")
        url = await self.postforme.create_youtube_auth_url(external_id=str(channel_id), redirect_url=redirect_url)
        await self.pool.execute(
            """UPDATE automation_social_connections
               SET status='pending', last_error=NULL,
                   encrypted_refresh_token=NULL, encrypted_access_token=NULL, token_expires_at=NULL
               WHERE channel_id=$1 AND platform='youtube'""",
            channel_id,
        )
        return {"url": url}

    async def refresh_youtube_connection(self, channel_id: UUID) -> dict[str, Any]:
        accounts = await self.postforme.list_youtube_accounts(external_id=str(channel_id))
        accounts = [
            item for item in accounts
            if str(item.get("platform") or "youtube") == "youtube"
            and str(item.get("status") or "connected") != "disconnected"
        ]
        if not accounts:
            raise RuntimeError("No YouTube account is connected for this channel yet")
        account = accounts[0]
        account_id = str(account.get("id"))
        existing = await self.pool.fetchrow(
            """SELECT channel_id FROM automation_social_connections
               WHERE platform='youtube' AND external_account_id=$1""",
            account_id,
        )
        assert_account_available(existing["channel_id"] if existing else None, channel_id)
        detail = account
        try:
            detail = await self.postforme.get_account(account_id)
        except PostForMeError:
            detail = account
        user_id = str(detail.get("user_id") or account.get("user_id") or "").strip()
        if user_id:
            # Leftover Google rows stored the YouTube channel id as external_account_id.
            existing_legacy = await self.pool.fetchrow(
                """SELECT channel_id FROM automation_social_connections
                   WHERE platform='youtube' AND channel_id <> $1
                     AND external_account_id=$2""",
                channel_id, user_id,
            )
            assert_account_available(existing_legacy["channel_id"] if existing_legacy else None, channel_id)
        await self.pool.execute(
            """UPDATE automation_social_connections
               SET status='connected', external_account_id=$2, display_name=$3, handle=$4,
                   permission_status=$5, connected_at=now(), last_error=NULL,
                   encrypted_refresh_token=NULL, encrypted_access_token=NULL, token_expires_at=NULL
               WHERE channel_id=$1 AND platform='youtube'""",
            channel_id, account_id,
            detail.get("name") or detail.get("username") or detail.get("display_name") or "YouTube channel",
            detail.get("username") or detail.get("handle") or user_id or "",
            detail.get("status") or "connected",
        )
        return await self.get_channel(channel_id)

    async def disconnect(self, channel_id: UUID, platform: str) -> dict[str, Any]:
        await self.pool.execute(
            """UPDATE automation_social_connections
               SET status='disconnected', external_account_id=NULL, display_name=NULL, handle=NULL,
                   encrypted_refresh_token=NULL, encrypted_access_token=NULL, token_expires_at=NULL,
                   permission_status='unknown', last_error=NULL, connected_at=NULL
               WHERE channel_id=$1 AND platform=$2""",
            channel_id, platform,
        )
        return await self.get_channel(channel_id)
