from unittest import TestCase
from unittest.mock import MagicMock, call
from uuid import uuid4

from app.modules.courses.materials import MaterialMissing, NotEnrolled, student_materials


class MaterialTests(TestCase):
    def setUp(self):
        self.user, self.course, self.file = uuid4(), uuid4(), uuid4()
        self.db = MagicMock()
        self.enrollment, self.files, self.course_query = MagicMock(), MagicMock(), MagicMock()
        self.db.table.side_effect = {
            "course_enrollments": self.enrollment, "course_materials": self.files, "courses": self.course_query
        }.__getitem__
        for query in (self.enrollment, self.files, self.course_query):
            for method in ("select", "eq", "limit", "order"):
                getattr(query, method).return_value = query
        self.enrollment.execute.return_value.data = [{"id": "enrollment"}]
        self.course_query.execute.return_value.data = [{"status": "Published"}]
        self.files.execute.return_value.data = []

    def test_list_checks_identity_role_and_course(self):
        row = {"id": str(self.file), "title": "lecture"}
        self.files.execute.return_value.data = [row]
        self.assertEqual(student_materials(self.db, self.user, self.course), [row])
        self.assertEqual(self.enrollment.eq.call_args_list, [
            call("course_id", str(self.course)), call("user_id", str(self.user)),
            call("role", "student")
        ])
        self.files.eq.assert_called_once_with("course_id", str(self.course))
        self.files.select.assert_called_once_with("id, title, original_filename, folder_id, mime_type, size_bytes, created_at")

    def test_empty(self):
        self.assertEqual(student_materials(self.db, self.user, self.course), [])

    def test_no_enrollment_blocks_both_reads(self):
        self.enrollment.execute.return_value.data = []
        for material in (None, self.file):
            with self.assertRaises(NotEnrolled):
                student_materials(self.db, self.user, self.course, material)
        self.files.select.assert_not_called()

    def test_missing_or_foreign_id_scoped_to_course(self):
        with self.assertRaises(MaterialMissing):
            student_materials(self.db, self.user, self.course, self.file)
        self.assertEqual(self.files.eq.call_args_list, [
            call("course_id", str(self.course)), call("id", str(self.file))
        ])

    def test_detail(self):
        row = {"id": str(self.file)}
        self.files.execute.return_value.data = [row]
        self.assertEqual(student_materials(self.db, self.user, self.course, self.file), row)

    def test_failed_enrollment_query_stops_read(self):
        self.enrollment.execute.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            student_materials(self.db, self.user, self.course)
        self.files.select.assert_not_called()
