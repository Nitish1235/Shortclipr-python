import unittest
from datetime import datetime, timedelta, timezone

from app.services.entitlements import (
    can_start_new_checkout,
    effective_subscription_status,
    has_paid_entitlement,
)


class EntitlementLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 12, 0, 0, tzinfo=timezone.utc)
        self.future = self.now + timedelta(days=15)
        self.past = self.now - timedelta(minutes=5)

    def test_active_paid_user_within_cycle_is_entitled_and_uses_portal(self):
        self.assertEqual(effective_subscription_status("studio", "active", self.future, self.now), "active")
        self.assertTrue(has_paid_entitlement("studio", "active", self.future, self.future, self.now))
        self.assertFalse(can_start_new_checkout("studio", "active", self.future, self.now))

    def test_active_paid_user_past_cycle_end_loses_entitlement(self):
        self.assertFalse(has_paid_entitlement("creator", "active", self.future, self.past, self.now))

    def test_active_paid_user_past_plan_expiry_auto_expires_and_can_recheckout(self):
        self.assertEqual(effective_subscription_status("starter", "active", self.past, self.now), "expired")
        self.assertFalse(has_paid_entitlement("starter", "active", self.past, self.future, self.now))
        self.assertTrue(can_start_new_checkout("starter", "active", self.past, self.now))

    def test_cancelled_paid_user_keeps_access_until_paid_period_ends(self):
        self.assertEqual(effective_subscription_status("studio", "cancelled", self.future, self.now), "cancelled")
        self.assertTrue(has_paid_entitlement("studio", "cancelled", self.future, self.future, self.now))
        self.assertTrue(can_start_new_checkout("studio", "cancelled", self.future, self.now))

    def test_cancelled_paid_user_loses_access_after_paid_period_ends(self):
        self.assertEqual(effective_subscription_status("studio", "cancelled", self.past, self.now), "expired")
        self.assertFalse(has_paid_entitlement("studio", "cancelled", self.past, self.past, self.now))
        self.assertTrue(can_start_new_checkout("studio", "cancelled", self.past, self.now))

    def test_suspended_statuses_block_renders_and_allow_recheckout(self):
        for status in ("on_hold", "past_due", "failed", "expired", "paused", "inactive", "pending"):
            self.assertFalse(has_paid_entitlement("creator", status, self.future, self.future, self.now), status)
            self.assertTrue(can_start_new_checkout("creator", status, self.future, self.now), status)

    def test_free_plan_has_no_paid_entitlement_and_can_checkout(self):
        self.assertFalse(has_paid_entitlement("free", "inactive", None, self.future, self.now))
        self.assertTrue(can_start_new_checkout("free", "inactive", None, self.now))


if __name__ == "__main__":
    unittest.main()
