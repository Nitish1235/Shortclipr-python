"""Official Post for Me Instagram and YouTube connection and publishing."""

from __future__ import annotations

from typing import Any

import httpx

from ...core.config import Settings
from ...core.log import get_logger

logger = get_logger("shortclipr.automation.postforme")


class PostForMeError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        auth: bool = False,
        confirmed_failed: bool = False,
    ):
        super().__init__(message)
        self.retryable = retryable
        self.auth = auth
        self.confirmed_failed = confirmed_failed


class PostForMeClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.base = settings.POSTFORME_API_BASE.rstrip("/")
        self.transport = transport

    def _headers(self) -> dict[str, str]:
        if not self.settings.POSTFORME_API_KEY:
            raise PostForMeError("POSTFORME_API_KEY is not configured", auth=True)
        return {
            "Authorization": f"Bearer {self.settings.POSTFORME_API_KEY}",
            "Content-Type": "application/json",
        }

    def _provider_detail(self, response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return ""
        if not isinstance(payload, dict):
            return ""
        message = payload.get("message")
        if isinstance(message, list):
            text = "; ".join(str(item) for item in message if item)
        else:
            text = str(message or "")
        return text.strip()[:240]

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        timeout = kwargs.pop("timeout", 45.0)
        async with httpx.AsyncClient(transport=self.transport, timeout=timeout) as client:
            response = await client.request(method, f"{self.base}{path}", headers=self._headers(), **kwargs)
        detail = self._provider_detail(response) if response.status_code >= 400 else ""
        if response.status_code in {401, 403}:
            raise PostForMeError("Post for Me authentication failed", auth=True)
        if response.status_code == 429 or response.status_code >= 500:
            raise PostForMeError(f"Post for Me temporary error ({response.status_code})", retryable=True)
        if response.status_code >= 400:
            suffix = f": {detail}" if detail else ""
            raise PostForMeError(f"Post for Me request failed ({response.status_code}){suffix}")
        if not response.content:
            return {}
        return response.json()

    async def create_auth_url(self, *, external_id: str, redirect_url: str | None = None) -> str:
        # Quick Start projects reject redirect_url_override. The return URL belongs
        # in the Post for Me project dashboard, and the override would also skip
        # Post for Me's own callback, so the account would never finish connecting.
        del redirect_url
        body: dict[str, Any] = {
            "platform": "instagram",
            "external_id": external_id,
            "permissions": ["posts"],
            "platform_data": {"instagram": {"connection_type": "instagram"}},
        }
        try:
            payload = await self._request("POST", "/v1/social-accounts/auth-url", json=body)
        except PostForMeError as error:
            detail = str(error).lower()
            if "connection_type" not in detail and "facebook" not in detail and "login" not in detail:
                raise
            body["platform_data"] = {"instagram": {"connection_type": "facebook"}}
            payload = await self._request("POST", "/v1/social-accounts/auth-url", json=body)
        url = payload.get("url")
        if not url:
            raise PostForMeError("Post for Me did not return an auth URL")
        return str(url)

    async def create_youtube_auth_url(self, *, external_id: str, redirect_url: str | None = None) -> str:
        # Quick Start projects reject redirect_url_override. The return URL belongs
        # in the Post for Me project dashboard.
        del redirect_url
        body: dict[str, Any] = {
            "platform": "youtube",
            "external_id": external_id,
            "permissions": ["posts"],
        }
        payload = await self._request("POST", "/v1/social-accounts/auth-url", json=body)
        url = payload.get("url")
        if not url:
            raise PostForMeError("Post for Me did not return an auth URL")
        return str(url)

    async def list_accounts(self, platform: str, external_id: str | None = None) -> list[dict[str, Any]]:
        params: dict[str, str] = {"platform": platform}
        if external_id:
            params["external_id"] = external_id
        payload = await self._request("GET", "/v1/social-accounts", params=params)
        data = payload.get("data") if isinstance(payload, dict) else payload
        return list(data or [])

    async def list_instagram_accounts(self, external_id: str | None = None) -> list[dict[str, Any]]:
        return await self.list_accounts("instagram", external_id)

    async def list_youtube_accounts(self, external_id: str | None = None) -> list[dict[str, Any]]:
        return await self.list_accounts("youtube", external_id)

    async def get_account(self, account_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/v1/social-accounts/{account_id}")

    async def publish_reel(
        self,
        *,
        account_id: str,
        video_url: str,
        caption: str,
        share_to_feed: bool = True,
    ) -> dict[str, Any]:
        body = {
            "caption": caption,
            "social_accounts": [account_id],
            "media": [{"url": video_url}],
            "platform_configurations": {
                "instagram": {
                    "placement": "reels",
                    "share_to_feed": share_to_feed,
                }
            },
        }
        created = await self._request("POST", "/v1/social-posts", json=body, timeout=90.0)
        post_id = created.get("id")
        if not post_id:
            raise PostForMeError("Post for Me did not return a post id")
        return created

    async def publish_youtube(
        self,
        *,
        account_id: str,
        video_url: str,
        title: str,
        description: str,
        tags: list[str] | None = None,
        category_id: str = "27",
        privacy: str = "public",
    ) -> dict[str, Any]:
        privacy_status = privacy if privacy in {"public", "unlisted", "private"} else "public"
        body = {
            "caption": title,
            "social_accounts": [account_id],
            "media": [{"url": video_url}],
            "platform_configurations": {
                "youtube": {
                    "title": title[:100],
                    "description": description,
                    "tags": tags or [],
                    "category_id": category_id,
                    "privacy_status": privacy_status,
                    "made_for_kids": False,
                }
            },
        }
        created = await self._request("POST", "/v1/social-posts", json=body, timeout=90.0)
        post_id = created.get("id")
        if not post_id:
            raise PostForMeError("Post for Me did not return a post id")
        return created

    async def get_post(self, post_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/v1/social-posts/{post_id}")

    async def get_results(self, post_id: str) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/v1/social-post-results", params={"post_id": post_id})
        if isinstance(payload, list):
            return payload
        return list(payload.get("data") or [])
