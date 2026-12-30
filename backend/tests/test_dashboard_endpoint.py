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
        self.lecturer_cache_key = "lecturer_dashboard:lecturer-1"
        analytics_notifications_cache_service.delete(self.cache_key)
        analytics_notifications_cache_service.delete(self.lecturer_cache_key)
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: {
            "id": self.student_id,
            "role": "student",
        }

    def tearDown(self) -> None:
        analytics_notifications_cache_service.delete(self.cache_key)
        analytics_notifications_cache_service.delete(self.lecturer_cache_key)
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
                    "status": "pending",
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
        ), patch.object(
            service_module,
            "_utc_now",
            return_value=service_module.datetime(
                2026,
                12,
                1,
                tzinfo=service_module.timezone.utc,
            ),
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
                    "submittedCount": 1,
                    "pendingCount": 1,
                    "progressPercentage": 50,
                },
                "courseProgress": [
                    {
                        "courseId": "course-1",
                        "courseName": "Software Engineering",
                        "courseCode": "",
                        "submittedCount": 1,
                        "pendingCount": 1,
                        "progressPercentage": 50,
                    }
                ],
                "upcomingAssignments": [
                    {
                        "id": "assignment-2",
                        "title": "Assignment 2",
                        "courseName": "Software Engineering",
                        "dueDate": "2026-12-06T23:59:00Z",
                        "status": "לא התחיל",
                        "statusCode": "open",
                    }
                ],
                "assignmentStatuses": [
                    {
                        "assignmentId": "assignment-1",
                        "courseId": "course-1",
                        "status": "submitted",
                    },
                    {
                        "assignmentId": "assignment-2",
                        "courseId": "course-1",
                        "status": "open",
                    },
                ],
            },
        )
        loader.assert_called_once_with()

    def test_service_counts_published_assignments_by_course_and_total(self) -> None:
        source = self._dashboard_source()
        source["users"][0]["enrolledCourseIds"].append("course-2")
        source["courses"].append(
            {
                "course_id": "course-2",
                "title": "Databases",
            }
        )
        source["assignments"].extend(
            [
                {
                    "assignment_id": "assignment-3",
                    "course_id": "course-1",
                    "title": "Cancelled",
                    "due_date": "2026-12-07T23:59:00Z",
                    "status": "cancelled",
                },
                {
                    "assignment_id": "assignment-4",
                    "course_id": "course-1",
                    "title": "Canceled",
                    "due_date": "2026-12-08T23:59:00Z",
                    "status": "canceled",
                },
                {
                    "assignment_id": "assignment-5",
                    "course_id": "course-1",
                    "title": "Draft",
                    "due_date": "2026-12-09T23:59:00Z",
                    "status": "draft",
                },
                {
                    "assignment_id": "assignment-6",
                    "course_id": "course-1",
                    "title": "Unpublished",
                    "due_date": "2026-12-10T23:59:00Z",
                    "status": "unpublished",
                },
                {
                    "assignment_id": "assignment-7",
                    "course_id": "course-1",
                    "title": "Not published",
                    "due_date": "2026-12-11T23:59:00Z",
                    "status": "not_published",
                },
                {
                    "assignment_id": "assignment-8",
                    "course_id": "course-2",
                    "title": "Published pending",
                    "due_date": "2026-12-12T23:59:00Z",
                    "status": "published",
                },
            ]
        )

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            result = service_module.student_progress_service._load_student_progress(
                self.student_id
            )

        self.assertEqual(
            result["assignmentsProgress"]["submittedCount"],
            1,
        )
        self.assertEqual(result["assignmentsProgress"]["pendingCount"], 2)
        self.assertEqual(
            result["courseProgress"],
            [
                {
                    "courseId": "course-1",
                    "courseName": "Software Engineering",
                    "courseCode": "",
                    "submittedCount": 1,
                    "pendingCount": 1,
                    "progressPercentage": 50,
                },
                {
                    "courseId": "course-2",
                    "courseName": "Databases",
                    "courseCode": "",
                    "submittedCount": 0,
                    "pendingCount": 1,
                    "progressPercentage": 0,
                },
            ],
        )

    def test_progress_percentage_handles_zero_assignments_and_rounding(self) -> None:
        source = self._dashboard_source()
        source["assignments"] = []
        source["submissions"] = []

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            zero_result = (
                service_module.student_progress_service._load_student_progress(
                    self.student_id
                )
            )

        source = self._dashboard_source()
        source["assignments"] = [
            {
                "assignment_id": f"assignment-{index}",
                "course_id": "course-1",
                "title": f"Assignment {index}",
                "due_date": "2026-12-05T23:59:00Z",
            }
            for index in range(3)
        ]
        source["submissions"] = [
            {
                "student_id": self.student_id,
                "assignment_id": "assignment-0",
                "status": "submitted",
                "grade": 90,
            }
        ]

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            rounded_result = (
                service_module.student_progress_service._load_student_progress(
                    self.student_id
                )
            )

        self.assertEqual(
            zero_result["assignmentsProgress"]["progressPercentage"],
            0,
        )
        self.assertEqual(zero_result["courseProgress"][0]["progressPercentage"], 0)
        self.assertEqual(
            rounded_result["assignmentsProgress"]["progressPercentage"],
            33,
        )
        self.assertEqual(
            rounded_result["courseProgress"][0]["progressPercentage"],
            33,
        )
        self.assertEqual(
            rounded_result["assignmentsProgress"]["percentage"],
            rounded_result["assignmentsProgress"]["progressPercentage"],
        )

    def test_dashboard_filters_to_enrolled_courses_and_sorts_due_dates(self) -> None:
        source = self._dashboard_source()
        source["courses"].append(
            {
                "course_id": "course-2",
                "course_code": "DB101",
                "title": "Databases",
            }
        )
        source["assignments"].append(
            {
                "assignment_id": "foreign",
                "course_id": "course-2",
                "title": "Foreign assignment",
                "due_date": "2026-12-02T23:59:00Z",
            }
        )
        source["assignments"].append(
            {
                "assignment_id": "assignment-3",
                "course_id": "course-1",
                "title": "Assignment 3",
                "due_date": "2026-12-03T23:59:00+03:00",
            }
        )

        with patch.object(service_module, "load_dashboard_data", return_value=source):
            response = self.client.get(
                f"/api/students/{self.student_id}/dashboard"
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            [item["id"] for item in payload["upcomingAssignments"]],
            ["assignment-3", "assignment-2"],
        )
        self.assertEqual(
            payload["upcomingAssignments"][0]["dueDate"],
            "2026-12-03T20:59:00Z",
        )

    def test_dashboard_empty_data_returns_200(self) -> None:
        source = self._dashboard_source()
        source["users"][0]["enrolledCourseIds"] = []
        source["courses"] = []
        source["assignments"] = []
        source["submissions"] = []

        with patch.object(service_module, "load_dashboard_data", return_value=source):
            response = self.client.get(
                f"/api/students/{self.student_id}/dashboard"
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIsNone(payload["averageGrade"])
        self.assertEqual(payload["courseProgress"], [])
        self.assertEqual(payload["upcomingAssignments"], [])
        self.assertEqual(payload["assignmentsProgress"]["percentage"], 0)

    def test_progress_percentage_is_clamped_to_zero_to_one_hundred(self) -> None:
        calculate = (
            service_module.student_progress_service._calculate_progress_percentage
        )

        self.assertEqual(calculate(-1, 100), 0)
        self.assertEqual(calculate(101, 100), 100)

    def test_assignment_status_classification_and_safe_dates(self) -> None:
        classify = service_module.student_progress_service._classify_assignment_status
        now = service_module.datetime(2026, 12, 5, tzinfo=service_module.timezone.utc)

        submitted = classify(
            {"due_date": "2026-12-01T00:00:00Z"},
            {"status": "submitted"},
            now,
        )
        submitted_by_time = classify(
            {"due_date": "2026-12-01T00:00:00Z"},
            {
                "status": "draft",
                "submitted_at": "2026-12-04T12:00:00Z",
            },
            now,
        )
        open_status = classify(
            {"due_date": "2026-12-05T00:00:01Z"},
            None,
            now,
        )
        overdue_status = classify(
            {"due_date": "2026-12-05T00:00:00Z"},
            None,
            now,
        )
        missing_deadline = classify(
            {},
            None,
            now,
        )
        invalid_deadline = classify(
            {"due_date": "not-a-date"},
            None,
            now,
        )
        invalid_submission_time = classify(
            {"due_date": "2026-12-01T00:00:00Z"},
            {
                "status": "draft",
                "submitted_at": "not-a-date",
            },
            now,
        )

        self.assertEqual(submitted, "submitted")
        self.assertEqual(submitted_by_time, "submitted")
        self.assertEqual(open_status, "open")
        self.assertEqual(overdue_status, "overdue")
        self.assertEqual(missing_deadline, "open")
        self.assertEqual(invalid_deadline, "open")
        self.assertEqual(invalid_submission_time, "overdue")

    def test_assignment_status_normalizes_timezone_offsets(self) -> None:
        classify = service_module.student_progress_service._classify_assignment_status
        now = service_module.datetime(
            2026,
            12,
            5,
            21,
            59,
            tzinfo=service_module.timezone.utc,
        )

        status = classify(
            {"due_date": "2026-12-05T23:59:00+02:00"},
            None,
            now,
        )

        self.assertEqual(status, "overdue")

    def test_dashboard_endpoint_uses_the_same_progress_source(self) -> None:
        source = self._dashboard_source()

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ), patch.object(
            service_module,
            "_utc_now",
            return_value=service_module.datetime(
                2026,
                12,
                7,
                tzinfo=service_module.timezone.utc,
            ),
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
        self.assertEqual(
            progress_response.json()["assignmentStatuses"][1]["status"],
            "overdue",
        )
        self.assertEqual(
            progress_response.json()["upcomingAssignments"][0]["statusCode"],
            "overdue",
        )

    def test_progress_cache_is_invalidated_by_student_key(self) -> None:
        initial_source = self._dashboard_source()
        updated_source = self._dashboard_source()
        updated_source["submissions"][1]["status"] = "submitted"
        loader = Mock(side_effect=[initial_source, updated_source])

        with patch.object(
            service_module,
            "load_dashboard_data",
            loader,
        ):
            initial_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )
            analytics_notifications_cache_service.invalidate_dashboard_data(
                self.cache_key
            )
            updated_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )

        self.assertEqual(initial_response.status_code, 200)
        self.assertEqual(updated_response.status_code, 200)
        self.assertEqual(
            initial_response.json()["assignmentsProgress"]["pendingCount"],
            1,
        )
        self.assertEqual(
            updated_response.json()["assignmentsProgress"]["pendingCount"],
            0,
        )
        self.assertEqual(
            updated_response.json()["assignmentStatuses"][1]["status"],
            "submitted",
        )
        self.assertEqual(loader.call_count, 2)

    def test_dashboard_cache_is_cleared_by_submission_invalidation_hook(self) -> None:
        initial_source = self._dashboard_source()
        updated_source = self._dashboard_source()
        updated_source["submissions"][1]["status"] = "submitted"
        loader = Mock(side_effect=[initial_source, updated_source])

        with patch.object(
            service_module,
            "load_dashboard_data",
            loader,
        ):
            initial_response = self.client.get(
                f"/api/students/{self.student_id}/dashboard"
            )
            service_module.student_progress_service.invalidate_after_submission(
                self.student_id
            )
            updated_response = self.client.get(
                f"/api/students/{self.student_id}/dashboard"
            )

        self.assertEqual(initial_response.status_code, 200)
        self.assertEqual(updated_response.status_code, 200)
        self.assertEqual(
            initial_response.json()["assignmentsProgress"]["submittedCount"],
            1,
        )
        self.assertEqual(
            updated_response.json()["assignmentsProgress"]["submittedCount"],
            2,
        )
        self.assertEqual(loader.call_count, 2)

    def test_submission_write_hook_refreshes_cached_progress(self) -> None:
        initial_source = self._dashboard_source()
        updated_source = self._dashboard_source()
        updated_source["submissions"][1]["status"] = "submitted"
        loader = Mock(side_effect=[initial_source, updated_source])

        with patch.object(
            service_module,
            "load_dashboard_data",
            loader,
        ):
            initial_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )
            service_module.student_progress_service.invalidate_after_submission(
                self.student_id
            )
            updated_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )

        self.assertEqual(
            initial_response.json()["assignmentsProgress"]["submittedCount"],
            1,
        )
        self.assertEqual(
            updated_response.json()["assignmentsProgress"]["submittedCount"],
            2,
        )
        self.assertEqual(
            updated_response.json()["assignmentsProgress"]["pendingCount"],
            0,
        )
        self.assertEqual(loader.call_count, 2)

    def test_grade_update_hook_refreshes_cached_average_grade(self) -> None:
        initial_source = self._dashboard_source()
        updated_source = self._dashboard_source()
        updated_source["submissions"][0]["grade"] = 100
        loader = Mock(side_effect=[initial_source, updated_source])

        with patch.object(
            service_module,
            "load_dashboard_data",
            loader,
        ):
            initial_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )
            service_module.student_progress_service.invalidate_after_grade_update(
                self.student_id
            )
            updated_response = self.client.get(
                f"/api/students/{self.student_id}/progress"
            )

        self.assertEqual(initial_response.json()["averageGrade"], 90.0)
        self.assertEqual(updated_response.json()["averageGrade"], 100.0)
        self.assertEqual(loader.call_count, 2)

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

    def test_lecturer_dashboard_requires_lecturer_ownership(self) -> None:
        source = self._dashboard_source()
        source["users"].append(
            {
                "id": "lecturer-1",
                "fullName": "Lecturer",
                "email": "lecturer@example.test",
                "role": "lecturer",
            }
        )
        source["courses"][0]["lecturer_id"] = "lecturer-1"
        source["course_enrollments"] = [
            {
                "course_id": "course-1",
                "user_id": self.student_id,
                "role": "student",
            }
        ]
        app.dependency_overrides[get_current_user] = lambda: {
            "id": "lecturer-1",
            "role": "lecturer",
        }

        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            response = self.client.get("/api/lecturers/lecturer-1/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["lecturerName"], "Lecturer")
        self.assertEqual(response.json()["courses"][0]["studentsCount"], 1)

    def test_lecturer_dashboard_calculates_course_metrics(self) -> None:
        source = self._dashboard_source()
        source["users"].append(
            {
                "id": "lecturer-1",
                "fullName": "Lecturer",
                "email": "lecturer@example.test",
                "role": "lecturer",
            }
        )
        source["users"].append(
            {
                "id": "student-2",
                "fullName": "Student Two",
                "email": "student2@example.test",
                "role": "student",
            }
        )
        source["courses"][0]["lecturer_id"] = "lecturer-1"
        source["course_enrollments"] = [
            {"course_id": "course-1", "user_id": self.student_id, "role": "student"},
            {"course_id": "course-1", "user_id": "student-2", "role": "student"},
        ]
        source["submissions"][0]["course_id"] = "course-1"
        source["submissions"][0]["grade"] = 80
        source["submissions"].append(
            {
                "student_id": "student-2",
                "assignment_id": "assignment-1",
                "course_id": "course-1",
                "status": "submitted",
                "grade": 100,
            }
        )

        app.dependency_overrides[get_current_user] = lambda: {
            "id": "lecturer-1",
            "role": "lecturer",
        }
        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            response = self.client.get("/api/lecturers/lecturer-1/dashboard")

        self.assertEqual(response.status_code, 200)
        course = response.json()["courses"][0]
        self.assertEqual(course["studentsCount"], 2)
        self.assertEqual(course["averageGrade"], 90.0)
        self.assertEqual(course["submissionRate"], 100.0)

    def test_lecturer_dashboard_handles_zero_students_and_empty_courses(self) -> None:
        source = self._dashboard_source()
        source["users"].append(
            {
                "id": "lecturer-1",
                "fullName": "Lecturer",
                "email": "lecturer@example.test",
                "role": "lecturer",
            }
        )
        source["courses"][0]["lecturer_id"] = "lecturer-1"
        source["course_enrollments"] = []
        source["submissions"] = []

        app.dependency_overrides[get_current_user] = lambda: {
            "id": "lecturer-1",
            "role": "lecturer",
        }
        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            response = self.client.get("/api/lecturers/lecturer-1/dashboard")

        self.assertEqual(response.status_code, 200)
        course = response.json()["courses"][0]
        self.assertEqual(course["studentsCount"], 0)
        self.assertIsNone(course["averageGrade"])
        self.assertEqual(course["submissionRate"], 0.0)


if __name__ == "__main__":
    unittest.main()
