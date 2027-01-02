"""Scheduler clock helpers: keep next_run_at on a future cadence slot."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .constants import DEFAULT_INTERVAL_MINUTES

SCHEDULER_TIMESTAMP_FIELDS = (
    "next_run_at",
    "last_run_at",
    "last_success_at",
    "updated_at",
)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def interval_minutes(value: Any) -> int:
    try:
        minutes = int(value or DEFAULT_INTERVAL_MINUTES)
    except (TypeError, ValueError):
        minutes = DEFAULT_INTERVAL_MINUTES
    return minutes if minutes > 0 else DEFAULT_INTERVAL_MINUTES


def next_future_run(
    next_run_at: datetime | None,
    minutes: Any,
    now: datetime | None = None,
) -> datetime:
    """Return the next cadence time strictly after `now`.

    If the stored next run is already in the future, keep it. If it is missing
    or already due/past, walk forward by the configured interval so the saved
    schedule lands on the next future slot instead of remaining in the past.
    """
    current_now = as_utc(now) or datetime.now(timezone.utc)
    step = timedelta(minutes=interval_minutes(minutes))
    start = as_utc(next_run_at)
    if start is not None and start > current_now:
        return start
    if start is None:
        return current_now + step
    elapsed = current_now - start
    steps = int(elapsed.total_seconds() // step.total_seconds()) + 1
    return start + (steps * step)


def isoformat_utc(value: Any) -> Any:
    if not isinstance(value, datetime):
        return value
    stamp = as_utc(value)
    if stamp is None:
        return None
    return stamp.isoformat().replace("+00:00", "Z")


def cycle_is_due(scheduler: Any, now: datetime | None = None) -> bool:
    """Return True when a generation cycle should run.

    A cycle is due when the stored next run is missing or already past. It is
    also due when the last cycle is older than the interval, even if a dashboard
    read pushed `next_run_at` into the future without running the missed slot.
    """
    if not scheduler:
        return False
    current_now = as_utc(now) or datetime.now(timezone.utc)
    data = dict(scheduler)
    next_run = as_utc(data.get("next_run_at"))
    if next_run is None or next_run <= current_now:
        return True
    last_run = as_utc(data.get("last_run_at"))
    if last_run is None:
        return True
    return last_run + timedelta(minutes=interval_minutes(data.get("interval_minutes"))) <= current_now


def public_scheduler(row: Any, now: datetime | None = None) -> dict[str, Any]:
    if not row:
        return {}
    data = dict(row)
    next_run = data.get("next_run_at")
    interval = data.get("interval_minutes")
    if next_run is None or isinstance(next_run, datetime):
        data["next_run_at"] = next_future_run(
            next_run if isinstance(next_run, datetime) else None,
            interval,
            now,
        )
    for field in SCHEDULER_TIMESTAMP_FIELDS:
        if field in data:
            data[field] = isoformat_utc(data[field])
    return data
