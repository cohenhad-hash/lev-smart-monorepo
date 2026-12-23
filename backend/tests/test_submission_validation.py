import unittest
from datetime import datetime, timezone, timedelta
from io import BytesIO
from zipfile import ZipFile

from app.modules.submissions.validation import (
    MAX_SUBMISSION_BYTES, InvalidSubmission, SubmissionTooLarge,
    submission_status, validate_file, SubmissionForbidden, require_submission_permission,
)

PDF = b"%PDF-1.7\n"
PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff"


def package(path):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(path, "<document/>")
    return buffer.getvalue()


class SubmissionValidationTests(unittest.TestCase):
    def test_supported_types(self):
        for filename, mime, data in [
            ("answer.PDF", "application/pdf", PDF),
            ("answer.png", "image/png", PNG),
            ("answer.jpeg", "image/jpeg", JPEG),
            ("answer.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", package("word/document.xml")),
            ("answer.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation", package("ppt/presentation.xml")),
        ]:
            with self.subTest(filename=filename):
                self.assertEqual(validate_file(filename, mime, data), mime)

    def test_exact_limit_and_one_byte_over(self):
        data = PDF + b"x" * (MAX_SUBMISSION_BYTES - len(PDF))
        self.assertEqual(validate_file("answer.pdf", "application/pdf", data), "application/pdf")
        with self.assertRaises(SubmissionTooLarge):
            validate_file("answer.pdf", "application/pdf", data + b"x")

    def test_invalid_files(self):
        for filename, mime, data in [
            ("answer.pdf", "application/pdf", b""),
            ("answer.pdf", "application/pdf", b"<html/>"),
            ("answer.pdf", "image/png", PDF),
            ("answer.exe", "application/octet-stream", PDF),
            ("../answer.pdf", "application/pdf", PDF),
            ("bad\\answer.pdf", "application/pdf", PDF),
            ("bad\n.pdf", "application/pdf", PDF),
            ("answer.docx", None, package("ppt/presentation.xml")),
            ("answer.docx", None, b"not a zip"),
        ]:
            with self.subTest(filename=filename), self.assertRaises(InvalidSubmission):
                validate_file(filename, mime, data)

    def test_empty_browser_mime_still_requires_matching_bytes(self):
        self.assertEqual(validate_file("answer.pdf", "", PDF), "application/pdf")
        with self.assertRaises(InvalidSubmission):
            validate_file("answer.pdf", None, PNG)

    def test_statuses_from_server_timestamp_and_due_date(self):
        deadline = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
        self.assertEqual(submission_status(None, deadline), "not_submitted")
        self.assertEqual(submission_status(deadline - timedelta(seconds=1), deadline), "submitted")
        self.assertEqual(submission_status(deadline, deadline), "submitted")
        self.assertEqual(submission_status(deadline + timedelta(seconds=1), deadline), "submitted_late")
        self.assertEqual(submission_status(deadline, None), "submitted")
        with self.assertRaises(ValueError):
            submission_status(datetime(2026, 12, 23), deadline)

    def test_permission_guard(self):
        permitted = dict(authenticated_user_id="student-a", requested_course_id="course-a",
                         assignment_course_id="course-a", enrollment_user_id="student-a",
                         enrollment_course_id="course-a", enrollment_role="student",
                         course_status="published", assignment_available=True)
        self.assertIsNone(require_submission_permission(**permitted))
        for field, value in [("authenticated_user_id", ""), ("assignment_course_id", "course-b"),
                             ("assignment_course_id", None), ("enrollment_user_id", "student-b"),
                             ("enrollment_course_id", "course-b"), ("enrollment_role", "ta"),
                             ("enrollment_role", None), ("course_status", "draft"),
                             ("assignment_available", False)]:
            with self.subTest(field=field, value=value), self.assertRaises(SubmissionForbidden):
                require_submission_permission(**(permitted | {field: value}))


if __name__ == "__main__":
    unittest.main()
