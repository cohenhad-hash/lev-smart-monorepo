import json
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

import app.modules.ai_assistant.pre_evaluation_service as pre_service
from app.main import app
from app.modules.ai_assistant.evaluation_service import evaluate_assignment
from app.modules.ai_assistant.file_processor import process_assignment_file
from app.modules.ai_assistant.pre_evaluation_router import get_optional_user
from app.modules.ai_assistant.pre_evaluation_schemas import PreEvaluationResponse
from app.modules.ai_assistant.pre_evaluation_service import run_pre_evaluation
from app.modules.ai_assistant.schemas import EvaluationCriteria

CRITERIA = [
    EvaluationCriteria(name="נכונות התוכן", description="המידע מדויק", max_score=60),
    EvaluationCriteria(name="בהירות והצגה", description="ההסבר ברור", max_score=40),
]
CRITERIA_JSON = json.dumps([c.model_dump() for c in CRITERIA], ensure_ascii=False)
PDF_BYTES = b"%PDF-1.4\n% test assignment\n"
GEMINI_ANSWER = json.dumps(
    {
        "total_score": 74,
        "max_score": 100,
        "overall_feedback": "עבודה טובה, חסרות דוגמאות.",
        "criteria_results": [
            {"name": "נכונות התוכן", "score": 46, "max_score": 60, "feedback": "רוב המידע נכון."},
            {"name": "בהירות והצגה", "score": 28, "max_score": 40, "feedback": "כדאי להוסיף כותרות."},
        ],
    },
    ensure_ascii=False,
)


def _fake_gemini():
    generate_content = AsyncMock(return_value=SimpleNamespace(text=GEMINI_ANSWER))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    return client, generate_content


class FakeSupabase:
    def __init__(self):
        self.rows = []

    def table(self, name):
        assert name == "pre_evaluations"
        return self

    def insert(self, row):
        self._row = row
        return self

    def execute(self):
        saved = {**self._row, "id": f"pre-{len(self.rows) + 1}", "created_at": "2026-12-16T10:00:00+00:00"}
        self.rows.append(saved)
        return SimpleNamespace(data=[saved])


@patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"})
class TestPreEvaluationConsistency(unittest.IsolatedAsyncioTestCase):
    async def test_pre_and_final_use_same_engine_input_and_give_same_result(self):
        assignment = process_assignment_file("hw.pdf", PDF_BYTES)
        client, generate_content = _fake_gemini()

        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client):
            final = await evaluate_assignment(assignment, "סיכום נושא", CRITERIA)
            pre = await run_pre_evaluation(assignment, "סיכום נושא", CRITERIA, assignment_id="hw1")

        final_call, pre_call = generate_content.await_args_list
        self.assertEqual(final_call.kwargs["contents"], pre_call.kwargs["contents"])
        self.assertEqual(final_call.kwargs["model"], pre_call.kwargs["model"])
        self.assertEqual(pre.evaluation, final)

    async def test_pre_evaluation_is_never_final_or_locked(self):
        assignment = process_assignment_file("hw.pdf", PDF_BYTES)
        client, _ = _fake_gemini()

        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client):
            pre = await run_pre_evaluation(assignment, "סיכום נושא", CRITERIA)

        self.assertFalse(pre.is_final)
        self.assertFalse(pre.submission_locked)
        with self.assertRaises(ValidationError):
            PreEvaluationResponse(evaluation=pre.evaluation, is_final=True)


@patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"})
class TestPreEvaluationEndpoint(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)

    def _post(self, criteria_json=CRITERIA_JSON, headers=None):
        return self.api.post(
            "/api/ai/pre-evaluate",
            files={"file": ("hw.pdf", PDF_BYTES, "application/pdf")},
            data={"assignment_description": "סיכום נושא", "criteria_json": criteria_json, "assignment_id": "hw1"},
            headers=headers or {},
        )

    def test_response_time_without_ai_latency(self):
        client, _ = _fake_gemini()
        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client):
            durations = []
            for _ in range(20):
                start = time.perf_counter()
                response = self._post()
                durations.append(time.perf_counter() - start)
                self.assertEqual(response.status_code, 200)

        self.assertLess(max(durations), 0.5)

    def test_each_pre_evaluation_is_saved_as_new_history_row(self):
        client, _ = _fake_gemini()
        storage = FakeSupabase()
        app.dependency_overrides[get_optional_user] = lambda: {"id": "student-1", "role": "student"}
        self.addCleanup(app.dependency_overrides.clear)
        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client), \
             patch.object(pre_service, "get_pre_evaluation_client", return_value=storage):
            first = self._post(headers={"Authorization": "Bearer token"}).json()
            second = self._post(headers={"Authorization": "Bearer token"}).json()

        self.assertTrue(first["saved"])
        self.assertNotEqual(first["pre_evaluation_id"], second["pre_evaluation_id"])
        self.assertEqual(len(storage.rows), 2)
        self.assertEqual(storage.rows[0]["student_id"], "student-1")

    def test_without_login_result_is_returned_but_not_saved(self):
        client, _ = _fake_gemini()
        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client):
            body = self._post().json()

        self.assertFalse(body["saved"])
        self.assertEqual(body["evaluation"]["total_score"], 74)

    def test_invalid_login_is_rejected_before_calling_ai(self):
        client, generate_content = _fake_gemini()
        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client), \
            patch.dict(os.environ, {"JWT_SECRET": "x" * 32}):
            response = self._post(headers={"Authorization": "Bearer bad"})

        self.assertEqual(response.status_code, 401)
        generate_content.assert_not_awaited()

    def test_invalid_rubric_is_rejected_before_calling_ai(self):
        client, generate_content = _fake_gemini()
        with patch("app.modules.ai_assistant.evaluation_service.genai.Client", return_value=client):
            for bad in ["[]", "{}", "[1]", "not json"]:
                self.assertEqual(self._post(criteria_json=bad).status_code, 400)

        generate_content.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()