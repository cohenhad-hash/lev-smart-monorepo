import json
import unittest
from pathlib import Path
from uuid import UUID

from app.modules.courses.schemas import Course
from app.modules.courses.service import filter_courses_for_user, update_course_status

COURSES_DIR = Path(__file__).parents[1] / "app" / "modules" / "courses"


class CourseVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (COURSES_DIR / "mock_users.json").open(encoding="utf-8") as users_file:
            cls.users = json.load(users_file)
        with (COURSES_DIR / "Course.json").open(encoding="utf-8") as course_file:
            cls.course_data = json.load(course_file)
        cls.sample_course = Course.model_validate(cls.course_data)

    def make_course(self, course_id, *, status="draft", lecturer_id=None, ta_ids=None):
        return self.sample_course.model_copy(
            update={
                "course_id": UUID(course_id),
                "status": status,
                "lecturer_id": UUID(lecturer_id) if lecturer_id else self.sample_course.lecturer_id,
                "ta_ids": [UUID(value) for value in (ta_ids or [])],
            }
        )

    def get_user(self, role):
        return next(user for user in self.users if user["role"] == role)

    def test_student_sees_only_enrolled_published_courses(self):
        student = self.get_user("student")
        enrolled_published = self.make_course(
            student["enrolledCourseIds"][0], status="published"
        )
        enrolled_draft = self.make_course(
            student["enrolledCourseIds"][1], status="draft"
        )
        unrelated_published = self.make_course(
            "10000000-0000-0000-0000-000000000003", status="published"
        )

        visible = filter_courses_for_user(
            student, [enrolled_published, enrolled_draft, unrelated_published]
        )

        self.assertEqual(visible, [enrolled_published])

    def test_lecturer_sees_drafts_from_taught_course_ids(self):
        lecturer = self.get_user("lecturer")
        taught_draft = self.make_course(lecturer["taughtCourseIds"][0], status="draft")
        unrelated_draft = self.make_course(
            "10000000-0000-0000-0000-000000000003",
            status="draft",
            lecturer_id="00000000-0000-0000-0000-000000000099",
        )

        self.assertEqual(
            filter_courses_for_user(lecturer, [taught_draft, unrelated_draft]),
            [taught_draft],
        )

    def test_lecturer_sees_course_matching_lecturer_id(self):
        lecturer = self.get_user("lecturer")
        assigned_draft = self.make_course(
            "20000000-0000-0000-0000-000000000001",
            lecturer_id=lecturer["id"],
        )
        unrelated_draft = self.make_course(
            "20000000-0000-0000-0000-000000000002",
            lecturer_id="00000000-0000-0000-0000-000000000099",
        )

        self.assertEqual(
            filter_courses_for_user(lecturer, [assigned_draft, unrelated_draft]),
            [assigned_draft],
        )

    def test_lecturer_sees_course_when_listed_in_ta_ids(self):
        lecturer = self.get_user("lecturer")
        assigned_draft = self.make_course(
            "30000000-0000-0000-0000-000000000001",
            lecturer_id="00000000-0000-0000-0000-000000000099",
            ta_ids=[lecturer["id"]],
        )

        self.assertEqual(filter_courses_for_user(lecturer, [assigned_draft]), [assigned_draft])

    def test_lecturer_can_update_course_listed_in_taught_course_ids(self):
        lecturer = self.get_user("lecturer")
        course = self.make_course(
            lecturer["taughtCourseIds"][0],
            lecturer_id="00000000-0000-0000-0000-000000000099",
        )
        persisted = []

        updated = update_course_status(
            course_id=course.course_id,
            user_id=UUID(lecturer["id"]),
            status="published",
            load=lambda _course_id: course,
            persist=lambda value: persisted.append(value) or value,
        )

        self.assertEqual(updated.status, "published")
        self.assertEqual(persisted, [updated])

    def test_admin_sees_all_draft_and_published_courses(self):
        admin = self.get_user("admin")
        courses = [
            self.make_course("40000000-0000-0000-0000-000000000001", status="draft"),
            self.make_course("40000000-0000-0000-0000-000000000002", status="published"),
        ]

        self.assertEqual(filter_courses_for_user(admin, courses), courses)

    def test_unknown_role_and_invalid_user_id_see_no_courses(self):
        courses = [self.sample_course]
        self.assertEqual(filter_courses_for_user(self.get_user("user"), courses), [])
        self.assertEqual(filter_courses_for_user({"id": "not-a-uuid", "role": "admin"}, courses), [])
        self.assertEqual(filter_courses_for_user({"role": "admin"}, courses), [])

    def test_empty_course_collection_returns_empty_list(self):
        self.assertEqual(filter_courses_for_user(self.get_user("admin"), []), [])


class CourseStatusAuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (COURSES_DIR / "mock_users.json").open(encoding="utf-8") as users_file:
            cls.users = json.load(users_file)
        with (COURSES_DIR / "Course.json").open(encoding="utf-8") as course_file:
            cls.course = Course.model_validate(json.load(course_file))

    def test_student_is_forbidden_from_publishing_or_drafting(self):
        student = next(user for user in self.users if user["role"] == "student")
        persisted = []

        for requested_status in ("published", "draft"):
            with self.subTest(status=requested_status):
                with self.assertRaises(PermissionError):
                    update_course_status(
                        course_id=self.course.course_id,
                        user_id=UUID(student["id"]),
                        status=requested_status,
                        load=lambda _course_id: self.course,
                        persist=persisted.append,
                    )

        self.assertEqual(persisted, [])


if __name__ == "__main__":
    unittest.main()
