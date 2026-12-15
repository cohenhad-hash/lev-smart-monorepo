import os
import unittest
from unittest.mock import patch

from app.modules.ai_assistant.file_processor import MAX_FILE_SIZE_BYTES
from tests.test_ai_evaluation_nfr import (
    UPLOAD_SLA_SECONDS,
    mock_genai_client,
    post_evaluate_asgi,
)


def make_exact_size_pdf(target_size_bytes: int) -> bytes:
    header = b"%PDF-1.4\n%"
    footer = b"\n%%EOF\n"
    padding_len = target_size_bytes - len(header) - len(footer)
    if padding_len < 0:
        raise ValueError("target_size_bytes too small for valid PDF header/footer")
    return header + (b"A" * padding_len) + footer


class TestFileUploadPerformanceAndSecurity(unittest.IsolatedAsyncioTestCase):
    async def test_10mb_pdf_uploads_and_validates_under_5_seconds(self):
        exact_10mb_pdf = make_exact_size_pdf(MAX_FILE_SIZE_BYTES)
        self.assertEqual(len(exact_10mb_pdf), 10 * 1024 * 1024)

        canned = {
            "total_score": 92,
            "max_score": 100,
            "overall_feedback": "העבודה התקבלה ונבדקה בהצלחה.",
            "criteria_results": [
                {"name": "נכונות התוכן", "score": 55, "max_score": 60, "feedback": "מדויק."},
                {"name": "בהירות והצגה", "score": 37, "max_score": 40, "feedback": "ברור."},
            ],
        }
        client = mock_genai_client(responses=[canned])

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.evaluation_service.genai.Client",
            return_value=client,
        ):
            status, data, elapsed = await post_evaluate_asgi(
                filename="exact_10mb_submission.pdf",
                file_bytes=exact_10mb_pdf,
                content_type="application/pdf",
                submission_id="perf-10mb-001",
            )

        print(f"[Task 126 Perf] 10MB PDF upload + validation elapsed: {elapsed:.3f}s (SLA < {UPLOAD_SLA_SECONDS:.1f}s)")
        self.assertEqual(status, 200)
        self.assertEqual(data["submission_id"], "perf-10mb-001")
        self.assertLess(elapsed, UPLOAD_SLA_SECONDS)

    async def test_rejects_file_over_10mb_by_one_byte(self):
        over_limit_pdf = make_exact_size_pdf(MAX_FILE_SIZE_BYTES + 1)
        status, data, _ = await post_evaluate_asgi(
            filename="over_10mb.pdf",
            file_bytes=over_limit_pdf,
            content_type="application/pdf",
        )
        self.assertEqual(status, 400)
        self.assertIn("10MB", data.get("detail", ""))

    async def test_security_rejects_forbidden_extensions(self):
        forbidden = [
            ("payload.exe", b"MZ\x90\x00", "application/octet-stream"),
            ("script.js", b"alert('xss')", "application/javascript"),
            ("page.html", b"<html><body>hi</body></html>", "text/html"),
            ("notes.txt", b"plain text", "text/plain"),
            ("run.sh", b"#!/bin/sh\necho hi", "text/x-shellscript"),
        ]
        for filename, content, mime in forbidden:
            with self.subTest(filename=filename):
                status, data, _ = await post_evaluate_asgi(
                    filename=filename,
                    file_bytes=content,
                    content_type=mime,
                )
                self.assertEqual(status, 400)
                self.assertIn("Unsupported file type", data.get("detail", ""))

    async def test_security_rejects_spoofed_extensions(self):
        spoofed = [
            ("malware_disguised.pdf", b"MZ\x90\x00not-a-pdf", "application/pdf", "valid PDF"),
            ("script_disguised.docx", b"<script>alert(1)</script>", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "invalid"),
            ("plain_disguised.pptx", b"not a zip archive", "application/vnd.openxmlformats-officedocument.presentationml.presentation", "invalid"),
        ]
        for filename, content, mime, expected_snippet in spoofed:
            with self.subTest(filename=filename):
                status, data, _ = await post_evaluate_asgi(
                    filename=filename,
                    file_bytes=content,
                    content_type=mime,
                )
                self.assertEqual(status, 400)
                self.assertIn(expected_snippet, data.get("detail", ""))

    @unittest.skip("Pending Tehila's Supabase Storage & Auth access-control tasks (not yet implemented in backend).")
    async def test_security_other_student_cannot_access_uploaded_file(self):
        pass


if __name__ == "__main__":
    unittest.main()
