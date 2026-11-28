import unittest
from unittest.mock import Mock

from .dashboard_mocks import load_dashboard_data
from .service import analytics_notifications_cache_service


class AnalyticsNotificationsCacheServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.key = "task-208-dashboard-test-key"
        analytics_notifications_cache_service.delete(self.key)

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.key)

    def test_dashboard_data_is_loaded_once_then_returned_from_cache(self) -> None:
        self.assertFalse(analytics_notifications_cache_service.exists(self.key))
        loader = Mock(wraps=load_dashboard_data)

        first_result = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            loader,
        )

        loader.assert_called_once_with()
        self.assertEqual(first_result, load_dashboard_data())
        self.assertTrue(analytics_notifications_cache_service.exists(self.key))

        second_result = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            loader,
        )

        loader.assert_called_once_with()
        self.assertEqual(second_result, first_result)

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
