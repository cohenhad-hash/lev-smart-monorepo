import io
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from supabase import SupabaseException

from app.modules.courses.repository import (
    CourseFolderNotFoundError,
    CourseMaterialPermissionError,
    CourseStoreError,
    persist_course_material_upload,
)
from app.modules.courses.router import router
from app.modules.courses.service import MAX_COURSE_MATERIAL_SIZE_BYTES

COURSE_ID = UUID("10000000-0000-0000-0000-000000000001")
USER_ID = UUID("00000000-0000-0000-0000-000000000003")
FOLDER_ID = UUID("20000000-0000-0000-0000-000000000001")
MATERIAL_ID = UUID("30000000-0000-0000-0000-000000000001")
CREATED_AT = "2026-12-22T20:00:00Z"


def make_zip_file(member_name):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member_name, b"test content")
    return buffer.getvalue()


SUPPORTED_FILES = (
    ("lecture.pdf", "application/pdf", b"%PDF-1.7\n"),
    (
        "lecture.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        make_zip_file("word/document.xml"),
    ),
    (
        "lecture.pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        make_zip_file("ppt/presentation.xml"),
    ),
    ("image.png", "image/png", b"\x89PNG\r\n\x1a\n" + b"test image"),
    ("image.jpg", "image/jpeg", b"\xff\xd8\xff" + b"test image"),
)

MATERIAL_RECORD = {
    "id": str(MATERIAL_ID),
    "course_id": str(COURSE_ID),
    "folder_id": None,
    "title": "Lecture",
    "original_filename": "lecture.pdf",
    "storage_path": f"{COURSE_ID}/root/material-uuid-lecture.pdf",
    "mime_type": "application/pdf",
    "size_bytes": 4,
    "uploaded_by": str(USER_ID),
    "created_at": CREATED_AT,
    "updated_at": CREATED_AT,
}


class CourseMaterialUploadApiTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def post_upload(
        self,
        headers=None,
        filename="lecture.pdf",
        mime_type="application/pdf",
        content=b"%PDF-1.7\n",
    ):
        return self.client.post(
            f"/api/courses/{COURSE_ID}/materials",
            headers=headers or {},
            data={"title": "  Lecture  "},
            files={"file": (filename, content, mime_type)},
        )

    def test_requires_authenticated_bearer_token(self):
        response = self.post_upload()
        self.assertEqual(response.status_code, 401)

    def test_rejects_file_over_limit(self):
        with patch(
            "app.modules.courses.router.MAX_COURSE_MATERIAL_SIZE_BYTES",
            3,
        ):
            response = self.post_upload(
                headers={"Authorization": "Bearer valid-token"},
            )
        self.assertEqual(response.status_code, 413)

    def test_exact_25_mib_upload_is_allowed_and_one_byte_over_is_rejected(self):
        prefix = b"%PDF-1.7\n"
        exact_limit_content = prefix + b"x" * (
            MAX_COURSE_MATERIAL_SIZE_BYTES - len(prefix)
        )
        with patch(
            "app.modules.courses.service.get_authenticated_client",
            return_value=(object(), USER_ID),
        ), patch(
            "app.modules.courses.service.persist_course_material_upload",
            return_value=MATERIAL_RECORD,
        ):
            response = self.post_upload(
                headers={"Authorization": "Bearer valid-token"},
                content=exact_limit_content,
            )

        self.assertEqual(response.status_code, 201)
        over_limit_response = self.post_upload(
            headers={"Authorization": "Bearer valid-token"},
            content=exact_limit_content + b"x",
        )
        self.assertEqual(over_limit_response.status_code, 413)

    def test_upload_returns_created_metadata_and_sanitized_storage_path(self):
        with patch(
            "app.modules.courses.service.get_authenticated_client",
            return_value=(object(), USER_ID),
        ), patch(
            "app.modules.courses.service.persist_course_material_upload",
            return_value=MATERIAL_RECORD,
        ) as persist:
            response = self.post_upload(
                headers={"Authorization": "Bearer valid-token"},
                filename="lecture notes.pdf",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["uploaded_by"], str(USER_ID))
        arguments = persist.call_args.kwargs
        self.assertEqual(arguments["title"], "Lecture")
        self.assertEqual(arguments["original_filename"], "lecture notes.pdf")
        self.assertEqual(arguments["user_id"], USER_ID)
        self.assertEqual(arguments["mime_type"], "application/pdf")
        self.assertRegex(
            arguments["storage_path"],
            rf"^{COURSE_ID}/root/[0-9a-f-]+-lecture_notes\.pdf$",
        )

    def test_rejects_mime_extension_mismatch(self):
        with patch(
            "app.modules.courses.service.get_authenticated_client",
            return_value=(object(), USER_ID),
        ), patch(
            "app.modules.courses.service.persist_course_material_upload"
        ) as persist:
            response = self.post_upload(
                headers={"Authorization": "Bearer valid-token"},
                filename="lecture.pdf",
                mime_type="image/png",
            )

        self.assertEqual(response.status_code, 400)
        persist.assert_not_called()

    def test_rejects_unauthorized_course_upload(self):
        with patch(
            "app.modules.courses.service.get_authenticated_client",
            return_value=(object(), USER_ID),
        ), patch(
            "app.modules.courses.service.persist_course_material_upload",
            side_effect=CourseMaterialPermissionError("forbidden"),
        ):
            response = self.post_upload(
                headers={"Authorization": "Bearer valid-token"},
            )
        self.assertEqual(response.status_code, 403)

    def test_accepts_all_supported_file_signatures(self):
        for filename, mime_type, content in SUPPORTED_FILES:
            with self.subTest(filename=filename), patch(
                "app.modules.courses.service.get_authenticated_client",
                return_value=(object(), USER_ID),
            ), patch(
                "app.modules.courses.service.persist_course_material_upload",
                return_value=MATERIAL_RECORD,
            ):
                response = self.post_upload(
                    headers={"Authorization": "Bearer valid-token"},
                    filename=filename,
                    mime_type=mime_type,
                    content=content,
                )
                self.assertEqual(response.status_code, 201, response.text)

    def test_rejects_invalid_file_signatures(self):
        for filename, mime_type, _content in SUPPORTED_FILES:
            with self.subTest(filename=filename), patch(
                "app.modules.courses.service.get_authenticated_client",
                return_value=(object(), USER_ID),
            ), patch(
                "app.modules.courses.service.persist_course_material_upload"
            ) as persist:
                response = self.post_upload(
                    headers={"Authorization": "Bearer valid-token"},
                    filename=filename,
                    mime_type=mime_type,
                    content=b"not a supported file signature",
                )
                self.assertEqual(response.status_code, 400)
                persist.assert_not_called()


