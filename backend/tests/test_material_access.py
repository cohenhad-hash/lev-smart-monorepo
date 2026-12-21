import os
import sqlite3
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock
from uuid import uuid4

from app.modules.courses.materials import student_materials, MaterialMissing, NotEnrolled
from app.modules.courses.material_storage import private_file, InvalidObject, StorageUnavailable


class LocalQuery:
    """Translate the repository's small PostgREST query subset to local SQLite."""
    def __init__(self, db):
        self.db = db
        self.filters = {}
        self.sort = []
        self.cap = ""

    def table(self, name):
        query = LocalQuery(self.db)
        query.name = name
        return query

    def select(self, fields):
        self.fields = fields
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def order(self, key, desc=False):
        self.sort.append(key + (" DESC" if desc else " ASC"))
        return self

    def limit(self, count):
        self.cap = f" LIMIT {int(count)}"
        return self

    def execute(self):
        where = " AND ".join(k + "=?" for k in self.filters)
        order = " ORDER BY " + ",".join(self.sort) if self.sort else ""
        sql = f"SELECT {self.fields} FROM {self.name} WHERE {where}{order}{self.cap}"
        return SimpleNamespace(data=[dict(r) for r in self.db.execute(sql, tuple(self.filters.values()))])


class AccessTests(TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        self.client = LocalQuery(db)
        self.user, self.course, self.other, self.file = [str(uuid4()) for _ in range(4)]
        db.executescript("""
            CREATE TABLE course_enrollments(id, course_id, user_id, role);
            CREATE TABLE courses(id, status);
            CREATE TABLE course_materials(id, course_id, title, mime_type, created_at, storage_path,
                                          folder_id, original_filename, size_bytes);
        """)
        db.execute("INSERT INTO course_enrollments VALUES(1,?,?,'student')", (self.course, self.user))
        db.executemany("INSERT INTO courses VALUES(?, 'published')", [(self.course,), (self.other,)])
        db.execute("INSERT INTO course_materials VALUES(?,?,'A','document','2026-01-01',?,NULL,'a.pdf',1)",
                   (self.file, self.course, self.course + "/lecture.pdf"))

    def test_enrolled(self):
        rows = student_materials(self.client, self.user, self.course)
        self.assertEqual(rows[0]["id"], self.file)
        self.assertNotIn("storage_path", rows[0])

    def test_revocation(self):
        self.assertTrue(student_materials(self.client, self.user, self.course, self.file, file_only=True))
        self.client.db.execute("UPDATE course_enrollments SET role='ta'")
        with self.assertRaises(NotEnrolled):
            student_materials(self.client, self.user, self.course, self.file, file_only=True)

    def test_other_user_and_course(self):
        for user, course in [(self.other, self.course), (self.user, self.other)]:
            with self.assertRaises(NotEnrolled):
                student_materials(self.client, user, course, self.file, file_only=True)

    def test_wrong_file_even_when_enrolled_in_both(self):
        self.client.db.execute("INSERT INTO course_enrollments VALUES(2,?,?,'student')", (self.other, self.user))
        self.assertEqual(student_materials(self.client, self.user, self.other), [])
        for course, file_id in [(self.other, self.file), (self.course, str(uuid4()))]:
            with self.assertRaises(MaterialMissing):
                student_materials(self.client, self.user, course, file_id, file_only=True)


@patch.dict(os.environ, SUPABASE_URL="https://local.invalid", SUPABASE_ANON_KEY="test",
            COURSE_MATERIALS_BUCKET="private")
class StorageTests(TestCase):
    def row(self, key, name="lesson.txt", mime="text/plain"):
        return dict(storage_path=key, original_filename=name, folder_id=None, mime_type=mime)

    def test_private_formats(self):
        for ext, mime in [('pdf','application/pdf'), ('png','image/png'), ('jpg','image/jpeg'),
                          ('txt','text/plain'), ('html',None), ('docx',None)]:
            transport = Mock(return_value=SimpleNamespace(status_code=200, content=b"sample"))
            name = "file." + ext
            transport.return_value.json = lambda: {"signedURL": "/object/sign/file?token=test"}
            row = self.row(f"abc/root/{uuid4()}-{name}", name, mime or "application/octet-stream")
            self.assertEqual(private_file(row, "abc", "student", transport=transport),
                             (name, mime, b"sample"))
            self.assertFalse(transport.call_args.kwargs["follow_redirects"])
            self.assertEqual(transport.call_args_list[0].kwargs["headers"]["Authorization"], "Bearer student")

    def test_untrusted_paths_never_sent(self):
        transport = Mock()
        for value in ["other/a", "abc/../a", "abc/%252e%252e/a", "https://example.org/a",
                      "abc/%2e%2e/a", "https://local.invalid/storage/v1/object/public/private/abc/a"]:
            with self.assertRaises(InvalidObject):
                private_file(self.row(value), "abc", "student", transport=transport)
        transport.assert_not_called()

    def test_storage_errors(self):
        for code in [302, 403, 404, 500]:
            transport = Mock(return_value=SimpleNamespace(status_code=code))
            with self.assertRaises(InvalidObject if code in (403, 404) else StorageUnavailable):
                private_file(self.row(f"abc/root/{uuid4()}-a"), "abc", "student", transport=transport)
