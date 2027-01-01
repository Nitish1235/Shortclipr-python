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


def public_scheduler(row: Any) -> dict[str, Any]:
    if not row:
        return {}
    data = dict(row)
    for field in SCHEDULER_TIMESTAMP_FIELDS:
        if field in data:
            data[field] = isoformat_utc(data[field])
    return data
