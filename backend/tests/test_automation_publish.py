import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.core.config import Settings
from app.services.automation.engine import AutomationEngine


class FakeStorage:
    async def generate_signed_url(self, *_args, **_kwargs):
        return "https://cdn.example.test/automation.mp4"


class FakePostForMe:
    def __init__(self):
        self.create_calls = 0
        self.confirm_calls = 0
        self.posts: dict[str, dict] = {}
        self.confirm_mode = "pending"

    async def publish_youtube(self, **_kwargs):
        self.create_calls += 1
        post_id = f"pfm_post_{self.create_calls}"
        self.posts[post_id] = {"id": post_id, "status": "processing"}
        return {"id": post_id}

    async def publish_reel(self, **_kwargs):
        return await self.publish_youtube()

    async def get_results(self, post_id: str):
        self.confirm_calls += 1
        post = self.posts[post_id]
        if self.confirm_mode == "published":
            return [{"status": "published", "platform_url": f"https://youtube.example.test/{post_id}"}]
        if self.confirm_mode == "failed":
            return [{"status": "failed", "error": "YouTube rejected the upload"}]
        return [{"status": "processing"}]

    async def get_post(self, post_id: str):
        return dict(self.posts[post_id])


class _Txn:
    def __init__(self, pool):
        self.pool = pool

    async def __aenter__(self):
        await self.pool.lock.acquire()
        return self.pool

    async def __aexit__(self, *_args):
        self.pool.lock.release()
        return False


class _Acquire:
    def __init__(self, pool):
        self.pool = pool

    async def __aenter__(self):
        return self.pool

    async def __aexit__(self, *_args):
        return False


class FakePublishPool:
    def __init__(self, channel, video, project, connection, job):
        self.channel = channel
        self.video = video
        self.project = project
        self.connection = connection
        self.job = job
        self.lock = asyncio.Lock()
        self.executed = []

    def acquire(self):
        return _Acquire(self)

    def transaction(self):
        return _Txn(self)

    def _job_row(self):
        return dict(self.job)

    async def fetchrow(self, query, *args):
        sql = " ".join(query.split())
        if "UPDATE automation_publish_jobs" in sql and "RETURNING" in sql:
            if args and args[0] != self.job["id"]:
                return None
            if self.job["status"] in {"queued", "failed"}:
                self.job["status"] = "running"
                return self._job_row()
            return None
        if "FROM automation_publish_jobs WHERE id=" in sql:
            if args and args[0] != self.job["id"]:
                return None
            return self._job_row()
        if "FROM automation_videos WHERE id=" in sql:
            return dict(self.video)
        if "FROM automation_channels WHERE id=" in sql:
            return dict(self.channel)
        if "FROM automation_social_connections" in sql:
            return dict(self.connection)
        if "FROM projects WHERE id=" in sql:
            return dict(self.project)
        return None

    async def fetch(self, query, *_args):
        sql = " ".join(query.split())
        if "FROM automation_publish_jobs" in sql and "status='queued'" in sql:
            due = self.job["due_at"]
            if self.job["status"] == "queued" and due <= datetime.now(timezone.utc):
                return [self._job_row()]
            return []
        return []

    async def fetchval(self, query, *_args):
        sql = " ".join(query.split())
        if "FROM automation_publish_jobs" in sql and "status <> 'published'" in sql:
            return 0 if self.job["status"] == "published" else 1
        return 0

    async def execute(self, query, *args):
        sql = " ".join(query.split())
        compact = sql.replace(" ", "")
        self.executed.append((sql, args))
        if "SET status='published'" in sql:
            self.job["status"] = "published"
            if len(args) > 1:
                self.job["provider_post_id"] = args[1]
            if len(args) > 2:
                self.job["publication_url"] = args[2]
            self.video["status"] = "published"
            return
        if "SET status='running'" in sql:
            self.job["status"] = "running"
            return
        if "attempts=attempts+1" in compact:
            self.job["attempts"] = int(self.job.get("attempts") or 0) + 1
            return
        if "provider_post_id=NULL" in compact:
            self.job["provider_post_id"] = None
            return
        if "SETprovider_post_id=$2" in compact:
            self.job["provider_post_id"] = args[1]
            return
        if "SET status='queued'" in sql:
            self.job["status"] = "queued"
            if "due_at=now()" in sql.replace(" ", "") or "due_at=now()+" in sql.replace(" ", ""):
                delay = args[1] if len(args) > 1 and isinstance(args[1], int) else 0
                self.job["due_at"] = datetime.now(timezone.utc) + timedelta(seconds=int(delay or 0))
            if len(args) > 2:
                self.job["last_error"] = args[2]
            return
        if "SET status='failed'" in sql:
            self.job["status"] = "failed"
            return
        if "SET status='publishing'" in sql or "instagram_metadata=" in sql:
            self.video["status"] = "publishing"


