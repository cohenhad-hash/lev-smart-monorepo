import json
import unittest
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.courses.router import router
from app.modules.courses.schemas import Course

COURSES_DIR = Path(__file__).parents[1] / "app" / "modules" / "courses"
STUDENT_ID = "00000000-0000-0000-0000-000000000002"
LECTURER_ID = "00000000-0000-0000-0000-000000000003"
ENROLLED_COURSE_ID = "10000000-0000-0000-0000-000000000001"


class CoursesAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (COURSES_DIR / "mock_users.json").open(encoding="utf-8") as users_file:
            cls.users = json.load(users_file)
        with (COURSES_DIR / "Course.json").open(encoding="utf-8") as course_file:
            cls.course_data = json.load(course_file)

    def setUp(self):
        course = Course.model_validate(self.course_data).model_copy(
            update={
                "course_id": UUID(ENROLLED_COURSE_ID),
                "lecturer_id": UUID("00000000-0000-0000-0000-000000000099"),
                "status": "draft",
            }
        )
        self.courses = {course.course_id: course}
        app = FastAPI()
        app.include_router(router)
        app.state.course_list_callback = lambda: list(self.courses.values())
        app.state.course_status_load_callback = self.load_course
        app.state.course_status_persist_callback = self.persist_course
        app.state.course_draft_persist_callback = self.persist_course
        self.client = TestClient(app)

    def load_course(self, course_id):
        course = self.courses.get(course_id)
        if course is None:
            raise LookupError("Course not found")
        return course

    def persist_course(self, course):
        self.courses[course.course_id] = course
        return course

    def test_draft_is_hidden_from_student_until_lecturer_publishes(self):
        hidden = self.client.get(f"/api/courses?user_id={STUDENT_ID}")
        self.assertEqual(hidden.status_code, 200)
        self.assertEqual(hidden.json()["courses"], [])

        published = self.client.patch(
            f"/api/courses/{ENROLLED_COURSE_ID}/status",
            json={"user_id": LECTURER_ID, "status": "published"},
        )
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.json()["status"], "published")

        visible = self.client.get(f"/api/courses?user_id={STUDENT_ID}")
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(len(visible.json()["courses"]), 1)
        self.assertEqual(visible.json()["courses"][0]["status"], "published")

    def test_user_without_permission_cannot_change_course_status(self):
        response = self.client.patch(
            f"/api/courses/{ENROLLED_COURSE_ID}/status",
            json={"user_id": STUDENT_ID, "status": "published"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.courses[UUID(ENROLLED_COURSE_ID)].status, "draft")

    def test_lecturer_can_save_a_course_as_a_draft(self):
        response = self.client.post(
            "/api/courses",
            json={
                "user_id": LECTURER_ID,
                "course_code": "CS202",
                "title": "קורס בדיקה",
                "description": "טיוטת קורס",
                "semester": "תשפ״ז",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "draft")
        self.assertEqual(response.json()["lecturer_id"], LECTURER_ID)
        self.assertIn(UUID(response.json()["course_id"]), self.courses)


if __name__ == "__main__":
    unittest.main()
