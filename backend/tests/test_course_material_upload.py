import unittest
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

COURSE_ID = UUID("10000000-0000-0000-0000-000000000001")
USER_ID = UUID("00000000-0000-0000-0000-000000000003")
FOLDER_ID = UUID("20000000-0000-0000-0000-000000000001")
MATERIAL_ID = UUID("30000000-0000-0000-0000-000000000001")
CREATED_AT = "2026-12-22T20:00:00Z"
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

    def post_upload(self, headers=None, filename="lecture.pdf", mime_type="application/pdf", content=b"%PDF"):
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


class CourseMaterialRepositoryTests(unittest.TestCase):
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
