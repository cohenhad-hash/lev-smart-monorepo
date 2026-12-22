import asyncio
import json
import os
import statistics
import time
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document

from app.main import app
from app.modules.ai_assistant.file_processor import MAX_FILE_SIZE_BYTES, process_assignment_file

UPLOAD_SLA_SECONDS = 5.0
EVALUATION_SLA_SECONDS = 10.0

SAMPLE_CRITERIA = [
    {"name": "נכונות התוכן", "description": "המידע מדויק ועונה על דרישות המטלה.", "max_score": 60},
    {"name": "בהירות והצגה", "description": "ההסבר ברור ומאורגן.", "max_score": 40},
]


def make_docx_bytes(paragraph_text: str) -> bytes:
    doc = Document()
    doc.add_paragraph(paragraph_text)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def make_zip_bomb_many_entries(entry_count: int = 2001) -> bytes:
    out = BytesIO()
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as archive:
        for i in range(entry_count):
            archive.writestr(f"f{i}.txt", "a")
    return out.getvalue()


def make_zip_bomb_large_uncompressed(size_bytes: int = 51 * 1024 * 1024) -> bytes:
    out = BytesIO()
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * size_bytes)
    return out.getvalue()


def build_multipart_body(
    *,
    filename: str,
    file_bytes: bytes,
    content_type: str,
    assignment_description: str,
    criteria_json: str,
    submission_id: str | None = None,
    boundary: str = "----LevSmartTestBoundary7MA4YWxkTrZu0gW",
) -> tuple[bytes, str]:
    chunks: list[bytes] = []

    def add_field(name: str, value: str) -> None:
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{value}\r\n".encode("utf-8")
        )

    chunks.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        + file_bytes
        + b"\r\n"
    )
    add_field("assignment_description", assignment_description)
    add_field("criteria_json", criteria_json)
    if submission_id is not None:
        add_field("submission_id", submission_id)
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))

    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


async def post_evaluate_asgi(
    *,
    filename: str,
    file_bytes: bytes,
    content_type: str = "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    assignment_description: str = "הסבירו את ההבדלים בין RAM ל-ROM.",
    criteria_json: str | None = None,
    submission_id: str | None = None,
) -> tuple[int, dict, float]:
    body, header_content_type = build_multipart_body(
        filename=filename,
        file_bytes=file_bytes,
        content_type=content_type,
        assignment_description=assignment_description,
        criteria_json=criteria_json or json.dumps(SAMPLE_CRITERIA, ensure_ascii=False),
        submission_id=submission_id,
    )

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/ai/evaluate",
        "raw_path": b"/api/ai/evaluate",
        "query_string": b"",
        "headers": [
            (b"host", b"testserver"),
            (b"content-type", header_content_type.encode("ascii")),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"accept", b"application/json"),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False
    status_code = 500
    response_chunks: list[bytes] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
        elif message["type"] == "http.response.body":
            response_chunks.append(message.get("body", b""))

    start = time.perf_counter()
    await app(scope, receive, send)
    elapsed = time.perf_counter() - start

    raw = b"".join(response_chunks).decode("utf-8")
    payload = json.loads(raw) if raw else {}
    return status_code, payload, elapsed


def mock_genai_client(responses: list[dict] | None = None, side_effect: Exception | None = None):
    if side_effect is not None:
        generate_content = AsyncMock(side_effect=side_effect)
    else:
        encoded = [SimpleNamespace(text=json.dumps(item, ensure_ascii=False)) for item in (responses or [])]
        if len(encoded) == 1:
            generate_content = AsyncMock(return_value=encoded[0])
        else:
            generate_content = AsyncMock(side_effect=encoded)

    return SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content)
        )
    )


