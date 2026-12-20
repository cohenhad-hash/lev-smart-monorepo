from importlib import import_module
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

backend_directory = str(Path(__file__).resolve().parents[1])
if backend_directory not in sys.path:
    sys.path.insert(0, backend_directory)

app = import_module("app.main").app
cache_module = import_module("app.modules.analytics_notifications.cache")
analytics_router = import_module("app.modules.analytics_notifications.router")
analytics_notifications_cache_service = import_module(
    "app.modules.analytics_notifications.service"
).analytics_notifications_cache_service


class StudentDashboardEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.student_id = "student-dashboard-cache-test"
        self.cache_key = f"student_dashboard:{self.student_id}"
        analytics_notifications_cache_service.delete(self.cache_key)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.cache_key)

    def test_dashboard_endpoint_caches_first_loader_result(self) -> None:
        dashboard_data = {
            "student": {"id": self.student_id},
            "averageGrade": 88.5,
            "assignmentsProgress": {
                "submitted": 1,
                "total": 2,
                "percentage": 50,
            },
            "upcomingAssignments": [],
        }

        with patch.object(cache_module.analytics_cache, "enabled", True):
            with patch.object(
                analytics_router,
                "load_student_dashboard_data",
                return_value=dashboard_data,
            ) as loader:
                self.assertFalse(
                    analytics_notifications_cache_service.exists(self.cache_key)
                )

                first_response = self.client.get(
                    f"/api/students/{self.student_id}/dashboard"
                )
                self.assertEqual(first_response.status_code, 200)
                self.assertEqual(first_response.json(), dashboard_data)
                self.assertTrue(
                    analytics_notifications_cache_service.exists(self.cache_key)
                )

                second_response = self.client.get(
                    f"/api/students/{self.student_id}/dashboard"
                )

        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(second_response.json(), dashboard_data)
        loader.assert_called_once_with(self.student_id)


if __name__ == "__main__":
    unittest.main()
