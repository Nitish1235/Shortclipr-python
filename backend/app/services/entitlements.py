"""Single source of truth for paid subscription & credit-cycle entitlements.

Rules:
- Paid credits follow the user's Dodo billing cycle (cycle_started_at -> cycle_ends_at),
  NOT calendar month boundaries. Unused credits do not roll over on renewal.
- Active subscriptions have access while within their paid billing cycle.
- Cancelled subscriptions keep access to their remaining paid credits until
  plan_expires_at / cycle_ends_at, then automatically expire even if a final
  subscription.expired webhook is delayed or missed.
- Failed, expired, on_hold, past_due, paused, pending, and inactive subscriptions
  cannot start new paid renders until payment recovers via Dodo.
"""

from datetime import datetime, timezone


PAID_PLANS = frozenset({"starter", "creator", "studio"})


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def effective_subscription_status(
    plan: str,
    subscription_status: str,
    plan_expires_at: datetime | None,
    now: datetime | None = None,
) -> str:
    """Return 'expired' when a paid active/cancelled period has passed plan_expires_at."""
    status = (subscription_status or "inactive").strip().lower()
    if plan not in PAID_PLANS:
        return status
    current = _utc(now) or datetime.now(timezone.utc)
    expires = _utc(plan_expires_at)
    if status in {"active", "cancelled"} and expires is not None and expires <= current:
        return "expired"
    return status


def has_paid_entitlement(
    plan: str,
    subscription_status: str,
    plan_expires_at: datetime | None,
    cycle_ends_at: datetime | None = None,
    now: datetime | None = None,
) -> bool:
    """True when the user is allowed to view/spend remaining paid credits right now."""
    if plan not in PAID_PLANS:
        return False
    current = _utc(now) or datetime.now(timezone.utc)
    expires = _utc(plan_expires_at)
    cycle_end = _utc(cycle_ends_at)
    status = effective_subscription_status(plan, subscription_status, expires, current)

    if status == "active":
        if cycle_end is not None and cycle_end <= current:
            return False
        return True

    if status == "cancelled":
        # Cancelled subscriptions retain access only until the paid period ends.
        effective_end = expires or cycle_end
        if effective_end is None or effective_end <= current:
            return False
        if cycle_end is not None and cycle_end <= current:
            return False
        return True

    return False


def can_start_new_checkout(
    plan: str,
    subscription_status: str,
    plan_expires_at: datetime | None,
    now: datetime | None = None,
) -> bool:
    """Only block a new checkout when an actively renewing paid subscription exists."""
    status = effective_subscription_status(plan, subscription_status, plan_expires_at, now)
    return not (plan in PAID_PLANS and status == "active")
