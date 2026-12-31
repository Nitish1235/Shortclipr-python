"""Official YouTube Data API uploads with Google OAuth 2.0 refresh tokens."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from ...core.config import Settings
from .crypto import decrypt_secret

YOUTUBE_SCOPES = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
)
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"


class YouTubeError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = False, auth: bool = False, quota: bool = False):
        super().__init__(message)
        self.retryable = retryable
        self.auth = auth
        self.quota = quota


def authorization_url(settings: Settings, *, state: str) -> str:
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise YouTubeError("Google OAuth client is not configured", auth=True)
    query = urlencode({
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.YOUTUBE_OAUTH_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    })
    return f"{AUTH_URL}?{query}"


async def exchange_code(settings: Settings, code: str, transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]:
    async with httpx.AsyncClient(transport=transport, timeout=30.0) as client:
        response = await client.post(TOKEN_URL, data={
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.YOUTUBE_OAUTH_REDIRECT_URI,
            "grant_type": "authorization_code",
        })
    if response.status_code >= 400:
        raise YouTubeError("YouTube authorization code exchange failed", auth=True)
    payload = response.json()
    if not payload.get("refresh_token") and not payload.get("access_token"):
        raise YouTubeError("YouTube token response was incomplete", auth=True)
    return payload


async def refresh_access_token(settings: Settings, refresh_token: str, transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]:
    async with httpx.AsyncClient(transport=transport, timeout=30.0) as client:
        response = await client.post(TOKEN_URL, data={
            "refresh_token": refresh_token,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "grant_type": "refresh_token",
        })
    if response.status_code in {400, 401}:
        raise YouTubeError("YouTube refresh token was rejected or revoked", auth=True)
    if response.status_code >= 500:
        raise YouTubeError("YouTube token refresh is temporarily unavailable", retryable=True)
    if response.status_code >= 400:
        raise YouTubeError("YouTube token refresh failed", auth=True)
    return response.json()


def token_expiry(payload: dict[str, Any]) -> datetime:
    seconds = int(payload.get("expires_in") or 3500)
    return datetime.now(timezone.utc) + timedelta(seconds=max(60, seconds - 60))


async def fetch_mine_channel(access_token: str, transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]:
    async with httpx.AsyncClient(transport=transport, timeout=30.0) as client:
        response = await client.get(
            CHANNELS_URL,
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if response.status_code in {401, 403}:
        raise YouTubeError("YouTube channel lookup was unauthorized", auth=True)
    if response.status_code >= 400:
        raise YouTubeError("YouTube channel lookup failed", retryable=response.status_code >= 500)
    items = response.json().get("items") or []
    if not items:
        raise YouTubeError("No YouTube channel is available for this Google account", auth=True)
    snippet = items[0].get("snippet") or {}
    return {
        "id": items[0]["id"],
        "title": snippet.get("title") or "YouTube channel",
        "handle": snippet.get("customUrl") or "",
    }


async def upload_video(
    *,
    access_token: str,
    video_bytes: bytes,
    metadata: dict[str, Any],
    privacy: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    snippet = {
        "title": metadata["title"],
        "description": metadata["description"] + "\n\n" + " ".join(metadata.get("hashtags") or []),
        "tags": metadata.get("tags") or [],
        "categoryId": _category_id(metadata.get("category") or "27"),
    }
    body = {"snippet": snippet, "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": "video/mp4",
        "X-Upload-Content-Length": str(len(video_bytes)),
    }
    async with httpx.AsyncClient(transport=transport, timeout=120.0) as client:
        start = await client.post(
            UPLOAD_URL,
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers=headers,
            content=json.dumps(body),
        )
        _raise_youtube(start)
        location = start.headers.get("Location")
        if not location:
            raise YouTubeError("YouTube did not return a resumable upload URL", retryable=True)
        finish = await client.put(
            location,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "video/mp4"},
            content=video_bytes,
        )
        _raise_youtube(finish)
        payload = finish.json()
    video_id = payload.get("id")
    if not video_id:
        raise YouTubeError("YouTube upload finished without a video id", retryable=True)
    return {"id": video_id, "url": f"https://youtube.com/shorts/{video_id}", "raw_status": payload.get("status")}


def decrypt_refresh_token(settings: Settings, encrypted: str | None) -> str:
    token = decrypt_secret(settings, encrypted)
    if not token:
        raise YouTubeError("YouTube is not connected for this channel", auth=True)
    return token


def _category_id(value: str) -> str:
    mapping = {
        "education": "27",
        "science": "28",
        "science & technology": "28",
        "entertainment": "24",
        "howto": "26",
        "people": "22",
        "film": "1",
        "27": "27",
        "28": "28",
        "24": "24",
        "26": "26",
        "22": "22",
    }
    return mapping.get(value.strip().lower(), "27")


def _raise_youtube(response: httpx.Response) -> None:
    if response.status_code < 400:
        return
    if response.status_code in {401, 403}:
        text = response.text.lower()
        quota = "quota" in text or "dailyLimit" in text
        raise YouTubeError("YouTube authorization or quota error", auth=not quota, quota=quota, retryable=quota)
    if response.status_code == 429 or response.status_code >= 500:
        raise YouTubeError("YouTube temporary upload error", retryable=True)
    raise YouTubeError(f"YouTube upload failed ({response.status_code})")