def _youtube_fixture():
    channel_id = uuid4()
    video_id = uuid4()
    project_id = uuid4()
    job_id = uuid4()
    channel = {
        "id": channel_id,
        "name": "Pulse Atlas",
        "youtube_publish_enabled": True,
        "instagram_publish_enabled": False,
        "youtube_privacy": "public",
        "instagram_share_to_feed": True,
    }
    video = {
        "id": video_id,
        "channel_id": channel_id,
        "project_id": project_id,
        "topic_id": None,
        "status": "publishing",
        "instagram_metadata": {},
        "youtube_metadata": {"title": "Why ice floats", "description": "Density", "hashtags": [], "tags": []},
        "script_payload": {},
    }
    project = {
        "id": project_id,
        "status": "complete",
        "output_object": "automation/ice.mp4",
        "title": "Why ice floats",
        "narration_script": "Ice is less dense than water.",
        "brief": "Ice floats",
        "aspect_ratio": "9:16",
        "clip_type": "AI Auto",
    }
    connection = {
        "channel_id": channel_id,
        "platform": "youtube",
        "status": "connected",
        "external_account_id": "spc_youtube_pulse",
        "encrypted_refresh_token": None,
    }
    job = {
        "id": job_id,
        "channel_id": channel_id,
        "video_id": video_id,
        "platform": "youtube",
        "status": "queued",
        "attempts": 0,
        "max_attempts": 5,
        "due_at": datetime.now(timezone.utc) - timedelta(seconds=1),
        "provider_post_id": None,
        "publication_url": None,
        "last_error": None,
    }
    return channel, video, project, connection, job


class AutomationPublishIdempotencyTests(unittest.IsolatedAsyncioTestCase):
    def _engine(self):
        channel, video, project, connection, job = _youtube_fixture()
        pool = FakePublishPool(channel, video, project, connection, job)
        engine = AutomationEngine(
            pool,
            Settings(JWT_SECRET="unit-test-secret-value-32chars!!", POSTFORME_API_KEY="test-key"),
            FakeStorage(),
        )
        postforme = FakePostForMe()
        engine.postforme = postforme
        return engine, pool, postforme, job

    async def test_unconfirmed_retry_does_not_create_a_second_post(self):
        engine, pool, postforme, job = self._engine()

        first = await engine.run_publish_job(job["id"])
        self.assertEqual(first["status"], "failed")
        self.assertEqual(pool.job["status"], "queued")
        self.assertEqual(postforme.create_calls, 1)
        self.assertTrue(pool.job.get("provider_post_id"))

        pool.job["due_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        postforme.confirm_mode = "published"
        second = await engine.run_publish_job(job["id"])

        self.assertEqual(second["status"], "published")
        self.assertEqual(postforme.create_calls, 1)
        self.assertEqual(pool.job["status"], "published")
        self.assertEqual(pool.job["provider_post_id"], "pfm_post_1")

    async def test_five_unconfirmed_attempts_create_one_provider_post(self):
        engine, pool, postforme, job = self._engine()

        for _ in range(5):
            pool.job["due_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
            if pool.job["status"] == "queued":
                await engine.process_publish_queue()
            self.assertEqual(postforme.create_calls, 1)

        self.assertEqual(postforme.create_calls, 1)
        self.assertNotEqual(pool.job["status"], "published")

    async def test_confirmed_provider_failure_may_create_a_replacement_post(self):
        engine, pool, postforme, job = self._engine()
        postforme.confirm_mode = "failed"

        first = await engine.run_publish_job(job["id"])
        self.assertEqual(first["status"], "failed")
        self.assertEqual(postforme.create_calls, 1)
        self.assertFalse(pool.job.get("provider_post_id"))

        pool.job["due_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
        postforme.confirm_mode = "published"
        second = await engine.run_publish_job(job["id"])

        self.assertEqual(second["status"], "published")
        self.assertEqual(postforme.create_calls, 2)

    async def test_overlapping_publish_runs_create_one_post(self):
        engine, pool, postforme, job = self._engine()
        postforme.confirm_mode = "published"

        results = await asyncio.gather(
            engine.run_publish_job(job["id"]),
            engine.run_publish_job(job["id"]),
        )

        statuses = {item["status"] for item in results}
        self.assertIn("published", statuses)
        self.assertEqual(postforme.create_calls, 1)
        self.assertEqual(pool.job["status"], "published")

    async def test_enqueue_is_idempotent_for_the_same_video_and_platform(self):
        engine, pool, _postforme, job = self._engine()
        inserted = []

        original_execute = pool.execute
        statements = []

        async def execute(query, *args):
            sql = " ".join(query.split())
            statements.append(sql)
            if "INSERT INTO automation_publish_jobs" in sql:
                inserted.append(args)
                return
            await original_execute(query, *args)

        pool.execute = execute
        channel = pool.channel
        await engine.enqueue_publish_jobs(channel, job["video_id"])
        await engine.enqueue_publish_jobs(channel, job["video_id"])
        self.assertEqual(len(inserted), 2)
        self.assertTrue(all("ON CONFLICT (video_id, platform) DO NOTHING" in sql for sql in statements))

    async def test_publish_refuses_another_channels_account(self):
        engine, pool, postforme, job = self._engine()
        pool.connection["channel_id"] = uuid4()
        postforme.confirm_mode = "published"

        result = await engine.run_publish_job(job["id"])

        self.assertEqual(result["status"], "failed")
        self.assertIn("Cross-channel", result["error"])
        self.assertEqual(postforme.create_calls, 0)
        self.assertNotEqual(pool.job["status"], "published")


if __name__ == "__main__":
    unittest.main()