class CourseMaterialRepositoryTests(unittest.TestCase):
    def _make_repository_client(
        self,
        *,
        lecturer_id=None,
        ta_ids=None,
        enrollment_rows=None,
        insert_error=None,
        remove_error=None,
    ):
        client = SimpleNamespace(
            uploaded_paths=[],
            removed_paths=[],
            insert_payload=None,
            enrollment_filters=None,
        )
        course = {
            "lecturer_id": str(lecturer_id or "another-user"),
            "ta_ids": [str(value) for value in (ta_ids or [])],
        }

        class FakeQuery:
            def __init__(self, table_name):
                self.table_name = table_name
                self.filters = {}
                self.payload = None

            def select(self, _fields):
                return self

            def eq(self, field, value):
                self.filters[field] = value
                return self

            def limit(self, _count):
                return self

            def insert(self, payload):
                self.payload = payload
                return self

            def execute(self):
                if self.table_name == "courses":
                    return SimpleNamespace(data=[course])
                if self.table_name == "course_enrollments":
                    client.enrollment_filters = self.filters
                    return SimpleNamespace(data=enrollment_rows or [])
                if self.table_name == "course_folders":
                    return SimpleNamespace(data=[])
                if insert_error is not None:
                    raise insert_error
                client.insert_payload = self.payload
                return SimpleNamespace(data=[MATERIAL_RECORD])

        class FakeBucket:
            def upload(self, path, _content, _options):
                client.uploaded_paths.append(path)

            def remove(self, paths):
                client.removed_paths.extend(paths)
                if remove_error is not None:
                    raise remove_error

        bucket = FakeBucket()
        client.table = lambda name: FakeQuery(name)
        client.storage = SimpleNamespace(from_=lambda _bucket_name: bucket)
        return client

    def _persist_with_client(self, client, user_id=USER_ID):
        with patch(
            "app.modules.courses.repository._get_supabase_client",
            return_value=client,
        ):
            return persist_course_material_upload(
                course_id=COURSE_ID,
                folder_id=None,
                user_id=user_id,
                title="Lecture",
                original_filename="lecture.pdf",
                storage_path=f"{COURSE_ID}/root/material-uuid-lecture.pdf",
                mime_type="application/pdf",
                content=b"%PDF-1.7\n",
            )

    def test_lecturer_and_course_ta_ids_can_upload(self):
        for role, client in (
            ("lecturer", self._make_repository_client(lecturer_id=USER_ID)),
            ("ta_ids", self._make_repository_client(ta_ids=[USER_ID])),
        ):
            with self.subTest(role=role):
                self._persist_with_client(client)
                self.assertEqual(
                    client.uploaded_paths,
                    [f"{COURSE_ID}/root/material-uuid-lecture.pdf"],
                )

    def test_unassigned_user_cannot_upload(self):
        client = self._make_repository_client(lecturer_id="another-user")
        with self.assertRaises(CourseMaterialPermissionError):
            self._persist_with_client(client)
        self.assertEqual(client.uploaded_paths, [])

    def test_failed_rollback_logs_possible_orphan_and_preserves_insert_error(self):
        storage_path = f"{COURSE_ID}/root/material-uuid-lecture.pdf"
        client = self._make_repository_client(
            lecturer_id=USER_ID,
            insert_error=SupabaseException("database insert failed"),
            remove_error=SupabaseException("storage rollback failed"),
        )
        with self.assertLogs("app.modules.courses.repository", level="ERROR") as logs:
            with self.assertRaises(CourseStoreError) as raised:
                self._persist_with_client(client)

        self.assertIsInstance(raised.exception.__cause__, SupabaseException)
        self.assertEqual(str(raised.exception.__cause__), "database insert failed")
        self.assertEqual(client.uploaded_paths, [storage_path])
        self.assertEqual(client.removed_paths, [storage_path])
        self.assertIn("possible orphaned object", logs.output[0])
        self.assertIn(f"storage_path={storage_path}", logs.output[0])

    def test_enrolled_ta_can_upload_to_a_course_folder(self):
        stored_material = {
            **MATERIAL_RECORD,
            "folder_id": str(FOLDER_ID),
            "storage_path": f"{COURSE_ID}/{FOLDER_ID}/material-uuid-lecture.pdf",
        }

        class FakeQuery:
            def __init__(self, client, table):
                self.client = client
                self.table_name = table
                self.filters = {}
                self.payload = None

            def select(self, _fields):
                return self

            def eq(self, field, value):
                self.filters[field] = value
                return self

            def limit(self, _count):
                return self

            def insert(self, payload):
                self.payload = payload
                return self

            def execute(self):
                if self.table_name == "courses":
                    return SimpleNamespace(
                        data=[{"lecturer_id": "another-user", "ta_ids": []}]
                    )
                if self.table_name == "course_enrollments":
                    self.client.enrollment_filters = self.filters
                    return SimpleNamespace(data=[{"role": "ta"}])
                if self.table_name == "course_folders":
                    self.client.folder_filters = self.filters
                    return SimpleNamespace(data=[{"id": str(FOLDER_ID)}])
                self.client.insert_payload = self.payload
                return SimpleNamespace(data=[stored_material])

        class FakeBucket:
            def __init__(self):
                self.uploaded = []

            def upload(self, path, _content, _options):
                self.uploaded.append(path)

            def remove(self, _paths):
                raise AssertionError("unexpected storage rollback")

        bucket = FakeBucket()
        client = SimpleNamespace(
            table=lambda name: FakeQuery(client, name),
            storage=SimpleNamespace(from_=lambda _bucket_name: bucket),
        )
        with patch(
            "app.modules.courses.repository._get_supabase_client",
            return_value=client,
        ):
            result = persist_course_material_upload(
                course_id=COURSE_ID,
                folder_id=FOLDER_ID,
                user_id=USER_ID,
                title="Lecture",
                original_filename="lecture.pdf",
                storage_path=f"{COURSE_ID}/{FOLDER_ID}/material-uuid-lecture.pdf",
                mime_type="application/pdf",
                content=b"%PDF",
            )

        self.assertEqual(result, stored_material)
        self.assertEqual(client.insert_payload["uploaded_by"], str(USER_ID))
        self.assertEqual(client.insert_payload["folder_id"], str(FOLDER_ID))
        self.assertEqual(client.enrollment_filters["role"], "ta")
        self.assertEqual(client.folder_filters["course_id"], str(COURSE_ID))
        self.assertEqual(bucket.uploaded, [stored_material["storage_path"]])

    def test_removes_uploaded_object_when_database_insert_fails(self):
        class FakeQuery:
            def __init__(self, table):
                self.table_name = table
                self.filters = {}

            def select(self, _fields):
                return self

            def eq(self, field, value):
                self.filters[field] = value
                return self

            def limit(self, _count):
                return self

            def insert(self, _data):
                return self

            def execute(self):
                if self.table_name == "courses":
                    return SimpleNamespace(
                        data=[{"lecturer_id": str(USER_ID), "ta_ids": []}]
                    )
                if self.table_name == "course_enrollments":
                    return SimpleNamespace(data=[])
                raise SupabaseException("insert failed")

        class FakeBucket:
            def __init__(self):
                self.uploaded = []
                self.removed = []

            def upload(self, path, _content, _options):
                self.uploaded.append(path)

            def remove(self, paths):
                self.removed.extend(paths)

        bucket = FakeBucket()
        client = SimpleNamespace(
            table=lambda name: FakeQuery(name),
            storage=SimpleNamespace(from_=lambda _bucket_name: bucket),
        )
        with patch(
            "app.modules.courses.repository._get_supabase_client",
            return_value=client,
        ):
            with self.assertRaises(CourseStoreError):
                persist_course_material_upload(
                    course_id=COURSE_ID,
                    folder_id=None,
                    user_id=USER_ID,
                    title="Lecture",
                    original_filename="lecture.pdf",
                    storage_path=f"{COURSE_ID}/root/material-uuid-lecture.pdf",
                    mime_type="application/pdf",
                    content=b"%PDF",
                )

        self.assertEqual(bucket.uploaded, [f"{COURSE_ID}/root/material-uuid-lecture.pdf"])
        self.assertEqual(bucket.removed, bucket.uploaded)

    def test_rejects_folder_from_another_course_before_upload(self):
        class FakeQuery:
            def __init__(self, table):
                self.table_name = table
                self.filters = {}

            def select(self, _fields):
                return self

            def eq(self, field, value):
                self.filters[field] = value
                return self

            def limit(self, _count):
                return self

            def execute(self):
                if self.table_name == "courses":
                    return SimpleNamespace(
                        data=[{"lecturer_id": str(USER_ID), "ta_ids": []}]
                    )
                if self.table_name == "course_enrollments":
                    return SimpleNamespace(data=[])
                return SimpleNamespace(data=[])

        class FakeClient:
            def __init__(self):
                self.storage = SimpleNamespace(
                    from_=lambda _bucket_name: self.fail("unexpected storage upload")
                )

            def table(self, name):
                return FakeQuery(name)

            @staticmethod
            def fail(message):
                raise AssertionError(message)

        with patch(
            "app.modules.courses.repository._get_supabase_client",
            return_value=FakeClient(),
        ):
            with self.assertRaises(CourseFolderNotFoundError):
                persist_course_material_upload(
                    course_id=COURSE_ID,
                    folder_id=FOLDER_ID,
                    user_id=USER_ID,
                    title="Lecture",
                    original_filename="lecture.pdf",
                    storage_path=f"{COURSE_ID}/{FOLDER_ID}/material-uuid-lecture.pdf",
                    mime_type="application/pdf",
                    content=b"%PDF",
                )


if __name__ == "__main__":
    unittest.main()
