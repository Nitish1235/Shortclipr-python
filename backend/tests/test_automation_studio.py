import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

from app.core.config import LUNA_MODEL
from app.services.automation.batches import plan_assignments
from app.services.automation.brand_tag import ASSET_PATH, brand_tag_window, overlay_filter
from app.services.automation.constants import AUTOMATION_MODEL, BRAND_TAG_TEXT
from app.services.automation.crypto import decrypt_secret, encrypt_secret, redact
from app.services.automation.engine import AutomationEngine, build_project_brief
from app.services.automation.isolation import IsolationError, assert_account_available, assert_same_channel, backoff_seconds
from app.services.automation.constants import PUBLISH_BACKOFF_SECONDS
from app.services.automation.schemas import (
    SchemaError,
    snap_duration,
    validate_instagram_metadata,
    validate_script,
    validate_topic,
    validate_youtube_metadata,
)
from app.core.config import Settings


class AutomationStudioTests(unittest.TestCase):
    def test_model_id_is_gpt_6_luna(self):
        self.assertEqual(LUNA_MODEL, "gpt-6-luna")
        self.assertEqual(AUTOMATION_MODEL, "gpt-6-luna")

    def test_batch_plan_is_two_two_one_and_respects_capacity(self):
        planned = plan_assignments([1, 2, 3, 4, 5], available_workers=2, active_slots=set())
        self.assertEqual([item["slot"] for item in planned], [1, 2])
        later = plan_assignments([3, 4, 5], available_workers=1, active_slots=set())
        self.assertEqual([item["slot"] for item in later], [3])
        blocked = plan_assignments([1, 2], available_workers=2, active_slots={1})
        self.assertEqual([item["slot"] for item in blocked], [2])
        none = plan_assignments([1, 2, 3], available_workers=0, active_slots=set())
        self.assertEqual(none, [])

    def test_topic_schema_rejects_generic_repeats_and_3d(self):
        channel_id = uuid4()
        valid = {
            "channel_id": str(channel_id),
            "topic": "Why your muscles actually grow after you finish your workout.",
            "category": "physiology",
            "content_angle": "recovery window after training",
            "target_audience": "adults who lift",
            "hook": "The growth starts when the set ends.",
            "story_concept": "Follow muscle fibers from the last rep into overnight repair.",
            "proposed_duration": 52,
            "narrative_direction": "Open on the finished workout, then reveal the repair cycle.",
            "visual_direction": "2D anatomical illustration of muscle fibers",
            "factual_claims": ["Muscle protein synthesis rises after resistance training"],
        }
        parsed = validate_topic(valid, channel_id=channel_id, slot=1, history=[])
        self.assertEqual(parsed["proposed_duration"], 45)
        with self.assertRaises(SchemaError):
            validate_topic({**valid, "topic": "Benefits of Exercise"}, channel_id=channel_id, slot=1, history=[])
        with self.assertRaises(SchemaError):
            validate_topic(valid, channel_id=channel_id, slot=1, history=[valid["topic"]])
        with self.assertRaises(SchemaError):
            validate_topic({**valid, "visual_direction": "cinematic 3D scene rendering"}, channel_id=channel_id, slot=2, history=[])

    def test_duration_accepts_unambiguous_values_and_snaps(self):
        self.assertEqual(snap_duration(52), 45)
        self.assertEqual(snap_duration(52.0), 45)
        self.assertEqual(snap_duration("52"), 45)
        self.assertEqual(snap_duration("60"), 60)
        self.assertEqual(snap_duration("52 seconds"), 45)
        self.assertEqual(snap_duration("60s"), 60)
        self.assertEqual(snap_duration(" 45 sec "), 45)
        for rejected in (None, True, "45-60", "about 52", "52 seconds please", [52], {"seconds": 52}, "52s extra"):
            with self.assertRaises(SchemaError):
                snap_duration(rejected)

    def test_health_channel_rejects_unsupported_medical_claims(self):
        channel_id = uuid4()
        payload = {
            "channel_id": str(channel_id),
            "topic": "A miracle routine that will cure cancer in a week",
            "category": "health",
            "content_angle": "unsupported cure claim",
            "target_audience": "patients",
            "hook": "Doctors hate this one trick.",
            "story_concept": "A guaranteed cure story with no evidence.",
            "proposed_duration": 50,
            "narrative_direction": "Promise a cure without evidence.",
            "visual_direction": "2D medical illustration",
            "factual_claims": ["This will cure cancer"],
        }
        with self.assertRaises(SchemaError):
            validate_topic(payload, channel_id=channel_id, slot=1, history=[])

    def test_youtube_metadata_cannot_copy_instagram_caption(self):
        instagram = validate_instagram_metadata({
            "caption": "Muscles rebuild after the last rep, not during the set. Save this for leg day.",
            "short_description": "The repair window after training.",
            "hashtags": ["#fitnessscience", "#musclegrowth", "#recovery"],
        })
        with self.assertRaises(SchemaError):
            validate_youtube_metadata({
                "title": "Why muscles grow after training",
                "description": instagram["caption"],
                "hashtags": ["#fitness", "#science", "#shorts"],
                "category": "Education",
                "tags": ["fitness", "muscle", "recovery"],
            }, instagram["caption"])

    def test_script_requires_scenes_and_2d_style(self):
        script = validate_script({
            "hook": "The set ends. The rebuild begins.",
            "narration": "You finish the last repetition and think the work is over. Inside the muscle, the real construction shift is only starting.",
            "scenes": [{"n": 1}, {"n": 2}, {"n": 3}],
            "visual_instructions": "Show fibers under tension, then overnight repair.",
            "characters": [],
            "objects": ["muscle fiber"],
            "animation_instructions": "Use clean 2D cutaways.",
            "subtitles": [{"text": "The set ends.", "start": 0, "end": 1.4}],
            "ending": "Growth is a recovery story.",
            "duration_seconds": 60,
            "animation_style": "educational illustration",
        }, 60)
        self.assertEqual(script["duration_seconds"], 60)

    def test_publishing_isolation_and_backoff(self):
        channel_a, channel_b = uuid4(), uuid4()
        assert_same_channel(channel_a, channel_a, channel_a)
        with self.assertRaises(IsolationError):
            assert_same_channel(channel_a, channel_b, channel_a)
        with self.assertRaises(IsolationError):
            assert_account_available(channel_a, channel_b)
        self.assertEqual(backoff_seconds(1, PUBLISH_BACKOFF_SECONDS), 30)
        self.assertEqual(backoff_seconds(3, PUBLISH_BACKOFF_SECONDS), 270)

    def test_token_encryption_round_trip_and_redaction(self):
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!", TOKEN_ENCRYPTION_KEY="another-unit-test-key-value")
        token = "refresh-token-example-value"
        encrypted = encrypt_secret(settings, token)
        self.assertNotEqual(encrypted, token)
        self.assertEqual(decrypt_secret(settings, encrypted), token)
        self.assertNotIn(token, redact(token))

    def test_project_brief_uses_topic_and_channel_without_a_script(self):
        brief = build_project_brief(
            {
                "name": "Pulse Atlas",
                "niche": "Health, fitness, exercise and human body",
                "audience": "adults who lift",
                "language": "en",
                "tone": "calm, vivid, evidence-minded",
                "storytelling_personality": "A precise coach who reveals the hidden mechanism",
                "visual_direction": "2D anatomical illustration",
                "creative_instructions": "Never invent medical advice.",
            },
            {
                "topic": "Why your muscles actually grow after you finish your workout.",
                "category": "physiology",
                "content_angle": "recovery window after training",
                "target_audience": "adults who lift",
                "hook": "The growth starts when the set ends.",
                "story_concept": "Follow muscle fibers from the last rep into overnight repair.",
                "proposed_duration": 45,
                "narrative_direction": "Open on the finished workout, then reveal the repair cycle.",
                "visual_direction": "2D anatomical illustration of muscle fibers",
                "factual_claims": ["Muscle protein synthesis rises after resistance training"],
            },
        )
        self.assertIn("Why your muscles actually grow after you finish your workout.", brief)
        self.assertIn("recovery window after training", brief)
        self.assertIn("adults who lift", brief)
        self.assertIn("The growth starts when the set ends.", brief)
        self.assertIn("Follow muscle fibers from the last rep into overnight repair.", brief)
        self.assertIn("Open on the finished workout, then reveal the repair cycle.", brief)
        self.assertIn("2D anatomical illustration of muscle fibers", brief)
        self.assertIn("LANGUAGE: en", brief)
        self.assertIn("DURATION: 45 seconds", brief)
        self.assertIn("2D animation only", brief)
        self.assertNotIn("NARRATION:", brief)
        self.assertNotIn("SCENE BREAKDOWN:", brief)
        self.assertGreaterEqual(len(brief), 10)

    def test_brand_tag_timing_window(self):
        window = brand_tag_window()
        self.assertEqual(window["text"], "Made with ShortClipr.com")
        self.assertTrue(window["continuous"])
        self.assertEqual(window["appear_at"], 0.0)
        self.assertIsNone(window["disappear_at"])
        overlay = overlay_filter()
        self.assertNotIn("between(t,", overlay)
        self.assertNotIn("fade=", overlay)
        self.assertIn("scale=230:-1", overlay)
        self.assertIn("overlay=(W-w)/2:H*0.719", overlay)
        self.assertTrue(ASSET_PATH.is_file())
        self.assertEqual(BRAND_TAG_TEXT, "Made with ShortClipr.com")
        header = ASSET_PATH.read_bytes()
        self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
        width = int.from_bytes(header[16:20], "big")
        color_type = header[25]
        self.assertEqual(color_type, 6)
        self.assertGreater(width, 140)
        self.assertLess(width, 240)


