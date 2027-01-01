"""Prevent a channel from publishing another channel's video or account."""

from __future__ import annotations

from uuid import UUID


class IsolationError(ValueError):
    pass


def assert_same_channel(video_channel_id: UUID, job_channel_id: UUID, connection_channel_id: UUID) -> None:
    if video_channel_id != job_channel_id or job_channel_id != connection_channel_id:
        raise IsolationError("Cross-channel publishing is not allowed")


def assert_account_available(existing_channel_id: UUID | None, target_channel_id: UUID) -> None:
    if existing_channel_id and existing_channel_id != target_channel_id:
        raise IsolationError("That social account is already assigned to another channel")


def youtube_connected_via_postforme(connection: object | None) -> bool:
    """True only for a live YouTube row created by the Post for Me connect flow.

    Leftover Google OAuth rows still store a refresh token. Those rows must not
    count as connected and must not publish through the old upload path.
    """
    if not connection:
        return False
    getter = connection.get if hasattr(connection, "get") else None
    if getter is None:
        return False
    if getter("encrypted_refresh_token"):
        return False
    return getter("status") == "connected" and bool(getter("external_account_id"))


def backoff_seconds(attempts: int, schedule: tuple[int, ...]) -> int:
    if attempts <= 0:
        return schedule[0]
    index = min(attempts - 1, len(schedule) - 1)
    return schedule[index]
