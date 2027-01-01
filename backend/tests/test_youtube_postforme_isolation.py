import unittest
from uuid import uuid4

from app.core.config import Settings
from app.services.automation.engine import AutomationEngine
from app.services.automation.isolation import (
    IsolationError,
    assert_account_available,
    youtube_connected_via_postforme,
)


class FakeYouTubePool:
    def __init__(self, owners: dict[str, object]):
        self.owners = owners
        self.updated = False

    async def fetchrow(self, sql: str, *args):
        if "external_account_id=$1" in sql:
            owner = self.owners.get(str(args[0]))
            return {"channel_id": owner} if owner else None
        if "external_account_id=$2" in sql:
            owner = self.owners.get(str(args[1]))
            if owner and owner != args[0]:
                return {"channel_id": owner}
            return None
        return None

    async def execute(self, sql: str, *args):
        self.updated = True


class FakePostForMe:
    def __init__(self, accounts: list[dict]):
        self.accounts = accounts

    async def list_youtube_accounts(self, external_id: str | None = None):
        return list(self.accounts)

    async def get_account(self, account_id: str):
        return next(item for item in self.accounts if item["id"] == account_id)


class YouTubePostForMeIsolationTests(unittest.IsolatedAsyncioTestCase):
    def test_same_youtube_account_cannot_attach_to_two_channels(self):
        channel_a, channel_b = uuid4(), uuid4()
        assert_account_available(None, channel_a)
        assert_account_available(channel_a, channel_a)
        with self.assertRaises(IsolationError):
            assert_account_available(channel_a, channel_b)

    def test_legacy_google_youtube_row_is_not_a_postforme_connection(self):
        legacy = {
            "status": "connected",
            "external_account_id": "UC_legacy_channel",
            "encrypted_refresh_token": "encrypted-google-refresh",
        }
        self.assertFalse(youtube_connected_via_postforme(legacy))

    def test_postforme_youtube_row_is_connected_for_that_account_only(self):
        connected = {
            "status": "connected",
            "external_account_id": "spc_youtube_a",
            "encrypted_refresh_token": None,
        }
        pending = {
            "status": "pending",
            "external_account_id": "spc_youtube_a",
            "encrypted_refresh_token": None,
        }
        self.assertTrue(youtube_connected_via_postforme(connected))
        self.assertFalse(youtube_connected_via_postforme(pending))
        self.assertFalse(youtube_connected_via_postforme(None))

    async def test_refresh_rejects_youtube_account_already_on_another_channel(self):
        channel_a, channel_b = uuid4(), uuid4()
        engine = AutomationEngine(
            FakeYouTubePool({"spc_youtube_shared": channel_a}),
            Settings(POSTFORME_API_KEY="test-key"),
        )
        engine.postforme = FakePostForMe([{
            "id": "spc_youtube_shared",
            "platform": "youtube",
            "status": "connected",
            "user_id": "UC_shared",
            "username": "@shared",
        }])
        with self.assertRaises(IsolationError):
            await engine.refresh_youtube_connection(channel_b)
        self.assertFalse(engine.pool.updated)

    async def test_refresh_rejects_legacy_google_youtube_id_on_another_channel(self):
        channel_a, channel_b = uuid4(), uuid4()
        engine = AutomationEngine(
            FakeYouTubePool({"UC_shared": channel_a}),
            Settings(POSTFORME_API_KEY="test-key"),
        )
        engine.postforme = FakePostForMe([{
            "id": "spc_youtube_b",
            "platform": "youtube",
            "status": "connected",
            "user_id": "UC_shared",
            "username": "@shared",
        }])
        with self.assertRaises(IsolationError):
            await engine.refresh_youtube_connection(channel_b)
        self.assertFalse(engine.pool.updated)


if __name__ == "__main__":
    unittest.main()