class _AsyncNull:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False


class StartGenerationPool:
    def __init__(self, channel, topic, video, job):
        self.channel = channel
        self.topic = topic
        self.video = video
        self.job = dict(job)
        self.owner_id = uuid4()
        self.executed = []

    async def fetchrow(self, query, *_args):
        sql = " ".join(query.split())
        if "FROM users WHERE email" in sql:
            return {"id": self.owner_id}
        if "FROM automation_channels WHERE id" in sql:
            return self.channel
        if "FROM automation_topics WHERE id" in sql:
            return self.topic
        if "FROM automation_videos WHERE id" in sql:
            return self.video
        if "FROM automation_generation_jobs WHERE id" in sql:
            return {"status": self.job["status"]}
        return None

    def acquire(self):
        return _Acquire(self)

    def transaction(self):
        return _AsyncNull()

    async def execute(self, query, *args):
        self.executed.append((query, args))
        if "SET status='running'" in query.replace(" ", "") or "status='running'" in query:
            self.job["status"] = "running"


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_args):
        return False


class GenerationHandoffTests(unittest.IsolatedAsyncioTestCase):
    def _channel_topic_video_job(self):
        channel_id = uuid4()
        topic_id = uuid4()
        video_id = uuid4()
        job_id = uuid4()
        channel = {
            "id": channel_id,
            "slot": 2,
            "name": "Bright Circuit",
            "niche": "Fun facts",
            "audience": "short-form viewers",
            "language": "en",
            "tone": "bright",
            "storytelling_personality": "witty host",
            "visual_direction": "2D comic illustration",
            "creative_instructions": "Open on the strangest detail.",
        }
        topic = {
            "id": topic_id,
            "topic": "Why some manhole covers are round instead of square.",
            "category": "engineering",
            "content_angle": "a circle cannot fall through its own hole",
            "target_audience": "curious viewers",
            "hook": "A square lid can drop into the hole it covers.",
            "story_concept": "Show a square cover tipping and a round cover staying put.",
            "proposed_duration": 45,
            "narrative_direction": "Start with the falling square, then reveal the geometry.",
            "visual_direction": "2D diagram of round and square covers",
            "factual_claims": [],
        }
        video = {"id": video_id, "topic_id": topic_id, "status": "queued"}
        job = {"id": job_id, "channel_id": channel_id, "video_id": video_id, "topic_id": topic_id, "status": "queued"}
        return channel, topic, video, job

    async def test_start_generation_queues_worker_job_without_luna_script(self):
        channel, topic, video, job = self._channel_topic_video_job()
        pool = StartGenerationPool(channel, topic, video, job)
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.write_script = AsyncMock(side_effect=AssertionError("write_script must not run"))
        engine.luna.complete_validated = AsyncMock(side_effect=AssertionError("Luna must not write a script"))

        started = await engine.start_generation(job, worker_slot=1)

        self.assertIsNotNone(started)
        self.assertEqual(started["video_id"], str(video["id"]))
        engine.write_script.assert_not_awaited()
        engine.luna.complete_validated.assert_not_awaited()
        sql = "\n".join(query for query, _args in pool.executed)
        self.assertIn("INSERT INTO projects", sql)
        self.assertIn("INSERT INTO job_attempts", sql)
        self.assertIn("pg_notify('shortclipr_jobs'", sql)
        project_insert = next(args for query, args in pool.executed if "INSERT INTO projects" in query)
        brief = project_insert[3]
        self.assertIn(topic["topic"], brief)
        self.assertIn(topic["content_angle"], brief)
        self.assertIn("2D animation only", brief)
        self.assertNotIn("NARRATION:", brief)

    async def test_start_failure_does_not_raise_out_of_assign_or_tick(self):
        channel, topic, video, job = self._channel_topic_video_job()
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")

        class TickPool:
            def __init__(self):
                self.executed = []
                self.row = {
                    "id": 1,
                    "interval_minutes": 150,
                    "paused": False,
                    "next_run_at": datetime.now(timezone.utc) + timedelta(minutes=40),
                    "last_run_at": datetime.now(timezone.utc) - timedelta(minutes=10),
                }

            async def fetchrow(self, _query, *_args):
                return self.row

            async def execute(self, query, *args):
                self.executed.append((query, args))

            async def fetch(self, query, *_args):
                if "status IN ('assigned','running')" in query:
                    return []
                if "j.status='queued'" in query:
                    return [{**job, "slot": channel["slot"], "language": channel["language"]}]
                return []

            async def fetchval(self, *_args):
                return 0

        pool = TickPool()
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        engine.sync_generation_status = AsyncMock()
        engine.process_ready_videos = AsyncMock()
        engine.process_publish_queue = AsyncMock()
        engine.available_capacity = AsyncMock(return_value={
            "available": 1, "render_available": 1, "api_available": 1, "queued_generation": 1,
        })
        engine.start_generation = AsyncMock(side_effect=RuntimeError("project insert failed"))

        launched = await engine.assign_queued_jobs()
        self.assertEqual(launched, [])
        self.assertTrue(any("automation_generation_jobs" in query and "last_error" in query for query, _ in pool.executed))

        pool.executed.clear()
        result = await engine.tick()
        self.assertFalse(result["ran"])
        self.assertEqual(result["reason"], "not_due")
        self.assertEqual(result["assigned"], [])


@unittest.skipIf(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), "ffmpeg is required")
class BrandTagCompositeTests(unittest.IsolatedAsyncioTestCase):
    async def test_brand_tag_does_not_change_duration(self):
        from app.services.automation.brand_tag import apply_brand_tag

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "clip.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=navy:s=1080x1920:d=20:r=30",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=20", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-shortest", str(source)],
                check=True,
            )
            before = float(subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)],
                text=True,
            ).strip())
            await apply_brand_tag(source)
            after = float(subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)],
                text=True,
            ).strip())
            self.assertAlmostEqual(before, after, delta=0.15)
            self.assertGreater(source.stat().st_size, 1000)
            def pixel(buf: bytes, x: int, y: int) -> tuple[int, int, int]:
                index = (y * 1080 + x) * 3
                return buf[index], buf[index + 1], buf[index + 2]
            for stamp in ("0.2", "5", "12", "19"):
                frame = Path(folder) / f"frame-{stamp}.png"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-ss", stamp, "-frames:v", "1", str(frame)], check=True)
                pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(frame), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
                self.assertNotEqual(pixel(pixels, 540, 1424), pixel(pixels, 40, 1424), stamp)
