from importlib import import_module
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

backend_directory = str(Path(__file__).resolve().parents[1])
if backend_directory not in sys.path:
    sys.path.insert(0, backend_directory)

analytics_router = import_module(
    "app.modules.analytics_notifications.router"
).router
cache_module = import_module("app.modules.analytics_notifications.cache")
service_module = import_module("app.modules.analytics_notifications.service")
analytics_notifications_cache_service = import_module(
    "app.modules.analytics_notifications.service"
).analytics_notifications_cache_service
get_current_user = import_module(
    "app.modules.auth.security"
).get_current_user
app = FastAPI()
app.include_router(analytics_router)


class StudentDashboardEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.student_id = "00000000-0000-0000-0000-000000000002"
        self.cache_key = f"student_dashboard:{self.student_id}"
        analytics_notifications_cache_service.delete(self.cache_key)
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: {
            "id": self.student_id,
            "role": "student",
        }

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.cache_key)
        app.dependency_overrides.clear()

    def _dashboard_source(self) -> dict:
        return {
            "users": [
                {
                    "id": self.student_id,
                    "fullName": "דניאל לוי",
                    "email": "student.demo@moodle-app.local",
                    "role": "student",
                    "enrolledCourseIds": ["course-1"],
                }
            ],
            "courses": [
                {
                    "course_id": "course-1",
                    "title": "Software Engineering",
                }
            ],
            "assignments": [
                {
                    "assignment_id": "assignment-1",
                    "course_id": "course-1",
                    "title": "Assignment 1",
                    "due_date": "2026-12-05T23:59:00Z",
                },
                {
                    "assignment_id": "assignment-2",
                    "course_id": "course-1",
                    "title": "Assignment 2",
                    "due_date": "2026-12-06T23:59:00Z",
                },
            ],
            "submissions": [
                {
                    "student_id": self.student_id,
                    "assignment_id": "assignment-1",
                    "status": "submitted",
                    "grade": 90,
                },
                {
                    "student_id": self.student_id,
                    "assignment_id": "assignment-2",
                    "status": "draft",
                    "grade": None,
                },
            ],
        }

    def test_progress_endpoint_caches_calculated_response(self) -> None:
        loader = Mock(return_value=self._dashboard_source())

        with patch.object(cache_module.analytics_cache, "enabled", True), patch.object(
            service_module,
            "load_dashboard_data",
            loader,
        ):
            first_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )
            second_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(
            first_response.json(),
            {
                "student": {
                    "id": self.student_id,
                    "fullName": "דניאל לוי",
                    "email": "student.demo@moodle-app.local",
                    "role": "student",
                    "enrolledCourseIds": ["course-1"],
                },
                "averageGrade": 90.0,
                "assignmentsProgress": {
                    "submitted": 1,
                    "total": 2,
                    "percentage": 50,
                },
                "upcomingAssignments": [
                    {
                        "id": "assignment-2",
                        "title": "Assignment 2",
                        "courseName": "Software Engineering",
                        "dueDate": "2026-12-06T23:59:00Z",
                        "status": "לא התחיל",
                    }
                ],
            },
        )
        loader.assert_called_once_with()

    def test_dashboard_endpoint_uses_the_same_progress_source(self) -> None:
        source = self._dashboard_source()

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            progress_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )
            dashboard_response = self.client.get(
                f"/api/students/{self.student_id}/dashboard"
            )

        self.assertEqual(progress_response.status_code, 200)
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertEqual(progress_response.json(), dashboard_response.json())

    def test_progress_endpoint_returns_404_for_unknown_student(self) -> None:
        source = self._dashboard_source()
        source["users"] = []

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Student not found."})

    def test_progress_endpoint_returns_401_for_another_student(self) -> None:
        app.dependency_overrides[get_current_user] = lambda: {
            "id": "another-student",
            "role": "student",
        }

        response = self.client.get(
            f"/api/students/{self.student_id}/progress"
        )

        self.assertEqual(response.status_code, 401)

    def test_progress_endpoint_returns_401_without_authentication(self) -> None:
        app.dependency_overrides.clear()

        response = self.client.get(
            f"/api/students/{self.student_id}/progress"
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
