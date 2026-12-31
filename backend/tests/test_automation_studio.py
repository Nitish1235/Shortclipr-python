import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from app.core.config import LUNA_MODEL
from app.services.automation.batches import plan_assignments
from app.services.automation.brand_tag import ASSET_PATH, brand_tag_window, overlay_filter
from app.services.automation.constants import AUTOMATION_MODEL, BRAND_TAG_TEXT
from app.services.automation.crypto import decrypt_secret, encrypt_secret, redact
from app.services.automation.engine import build_project_brief
from app.services.automation.isolation import IsolationError, assert_account_available, assert_same_channel, backoff_seconds
from app.services.automation.constants import PUBLISH_BACKOFF_SECONDS
from app.services.automation.schemas import (
    SchemaError,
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

    def test_long_script_is_kept_in_project_brief(self):
        narration = (
            "You finish the last repetition and think the work is over. "
            + ("Inside the muscle, repair proteins keep arriving long after the set ends. " * 40)
        )
        self.assertGreater(len(narration), 1600)
        brief = build_project_brief(
            {
                "audience": "adults who lift",
                "tone": "calm, vivid, evidence-minded",
                "visual_direction": "2D anatomical illustration",
                "creative_instructions": "Never invent medical advice.",
            },
            {
                "topic": "Why your muscles actually grow after you finish your workout.",
                "hook": "The growth starts when the set ends.",
                "visual_direction": "2D anatomical illustration of muscle fibers",
            },
            {
                "narration": narration,
                "animation_style": "educational illustration",
                "visual_instructions": "Show fibers under tension, then overnight repair with readable labels.",
                "animation_instructions": "Use clean 2D cutaways and keep the subject visible.",
                "ending": "Growth is a recovery story.",
                "scenes": [
                    {"n": 1, "beat": "The last rep lands."},
                    {"n": 2, "beat": "Repair proteins arrive."},
                    {"n": 3, "beat": "The fiber is rebuilt overnight."},
                ],
            },
        )
        self.assertIn(narration.strip(), brief)
        self.assertIn("SCENE BREAKDOWN:", brief)
        self.assertIn("Repair proteins arrive.", brief)
        self.assertIn("Show fibers under tension, then overnight repair with readable labels.", brief)
        self.assertIn("educational illustration", brief)
        self.assertGreater(len(brief), 1600)
        self.assertNotEqual(brief, brief[:1600])

    def test_brand_tag_timing_window(self):
        window = brand_tag_window()
        self.assertEqual(window["text"], "Made with ShortClipr.com")
        self.assertEqual(window["appear_at"], 10.0)
        self.assertGreaterEqual(window["visible_seconds"], 6.0)
        self.assertLessEqual(window["visible_seconds"], 8.0)
        self.assertGreaterEqual(window["disappear_at"], 16.0)
        self.assertLessEqual(window["disappear_at"], 18.0)
        overlay = overlay_filter()
        self.assertIn("between(t,10.0,17.0)", overlay)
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
            hidden = Path(folder) / "hidden.png"
            visible = Path(folder) / "visible.png"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-ss", "5", "-frames:v", "1", str(hidden)], check=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-ss", "12", "-frames:v", "1", str(visible)], check=True)
            hidden_px = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(hidden), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],)
            visible_px = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(visible), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
            # 1080x1920 rgb24; sample the badge center at y ~= 0.719*H plus half the scaled height.
            def pixel(buf: bytes, x: int, y: int) -> tuple[int, int, int]:
                index = (y * 1080 + x) * 3
                return buf[index], buf[index + 1], buf[index + 2]
            self.assertEqual(pixel(hidden_px, 540, 1424), pixel(hidden_px, 40, 1424))
            self.assertNotEqual(pixel(visible_px, 540, 1424), pixel(visible_px, 40, 1424))
