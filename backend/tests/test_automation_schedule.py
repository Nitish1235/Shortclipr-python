import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from app.core.config import Settings
from app.services.automation.engine import AutomationEngine
from app.services.automation.schedule import cycle_is_due, next_future_run, public_scheduler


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
        now = datetime(2027, 1, 1, 5, 27, 0, tzinfo=timezone.utc)
        row = {
            "interval_minutes": 150,
            "next_run_at": datetime(2027, 1, 1, 6, 48, 47, tzinfo=timezone.utc),
            "last_success_at": datetime(2026, 12, 31, 15, 48, 47, tzinfo=timezone.utc),
        }
        public = public_scheduler(row, now)
        self.assertEqual(public["next_run_at"], "2027-01-01T06:48:47Z")
        self.assertEqual(public["last_success_at"], "2026-12-31T15:48:47Z")

    def test_public_scheduler_shows_a_future_slot_without_changing_the_row(self):
        now = datetime(2027, 1, 2, 4, 0, 0, tzinfo=timezone.utc)  # 9:30 AM IST
        stale = datetime(2027, 1, 2, 1, 32, 16, tzinfo=timezone.utc)  # 7:02:16 AM IST
        row = {"interval_minutes": 200, "next_run_at": stale, "last_run_at": None}
        public = public_scheduler(row, now)
        self.assertEqual(public["next_run_at"], "2027-01-02T04:52:16Z")
        self.assertEqual(row["next_run_at"], stale)


class CycleIsDueTests(unittest.TestCase):
    def test_past_next_run_is_due(self):
        now = datetime(2027, 1, 2, 4, 0, 0, tzinfo=timezone.utc)
        self.assertTrue(cycle_is_due({
            "interval_minutes": 200,
            "next_run_at": now - timedelta(minutes=148),
            "last_run_at": now - timedelta(hours=24),
        }, now))

    def test_future_next_run_after_a_recent_cycle_is_not_due(self):
        now = datetime(2027, 1, 2, 4, 0, 0, tzinfo=timezone.utc)
        self.assertFalse(cycle_is_due({
            "interval_minutes": 200,
            "next_run_at": now + timedelta(minutes=52),
            "last_run_at": now - timedelta(minutes=148),
        }, now))

    def test_advanced_clock_without_a_cycle_is_still_due(self):
        now = datetime(2027, 1, 2, 4, 0, 0, tzinfo=timezone.utc)
        self.assertTrue(cycle_is_due({
            "interval_minutes": 200,
            "next_run_at": now + timedelta(minutes=52),
            "last_run_at": now - timedelta(hours=24),
        }, now))


class FakeSchedulerPool:
    def __init__(self, row):
        self.row = dict(row)
        self.executed = []

    async def fetchrow(self, _query, *_args):
        return self.row

    async def execute(self, query, *args):
        self.executed.append((query, args))
        if "next_run_at=$1" in query.replace(" ", "") and args:
            self.row["next_run_at"] = args[0]
        compact = query.replace(" ", "")
        if "last_success_at=now()" in compact:
            now = datetime.now(timezone.utc)
            interval = int(args[0]) if args else 150
            self.row["last_run_at"] = now
            self.row["last_success_at"] = now
            self.row["last_error"] = None
            self.row["next_run_at"] = now + timedelta(minutes=interval)
        elif "last_run_at=now()" in compact and "interval'1second'" in compact:
            now = datetime.now(timezone.utc)
            delay = int(args[0]) if args else 60
            self.row["last_run_at"] = now
            self.row["next_run_at"] = now + timedelta(seconds=delay)


class RefreshOverdueSchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def test_past_next_run_at_stays_due_until_a_cycle_runs(self):
        now = datetime.now(timezone.utc)
        stale = now - timedelta(hours=11)
        pool = FakeSchedulerPool({
            "id": 1,
            "interval_minutes": 150,
            "paused": False,
            "next_run_at": stale,
            "last_run_at": stale,
        })
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        refreshed = await engine.refresh_overdue_scheduler()
        self.assertIsNotNone(refreshed)
        self.assertEqual(refreshed["next_run_at"], stale)
        self.assertEqual(pool.executed, [])
        public = public_scheduler(refreshed)
        displayed = datetime.fromisoformat(public["next_run_at"].replace("Z", "+00:00"))
        self.assertGreater(displayed, now)

    async def test_due_cycle_still_runs_after_the_dashboard_reads_an_overdue_schedule(self):
        now = datetime.now(timezone.utc)
        stale = now - timedelta(minutes=148)
        pool = FakeSchedulerPool({
            "id": 1,
            "interval_minutes": 200,
            "paused": False,
            "next_run_at": stale,
            "last_run_at": now - timedelta(hours=24),
        })
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        engine.sync_generation_status = AsyncMock()
        engine.process_ready_videos = AsyncMock()
        engine.process_publish_queue = AsyncMock()
        engine.run_cycle = AsyncMock(return_value={"ran": True, "created": [{"slot": 1}], "assigned": []})
        engine.assign_queued_jobs = AsyncMock(return_value=[])

        await engine.refresh_overdue_scheduler()
        result = await engine.tick()

        self.assertTrue(result["ran"])
        engine.run_cycle.assert_awaited_once()
        self.assertGreater(pool.row["next_run_at"], now)

    async def test_tick_runs_when_the_clock_was_already_advanced_without_a_cycle(self):
        now = datetime.now(timezone.utc)
        pool = FakeSchedulerPool({
            "id": 1,
            "interval_minutes": 200,
            "paused": False,
            "next_run_at": now + timedelta(minutes=52),
            "last_run_at": now - timedelta(hours=24),
        })
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        engine.sync_generation_status = AsyncMock()
        engine.process_ready_videos = AsyncMock()
        engine.process_publish_queue = AsyncMock()
        engine.run_cycle = AsyncMock(return_value={"ran": True, "created": [{"slot": 1}], "assigned": []})
        engine.assign_queued_jobs = AsyncMock(return_value=[])

        result = await engine.tick()

        self.assertTrue(result["ran"])
        engine.run_cycle.assert_awaited_once()

    async def test_failed_cycle_is_not_recorded_as_success(self):
        now = datetime.now(timezone.utc)
        stale = now - timedelta(minutes=10)
        pool = FakeSchedulerPool({
            "id": 1,
            "interval_minutes": 150,
            "paused": False,
            "next_run_at": stale,
            "last_run_at": stale,
            "last_success_at": stale,
            "last_error": "proposed_duration must be an integer",
        })
        settings = Settings(JWT_SECRET="unit-test-secret-value-32chars!!")
        engine = AutomationEngine(pool, settings)
        engine.ensure_schema_seed = AsyncMock()
        engine.sync_generation_status = AsyncMock()
        engine.process_ready_videos = AsyncMock()
        engine.process_publish_queue = AsyncMock()
        engine.run_cycle = AsyncMock(return_value={
            "ran": True,
            "created": [],
            "assigned": [],
            "attempted_channels": 3,
            "failed_channels": 3,
        })

        result = await engine.tick()

        self.assertTrue(result["ran"])
        self.assertFalse(result["ok"])
        self.assertEqual(pool.row["last_success_at"], stale)
        self.assertEqual(pool.row["last_error"], "proposed_duration must be an integer")
        self.assertGreater(pool.row["next_run_at"], now)
        self.assertLess(pool.row["next_run_at"], now + timedelta(minutes=5))
        self.assertFalse(any("last_success_at=now()" in query.replace(" ", "") for query, _ in pool.executed))
