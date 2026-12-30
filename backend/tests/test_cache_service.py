from importlib import import_module
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

backend_directory = str(Path(__file__).resolve().parents[1])
if backend_directory not in sys.path:
    sys.path.insert(0, backend_directory)

cache_module = import_module("app.modules.analytics_notifications.cache")
constants_module = import_module("app.modules.analytics_notifications.constants")
dashboard_mocks = import_module("app.modules.analytics_notifications.dashboard_mocks")
analytics_notifications_cache_service = import_module(
    "app.modules.analytics_notifications.service"
).analytics_notifications_cache_service
student_progress_cache_key = import_module(
    "app.modules.analytics_notifications.service"
).student_progress_cache_key


class AnalyticsNotificationsCacheServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.key = "task-208-dashboard-test-key"
        self.original_ttl = analytics_notifications_cache_service.health_status()[
            "ttl_seconds"
        ]
        analytics_notifications_cache_service.delete(self.key)

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.key)
        analytics_notifications_cache_service.set_default_ttl(self.original_ttl)

    def test_dashboard_data_is_returned_from_cache_before_ttl_expires(self) -> None:
        self.assertFalse(analytics_notifications_cache_service.exists(self.key))
        loader = Mock(wraps=dashboard_mocks.load_dashboard_data)

        first_result = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            loader,
        )

        loader.assert_called_once_with()
        self.assertEqual(first_result, dashboard_mocks.load_dashboard_data())
        self.assertTrue(analytics_notifications_cache_service.exists(self.key))

        second_result = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            loader,
        )

        loader.assert_called_once_with()
        self.assertEqual(second_result, first_result)

    def test_cache_miss_loads_and_caches_dashboard_data(self) -> None:
        loader = Mock(return_value={"dashboard": "fresh-data"})

        self.assertFalse(analytics_notifications_cache_service.exists(self.key))

        result = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            loader,
        )

        self.assertEqual(result, {"dashboard": "fresh-data"})
        loader.assert_called_once_with()
        self.assertEqual(analytics_notifications_cache_service.get(self.key), result)

    def test_dashboard_data_load_completes_under_one_point_five_seconds(self) -> None:
        start_time = time.perf_counter()

        dashboard_data = analytics_notifications_cache_service.get_dashboard_data(
            self.key,
            dashboard_mocks.load_dashboard_data,
        )

        elapsed_seconds = time.perf_counter() - start_time

        self.assertTrue(dashboard_data)
        self.assertLess(
            elapsed_seconds,
            1.5,
            f"Dashboard load took {elapsed_seconds:.3f} seconds.",
        )

    def test_bounded_size_evicts_oldest_entry(self) -> None:
        cache = cache_module.InMemoryTTLCache(
            ttl_seconds=60,
            max_entries=2,
            enabled=True,
        )

        cache.set("oldest", "one")
        time.sleep(0.001)
        cache.set("middle", "two")
        time.sleep(0.001)
        cache.set("newest", "three")

        self.assertIsNone(cache.get("oldest"))
        self.assertEqual(cache.get("middle"), "two")
        self.assertEqual(cache.get("newest"), "three")

    def test_concurrent_access_is_thread_safe(self) -> None:
        cache = cache_module.InMemoryTTLCache(
            ttl_seconds=60,
            max_entries=100,
            enabled=True,
        )

        def write_and_read(index: int) -> bool:
            key = f"thread-key-{index}"
            cache.set(key, index)
            return cache.get(key) == index

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(write_and_read, range(100)))

        self.assertTrue(all(results))
        self.assertEqual(cache.status()["entry_count"], 100)

    def test_missing_key_is_not_found(self) -> None:
        missing_key = f"{self.key}-missing"

        self.assertFalse(analytics_notifications_cache_service.exists(missing_key))
        self.assertIsNone(analytics_notifications_cache_service.get(missing_key))

    def test_delete_removes_only_the_requested_key(self) -> None:
        unrelated_key = f"{self.key}-unrelated"
        self.addCleanup(analytics_notifications_cache_service.delete, unrelated_key)
        analytics_notifications_cache_service.set(self.key, "selected-value")
        analytics_notifications_cache_service.set(unrelated_key, "unrelated-value")

        analytics_notifications_cache_service.delete(self.key)

        self.assertIsNone(analytics_notifications_cache_service.get(self.key))
        self.assertEqual(
            analytics_notifications_cache_service.get(unrelated_key),
            "unrelated-value",
        )

    def test_dashboard_update_invalidates_only_related_cache_data(self) -> None:
        unrelated_key = f"{self.key}-unrelated"
        self.addCleanup(analytics_notifications_cache_service.delete, unrelated_key)
        loader = Mock(side_effect=["stale-value", "fresh-value"])
        analytics_notifications_cache_service.set(unrelated_key, "unrelated-value")

        self.assertEqual(
            analytics_notifications_cache_service.get_dashboard_data(self.key, loader),
            "stale-value",
        )

        analytics_notifications_cache_service.invalidate_dashboard_data(self.key)

        self.assertFalse(analytics_notifications_cache_service.exists(self.key))
        self.assertIsNone(analytics_notifications_cache_service.get(self.key))
        self.assertEqual(
            analytics_notifications_cache_service.get(unrelated_key),
            "unrelated-value",
        )
        self.assertEqual(
            analytics_notifications_cache_service.get_dashboard_data(self.key, loader),
            "fresh-value",
        )
        self.assertEqual(loader.call_count, 2)

    def test_student_progress_invalidation_uses_existing_cache_key(self) -> None:
        student_id = "student-cache-invalidation-test"
        key = student_progress_cache_key(student_id)
        unrelated_key = f"{key}-unrelated"
        self.addCleanup(analytics_notifications_cache_service.delete, key)
        self.addCleanup(analytics_notifications_cache_service.delete, unrelated_key)
        analytics_notifications_cache_service.set(key, "stale-progress")
        analytics_notifications_cache_service.set(unrelated_key, "unrelated")

        analytics_notifications_cache_service.invalidate_student_progress(student_id)

        self.assertIsNone(analytics_notifications_cache_service.get(key))
        self.assertEqual(
            analytics_notifications_cache_service.get(unrelated_key),
            "unrelated",
        )

    def test_disabled_cache_falls_back_to_loader(self) -> None:
        loader = Mock(return_value="loaded-with-cache-disabled")

        with patch.object(cache_module.analytics_cache, "enabled", False):
            result = analytics_notifications_cache_service.get_dashboard_data(
                self.key,
                loader,
            )

        self.assertEqual(result, "loaded-with-cache-disabled")
        loader.assert_called_once_with()

    def test_cache_read_failure_falls_back_to_loader(self) -> None:
        loader = Mock(return_value="loaded-after-read-failure")

        with self.assertLogs(level="WARNING"):
            with patch.object(
                cache_module.analytics_cache,
                "get",
                side_effect=RuntimeError("cache unavailable"),
            ):
                result = analytics_notifications_cache_service.get_dashboard_data(
                    self.key,
                    loader,
                )

        self.assertEqual(result, "loaded-after-read-failure")
        loader.assert_called_once_with()

    def test_cache_write_failure_does_not_discard_loaded_data(self) -> None:
        loader = Mock(return_value="loaded-after-write-failure")

        with self.assertLogs(level="WARNING"):
            with patch.object(
                cache_module.analytics_cache,
                "get",
                return_value=None,
            ), patch.object(
                cache_module.analytics_cache,
                "set",
                side_effect=RuntimeError("cache unavailable"),
            ):
                result = analytics_notifications_cache_service.get_dashboard_data(
                    self.key,
                    loader,
                )

        self.assertEqual(result, "loaded-after-write-failure")
        loader.assert_called_once_with()

    def test_expired_dashboard_data_is_reloaded_and_cached_with_new_ttl(self) -> None:
        analytics_notifications_cache_service.set_default_ttl(5)
        current_time = [100.0]
        loader = Mock(side_effect=["first-value", "fresh-value"])

        with patch.object(
            cache_module.time,
            "monotonic",
            side_effect=lambda: current_time[0],
        ):
            first_result = analytics_notifications_cache_service.get_dashboard_data(
                self.key,
                loader,
            )
            current_time[0] = 104.0
            cached_result = analytics_notifications_cache_service.get_dashboard_data(
                self.key,
                loader,
            )

            self.assertEqual(first_result, "first-value")
            self.assertEqual(cached_result, "first-value")
            loader.assert_called_once_with()

            current_time[0] = 105.0
            fresh_result = analytics_notifications_cache_service.get_dashboard_data(
                self.key,
                loader,
            )

            self.assertEqual(fresh_result, "fresh-value")
            self.assertEqual(loader.call_count, 2)
            self.assertEqual(
                analytics_notifications_cache_service.get(self.key),
                "fresh-value",
            )

            current_time[0] = 109.9
            self.assertEqual(
                analytics_notifications_cache_service.get_dashboard_data(
                    self.key,
                    loader,
                ),
                "fresh-value",
            )
            self.assertEqual(loader.call_count, 2)

    def test_default_ttl_can_be_changed_system_wide(self) -> None:
        analytics_notifications_cache_service.set_default_ttl(12)

        self.assertEqual(
            analytics_notifications_cache_service.health_status()[
                "ttl_seconds"
            ],
            12,
        )

    def test_environment_cache_settings_are_used_when_cache_is_created(self) -> None:
        environment = {
            constants_module.ANALYTICS_CACHE_ENABLED_ENV_VAR: "false",
            constants_module.ANALYTICS_CACHE_TTL_SECONDS_ENV_VAR: "42",
            constants_module.ANALYTICS_CACHE_MAX_ENTRIES_ENV_VAR: "17",
        }
        with patch.dict("os.environ", environment):
            cache = cache_module.InMemoryTTLCache()

        status = cache.status()
        self.assertFalse(status["cache_enabled"])
        self.assertEqual(status["ttl_seconds"], 42)
        self.assertEqual(status["max_entries"], 17)

    def test_per_call_ttl_overrides_the_system_default(self) -> None:
        analytics_notifications_cache_service.set_default_ttl(10)
        set_key = f"{self.key}-set-ttl"
        dashboard_key = f"{self.key}-dashboard-ttl"
        self.addCleanup(analytics_notifications_cache_service.delete, set_key)
        self.addCleanup(analytics_notifications_cache_service.delete, dashboard_key)
        current_time = [200.0]
        loader = Mock(side_effect=["initial-value", "fresh-value"])

        with patch.object(
            cache_module.time,
            "monotonic",
            side_effect=lambda: current_time[0],
        ):
            analytics_notifications_cache_service.set(
                set_key,
                "custom-ttl-value",
                ttl_seconds=2,
            )
            current_time[0] = 201.9
            self.assertEqual(
                analytics_notifications_cache_service.get(set_key),
                "custom-ttl-value",
            )
            current_time[0] = 202.0
            self.assertIsNone(analytics_notifications_cache_service.get(set_key))

            current_time[0] = 300.0
            self.assertEqual(
                analytics_notifications_cache_service.get_dashboard_data(
                    dashboard_key,
                    loader,
                    ttl_seconds=2,
                ),
                "initial-value",
            )
            current_time[0] = 301.9
            self.assertEqual(
                analytics_notifications_cache_service.get_dashboard_data(
                    dashboard_key,
                    loader,
                ),
                "initial-value",
            )
            current_time[0] = 302.0
            self.assertEqual(
                analytics_notifications_cache_service.get_dashboard_data(
                    dashboard_key,
                    loader,
                ),
                "fresh-value",
            )

        self.assertEqual(loader.call_count, 2)


if __name__ == "__main__":
    unittest.main()
