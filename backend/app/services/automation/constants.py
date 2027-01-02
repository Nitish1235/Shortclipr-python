"""Shared constants for the five-channel 2D automation studio."""

from ...core.config import LUNA_MODEL

AUTOMATION_MODEL = LUNA_MODEL  # gpt-6-luna
DEFAULT_INTERVAL_MINUTES = 150
# Watcher loop waits up to 10s between idle ticks, or 1s after a dispatch.
WATCHER_TICK_INTERVAL_SECONDS = 10
# After a fully failed cycle, wait past the watcher tick so next_run_at is not
# immediately due again. Shorter than the generation cadence so a later cycle
# can recover without a 150-minute stall.
FAILED_CYCLE_RETRY_SECONDS = 60
# Delay a failed generation start before the same queued job is tried again.
START_RETRY_SECONDS = 60
BRAND_TAG_TEXT = "Made with ShortClipr.com"
# The badge stays on screen for the whole video, from the first frame to the last.
BRAND_TAG_CONTINUOUS = True
# Compact badge sits just above captions at H * 0.78 on a 1080×1920 frame.
# Raised slightly from 0.734 so the 230px-wide badge still clears the caption.
BRAND_TAG_Y_RATIO = 0.719
BRAND_TAG_WIDTH_PX = 230
AUTOMATION_CLIP_TYPE = "AI Auto"
AUTOMATION_ASPECT_RATIO = "9:16"
AUTOMATION_NOTIFY_CHANNEL = "shortclipr_automation"
SCHEDULER_LOCK_KEY = 87215001
WORKER_BATCHES = (
    {"index": 1, "slots": (1, 2), "workers": 2},
    {"index": 2, "slots": (3, 4), "workers": 2},
    {"index": 3, "slots": (5,), "workers": 1},
)
ACTIVE_VIDEO_STATUSES = ("queued", "generating")
FORBIDDEN_CLIP_MARKERS = ("parallax", "2.5d", "3d", "three.js", "blender")
HEALTH_SLOT = 1
TOPIC_REQUIRED_FIELDS = (
    "channel_id",
    "topic",
    "category",
    "content_angle",
    "target_audience",
    "hook",
    "story_concept",
    "proposed_duration",
    "narrative_direction",
    "visual_direction",
    "factual_claims",
)
SCRIPT_REQUIRED_FIELDS = (
    "hook",
    "narration",
    "scenes",
    "visual_instructions",
    "characters",
    "objects",
    "animation_instructions",
    "subtitles",
    "ending",
    "duration_seconds",
    "animation_style",
)
INSTAGRAM_METADATA_FIELDS = ("caption", "short_description", "hashtags")
YOUTUBE_METADATA_FIELDS = ("title", "description", "hashtags", "category", "tags")
MAX_TOPIC_RETRIES = 3
PUBLISH_BACKOFF_SECONDS = (30, 90, 270, 810, 1800)
