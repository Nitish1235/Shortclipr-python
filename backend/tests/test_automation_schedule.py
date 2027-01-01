import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services.automation.engine import AutomationEngine
from app.services.automation.schedule import next_future_run, public_scheduler


class NextFutureRunTests(unittest.TestCase):
    def test_past_next_run_advances_to_the_following_cadence_slot(self):
        now = datetime(2027, 1, 1, 5, 27, 0, tzinfo=timezone.utc)  # 10:57 AM IST
        stale = datetime(2026, 12, 31, 18, 18, 47, tzinfo=timezone.utc)  # 11:48:47 PM IST
        advanced = next_future_run(stale, 150, now)
        self.assertEqual(advanced, datetime(2027, 1, 1, 6, 48, 47, tzinfo=timezone.utc))
        self.assertGreater(advanced, now)

    def test_future_next_run_is_left_unchanged(self):
        now = datetime(2027, 1, 1, 5, 27, 0, tzinfo=timezone.utc)
        upcoming = now + timedelta(minutes=40)
        self.assertEqual(next_future_run(upcoming, 150, now), upcoming)

    def test_missing_next_run_uses_the_default_interval(self):
        now = datetime(2027, 1, 1, 5, 27, 0, tzinfo=timezone.utc)
        self.assertEqual(next_future_run(None, None, now), now + timedelta(minutes=150))

    def test_naive_utc_timestamp_is_treated_as_utc(self):
        now = datetime(2027, 1, 1, 5, 27, 0, tzinfo=timezone.utc)
        stale = datetime(2026, 12, 31, 18, 18, 47)
        self.assertEqual(
            next_future_run(stale, 150, now),
            datetime(2027, 1, 1, 6, 48, 47, tzinfo=timezone.utc),
        )

    def test_public_scheduler_emits_utc_iso_timestamps(self):
        row = {
            "interval_minutes": 150,
            "next_run_at": datetime(2027, 1, 1, 6, 48, 47, tzinfo=timezone.utc),
            "last_success_at": datetime(2026, 12, 31, 15, 48, 47, tzinfo=timezone.utc),
        }
        public = public_scheduler(row)
        self.assertEqual(public["next_run_at"], "2027-01-01T06:48:47Z")
        self.assertEqual(public["last_success_at"], "2026-12-31T15:48:47Z")


class FakeSchedulerPool:
    def __init__(self, row):
        self.row = dict(row)
        self.executed = []

    async def fetchrow(self, _query, *_args):
        return self.row

    async def execute(self, query, *args):
        self.executed.append((query, args))
        if args:
            self.row["next_run_at"] = args[0]


class RefreshOverdueSchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def test_past_next_run_at_is_persisted_as_a_future_time(self):
        now = datetime.now(timezone.utc)
        stale = now - timedelta(hours=11)
        pool = FakeSchedulerPool({
            "id": 1,
            "interval_minutes": 150,
            "paused": False,
            "next_run_at": stale,
        })
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        refreshed = await engine.refresh_overdue_scheduler()
        self.assertIsNotNone(refreshed)
        self.assertGreater(refreshed["next_run_at"], now)
        self.assertEqual(len(pool.executed), 1)
        self.assertEqual(pool.row["next_run_at"], refreshed["next_run_at"])
        expected = next_future_run(stale, 150, now)
        self.assertLess(abs((refreshed["next_run_at"] - expected).total_seconds()), 2)
