import unittest

from .service import analytics_notifications_cache_service


class AnalyticsNotificationsCacheServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.key = "task-207-test-key"
        analytics_notifications_cache_service.delete(self.key)

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.key)

    def test_set_exists_and_get_successfully(self) -> None:
        analytics_notifications_cache_service.set(self.key, {"result": "cached"})

        self.assertTrue(analytics_notifications_cache_service.exists(self.key))
        self.assertEqual(
            analytics_notifications_cache_service.get(self.key),
            {"result": "cached"},
        )

    def test_missing_key_is_not_found(self) -> None:
        missing_key = f"{self.key}-missing"

        self.assertFalse(analytics_notifications_cache_service.exists(missing_key))
        self.assertIsNone(analytics_notifications_cache_service.get(missing_key))

    def test_expired_key_is_removed_and_not_found(self) -> None:
        analytics_notifications_cache_service.set(
            self.key,
            "expires-now",
            ttl_seconds=1,
        )

        import time

        time.sleep(1.1)

        self.assertFalse(analytics_notifications_cache_service.exists(self.key))
        self.assertIsNone(analytics_notifications_cache_service.get(self.key))


if __name__ == "__main__":
    unittest.main()