class TestAIEvaluationNFR(unittest.IsolatedAsyncioTestCase):
    async def test_e2e_reupload_replaces_score_and_feedback_within_sla(self):
        v1_bytes = make_docx_bytes("זיכרון RAM שומר נתונים גם כשהמחשב כבוי.")
        v2_bytes = make_docx_bytes(
            "זיכרון RAM הוא זיכרון נדיף שנתוניו נמחקים בכיבוי, ואילו ROM שומר הוראות אתחול קבועות."
        )

        # Verify local file upload & extraction processing stays far under the 5-second upload SLA
        t0 = time.perf_counter()
        processed = process_assignment_file("revised.docx", v2_bytes)
        upload_elapsed = time.perf_counter() - t0
        self.assertLess(upload_elapsed, UPLOAD_SLA_SECONDS)
        self.assertIn("זיכרון נדיף", processed.extracted_text)

        v1_response = {
            "total_score": 65,
            "max_score": 100,
            "overall_feedback": "יש טעות בהגדרת RAM.",
            "criteria_results": [
                {"name": "נכונות התוכן", "score": 35, "max_score": 60, "feedback": "RAM הוא זיכרון נדיף."},
                {"name": "בהירות והצגה", "score": 30, "max_score": 40, "feedback": "קצר מדי."},
            ],
        }
        v2_response = {
            "total_score": 94,
            "max_score": 100,
            "overall_feedback": "התיקון מדויק וברור מאוד!",
            "criteria_results": [
                {"name": "נכונות התוכן", "score": 56, "max_score": 60, "feedback": "הבחנה מדויקת בין RAM ל-ROM."},
                {"name": "בהירות והצגה", "score": 38, "max_score": 40, "feedback": "ניסוח ברור ומסודר."},
            ],
        }

        client = mock_genai_client(responses=[v1_response, v2_response])
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.evaluation_service.genai.Client",
            return_value=client,
        ):
            status_v1, data_v1, elapsed_v1 = await post_evaluate_asgi(
                filename="assignment_v1.docx",
                file_bytes=v1_bytes,
                submission_id="sub-reupload-001",
            )
            status_v2, data_v2, elapsed_v2 = await post_evaluate_asgi(
                filename="assignment_v2.docx",
                file_bytes=v2_bytes,
                submission_id="sub-reupload-001",
            )

        self.assertEqual(status_v1, 200)
        self.assertEqual(status_v2, 200)
        self.assertEqual(data_v1["submission_id"], "sub-reupload-001")
        self.assertEqual(data_v2["submission_id"], "sub-reupload-001")
        self.assertEqual(data_v1["total_score"], 65)
        self.assertEqual(data_v2["total_score"], 94)
        self.assertNotEqual(data_v1["overall_feedback"], data_v2["overall_feedback"])
        self.assertLess(elapsed_v1, EVALUATION_SLA_SECONDS)
        self.assertLess(elapsed_v2, EVALUATION_SLA_SECONDS)

    async def test_security_rejects_zip_bomb_entry_count(self):
        bomb = make_zip_bomb_many_entries(2001)
        status, data, _ = await post_evaluate_asgi(filename="bomb.docx", file_bytes=bomb)
        self.assertEqual(status, 400)
        self.assertIn("unsafe size", data.get("detail", ""))

    async def test_security_rejects_zip_bomb_uncompressed_size(self):
        bomb = make_zip_bomb_large_uncompressed(51 * 1024 * 1024)
        status, data, _ = await post_evaluate_asgi(filename="bomb_large.docx", file_bytes=bomb)
        self.assertEqual(status, 400)
        self.assertIn("unsafe size", data.get("detail", ""))

    async def test_security_rejects_oversized_and_spoofed_files(self):
        status_big, data_big, _ = await post_evaluate_asgi(
            filename="huge.pdf",
            file_bytes=b"%PDF-" + (b"x" * MAX_FILE_SIZE_BYTES),
            content_type="application/pdf",
        )
        self.assertEqual(status_big, 400)
        self.assertIn("10MB", data_big.get("detail", ""))

        status_ext, _, _ = await post_evaluate_asgi(
            filename="malware.exe",
            file_bytes=b"MZ...",
            content_type="application/octet-stream",
        )
        self.assertEqual(status_ext, 400)

        status_spoof, data_spoof, _ = await post_evaluate_asgi(
            filename="fake.pdf",
            file_bytes=b"<html>not a pdf</html>",
            content_type="application/pdf",
        )
        self.assertEqual(status_spoof, 400)
        self.assertIn("valid PDF", data_spoof.get("detail", ""))

    async def test_security_errors_do_not_leak_secrets_or_tracebacks(self):
        valid_docx = make_docx_bytes("תוכן תקין לבדיקה.")
        fake_secret = "AIzaSySUPER_SECRET_KEY_DO_NOT_LEAK"
        client = mock_genai_client(side_effect=RuntimeError(f"Upstream error for key={fake_secret}"))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": fake_secret}, clear=False), patch(
            "app.modules.ai_assistant.evaluation_service.genai.Client",
            return_value=client,
        ):
            status_502, data_502, _ = await post_evaluate_asgi(filename="work.docx", file_bytes=valid_docx)

        self.assertEqual(status_502, 502)
        serialized = json.dumps(data_502)
        self.assertNotIn(fake_secret, serialized)
        self.assertNotIn("Traceback", serialized)

        env_no_key = {k: v for k, v in os.environ.items() if k != "GOOGLE_API_KEY"}
        with patch.dict(os.environ, env_no_key, clear=True):
            status_503, data_503, _ = await post_evaluate_asgi(filename="work.docx", file_bytes=valid_docx)
        self.assertEqual(status_503, 503)
        self.assertNotIn("Traceback", json.dumps(data_503))

    async def test_1000_concurrent_upload_requests_meet_sla(self):
        sample_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
        canned = {
            "total_score": 88,
            "max_score": 100,
            "overall_feedback": "עבודה טובה מאוד.",
            "criteria_results": [
                {"name": "נכונות התוכן", "score": 52, "max_score": 60, "feedback": "מדויק."},
                {"name": "בהירות והצגה", "score": 36, "max_score": 40, "feedback": "ברור."},
            ],
        }
        client = mock_genai_client(responses=[canned])

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.evaluation_service.genai.Client",
            return_value=client,
        ):
            results = await asyncio.gather(
                *[
                    post_evaluate_asgi(
                        filename=f"submission_{i}.pdf",
                        file_bytes=sample_pdf,
                        content_type="application/pdf",
                        submission_id=f"load-sub-{i}",
                    )
                    for i in range(1000)
                ]
            )

        statuses = [status for status, _, _ in results]
        latencies = [elapsed for _, _, elapsed in results]
        p95 = statistics.quantiles(latencies, n=20)[18]

        self.assertEqual(statuses.count(200), 1000)
        for i, (_, payload, _) in enumerate(results):
            self.assertEqual(payload["submission_id"], f"load-sub-{i}")
        self.assertLess(p95, UPLOAD_SLA_SECONDS)
        self.assertLess(max(latencies), EVALUATION_SLA_SECONDS)

    @unittest.skip("Pending Dina's Auth/Ownership middleware task (not yet implemented in backend).")
    async def test_security_middleware_blocks_unauthorized_reupload(self):
        pass

    @unittest.skip("Pending Dina's Storage/Encryption replace endpoint & DB repository tasks (not yet implemented in backend).")
    async def test_file_encryption_at_rest_on_replace_endpoint(self):
        pass


if __name__ == "__main__":
    unittest.main()
