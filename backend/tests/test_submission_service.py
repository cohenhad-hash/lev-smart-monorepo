from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

from postgrest.exceptions import APIError
from app.modules.submissions import service


class SubmissionServiceTests(TestCase):
    def setUp(self):
        self.course, self.assignment, self.student, self.sid = (uuid4() for _ in range(4))
        self.client = MagicMock()
        self.admin = MagicMock()
        self.bucket = self.admin.storage.from_.return_value
        self.db_write = self.admin.table.return_value.insert.return_value.select.return_value.execute
        for name, value in (
            ("authorize_student", (self.client, self.student)),
            ("own_receipt", None),
            ("server_client", self.admin),
            ("uuid4", self.sid),
        ):
            patcher = patch.object(service, name, return_value=value)
            mock = patcher.start()
            self.addCleanup(patcher.stop)
            setattr(self, name, mock)
        self.path = f"{self.course}/{self.assignment}/{self.student}/{self.sid}"

    def invoke(self):
        return service.submit_file("token", self.course, self.assignment,
                                   "answer.pdf", "application/pdf", b"%PDF-1.7")

    def test_success_after_confirmed_database_row(self):
        row = {"id": str(self.sid), "size_bytes": 8}
        self.db_write.return_value.data = [row]
        self.assertEqual(self.invoke(), row)
        self.bucket.upload.assert_called_once_with(self.path, b"%PDF-1.7",
                                                    {"content-type": "application/pdf", "upsert": "false"})
        inserted = self.admin.table.return_value.insert.call_args.args[0]
        self.assertEqual(inserted["student_id"], str(self.student))
        self.assertEqual(inserted["storage_path"], self.path)
        self.assertNotIn("submitted_at", inserted)
        self.bucket.remove.assert_not_called()

    def test_duplicate_without_write(self):
        self.own_receipt.return_value = {"id": "existing"}
        with self.assertRaises(service.SubmissionConflict):
            self.invoke()
        self.bucket.upload.assert_not_called()

    def test_database_conflict_cleanup(self):
        self.db_write.side_effect = APIError({"code": "23505", "message": "duplicate", "details": "", "hint": ""})
        with self.assertRaises(service.SubmissionConflict):
            self.invoke()
        self.bucket.remove.assert_called_once_with([self.path])

    def test_revocation_at_insert_cleanup(self):
        self.db_write.side_effect = APIError({"code": "42501", "message": "forbidden", "details": "", "hint": ""})
        with self.assertRaises(service.SubmissionForbidden):
            self.invoke()
        self.bucket.remove.assert_called_once_with([self.path])

    def test_unknown_write_result_does_not_delete_potentially_committed_object(self):
        self.db_write.side_effect = TimeoutError("response lost")
        with self.assertRaises(service.SubmissionStoreUnavailable):
            self.invoke()
        self.bucket.remove.assert_not_called()

    def test_storage_error_does_not_write_metadata(self):
        self.bucket.upload.side_effect = RuntimeError("storage unavailable")
        with self.assertRaises(service.SubmissionStoreUnavailable):
            self.invoke()
        self.db_write.assert_not_called()
