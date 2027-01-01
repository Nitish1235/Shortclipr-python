import json
import unittest

import httpx

from app.core.config import Settings
from app.services.automation.postforme import PostForMeClient, PostForMeError


def _settings() -> Settings:
    return Settings(
        POSTFORME_API_KEY="test-key",
        POSTFORME_API_BASE="https://api.postforme.dev",
    )


class PostForMeAuthUrlTests(unittest.IsolatedAsyncioTestCase):
    async def test_auth_url_omits_redirect_override(self):
        seen: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(json.loads(request.content))
            return httpx.Response(201, json={"url": "https://connect.example/instagram", "platform": "instagram"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        url = await client.create_auth_url(
            external_id="channel-1",
            redirect_url="https://shortclipr.com/admin/automation",
        )

        self.assertEqual(url, "https://connect.example/instagram")
        self.assertEqual(len(seen), 1)
        self.assertNotIn("redirect_url_override", seen[0])
        self.assertEqual(seen[0]["platform"], "instagram")
        self.assertEqual(seen[0]["external_id"], "channel-1")
        self.assertEqual(seen[0]["platform_data"]["instagram"]["connection_type"], "instagram")

    async def test_auth_url_retries_facebook_login_when_instagram_login_is_rejected(self):
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            connection = body["platform_data"]["instagram"]["connection_type"]
            seen.append(connection)
            if connection == "instagram":
                return httpx.Response(400, json={"statusCode": 400, "message": "connection_type instagram is not enabled"})
            return httpx.Response(201, json={"url": "https://connect.example/facebook", "platform": "instagram"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        url = await client.create_auth_url(external_id="channel-1")

        self.assertEqual(url, "https://connect.example/facebook")
        self.assertEqual(seen, ["instagram", "facebook"])

    async def test_youtube_auth_url_omits_redirect_override(self):
        seen: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(json.loads(request.content))
            return httpx.Response(201, json={"url": "https://connect.example/youtube", "platform": "youtube"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        url = await client.create_youtube_auth_url(
            external_id="channel-youtube-1",
            redirect_url="https://shortclipr.com/admin/automation",
        )

        self.assertEqual(url, "https://connect.example/youtube")
        self.assertEqual(len(seen), 1)
        self.assertNotIn("redirect_url_override", seen[0])
        self.assertEqual(seen[0]["platform"], "youtube")
        self.assertEqual(seen[0]["external_id"], "channel-youtube-1")
        self.assertEqual(seen[0]["permissions"], ["posts"])

    async def test_youtube_auth_url_surfaces_provider_rejection(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"statusCode": 400, "message": "YouTube is not enabled for this project"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        with self.assertRaises(PostForMeError) as caught:
            await client.create_youtube_auth_url(external_id="channel-youtube-1")
        self.assertIn("YouTube is not enabled for this project", str(caught.exception))

    async def test_youtube_publish_uses_only_the_channel_account(self):
        seen: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(json.loads(request.content))
            return httpx.Response(201, json={"id": "post_yt_1"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        created = await client.publish_youtube(
            account_id="spc_channel_a",
            video_url="https://cdn.example/clip.mp4",
            title="Why muscles grow after training",
            description="Repair starts after the set ends.",
            tags=["fitness", "muscle", "recovery"],
            category_id="27",
            privacy="unlisted",
        )

        self.assertEqual(created["id"], "post_yt_1")
        self.assertEqual(seen[0]["social_accounts"], ["spc_channel_a"])
        self.assertEqual(seen[0]["platform_configurations"]["youtube"]["privacy_status"], "unlisted")
        self.assertEqual(seen[0]["platform_configurations"]["youtube"]["title"], "Why muscles grow after training")
        self.assertNotIn("spc_channel_b", json.dumps(seen[0]))

    async def test_bad_request_includes_provider_message(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"statusCode": 400, "message": "redirect_url_override is not accepted"})

        client = PostForMeClient(_settings(), transport=httpx.MockTransport(handler))
        with self.assertRaises(PostForMeError) as caught:
            await client._request("POST", "/v1/social-accounts/auth-url", json={"platform": "instagram"})
        self.assertIn("redirect_url_override is not accepted", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
