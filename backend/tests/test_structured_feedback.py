import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app.modules.ai_assistant.feedback_router as feedback_router
import app.modules.ai_assistant.feedback_services as feedback_services
from app.main import app
from app.modules.ai_assistant.feedback_repository import load_feedback, save_feedback_points
from app.modules.ai_assistant.feedback_services import (
    FeedbackProviderError,
    generate_structured_feedback,
    parse_structured_feedback,
)
from app.modules.ai_assistant.file_processor import process_assignment_file
from app.modules.ai_assistant.repository import submission_repository
from app.modules.auth.security import get_current_user
from app.modules.ai_assistant.schemas import EvaluationCriteria

CRITERIA = [
    EvaluationCriteria(name="נכונות התוכן", description="המידע מדויק", max_score=60),
    EvaluationCriteria(name="בהירות והצגה", description="ההסבר ברור", max_score=40),
]

# Sample submissions: what Gemini answered for each one, and where every point must land.
SAMPLES = [
    {
        "name": "strong submission",
        "points": [
            {"type": "good", "criterion": "נכונות התוכן", "text": "כל ההגדרות נכונות."},
            {"type": "good", "criterion": "בהירות והצגה", "text": "המבנה ברור מאוד."},
            {"type": "improve", "criterion": "בהירות והצגה", "text": "אפשר להוסיף תרשים."},
        ],
        "expected": {"good": 2, "fix": 0, "improve": 1},
    },
    {
        "name": "weak submission",
        "points": [
            {"type": "fix", "criterion": "נכונות התוכן", "text": "ההגדרה של TLS שגויה."},
            {"type": "fix", "criterion": "בהירות והצגה", "text": "חסרות כותרות."},
            {"type": "improve", "criterion": "נכונות התוכן", "text": "כדאי להוסיף דוגמה."},
        ],
        "expected": {"good": 0, "fix": 2, "improve": 1},
    },
    {
        "name": "mixed submission",
        "points": [
            {"type": "good", "criterion": "נכונות התוכן", "text": "ההסבר על ההצפנה נכון."},
            {"type": "fix", "criterion": "בהירות והצגה", "text": "השקף השלישי עמוס."},
            {"type": "improve", "criterion": "בהירות והצגה", "text": "לקצר את המשפטים."},
        ],
        "expected": {"good": 1, "fix": 1, "improve": 1},
    },
]
AREAS = ("good", "fix", "improve")


def _gemini_text(points):
    return json.dumps({"points": points}, ensure_ascii=False)


class FakeFeedbackTable:
    """In-memory replacement for the Supabase feedback_points table."""

    def __init__(self):
        self.rows = []
        self.batches = 0

    def table(self, name):
        assert name == "feedback_points"
        self._filter = None
        return self

    def insert(self, rows):
        self.batches += 1
        created_at = f"2026-12-23T10:00:{self.batches:02d}+00:00"
        self._pending = [{**row, "created_at": created_at} for row in rows]
        return self

    def select(self, _columns):
        self._pending = None
        return self

    def eq(self, column, value):
        self._filter = (column, value)
        return self

    def order(self, column, desc=False):
        self._order = (column, desc)
        return self

    def execute(self):
        if self._pending is not None:
            self.rows.extend(self._pending)
            return SimpleNamespace(data=self._pending)
        column, value = self._filter
        data = [row for row in self.rows if row[column] == value]
        data.sort(key=lambda row: row["created_at"], reverse=True)
        return SimpleNamespace(data=data)


class StructuredFeedbackAreasTest(unittest.TestCase):
    def test_points_land_in_the_correct_area_for_each_sample(self):
        for sample in SAMPLES:
            with self.subTest(sample["name"]):
                feedback = parse_structured_feedback(_gemini_text(sample["points"]), CRITERIA)
                for area in AREAS:
                    points = getattr(feedback, area)
                    self.assertEqual(len(points), sample["expected"][area])
                    self.assertTrue(all(point.type == area for point in points))

    def test_generation_from_a_real_file_uses_the_same_areas(self):
        assignment = process_assignment_file("hw.pdf", b"%PDF-1.4\n% sample\n")
        sample = SAMPLES[2]
        generate_content = AsyncMock(return_value=SimpleNamespace(text=_gemini_text(sample["points"])))
        fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}), patch.object(
            feedback_services.genai, "Client", return_value=fake_client
        ):
            feedback = asyncio.run(generate_structured_feedback(assignment, "סיכום על TLS", CRITERIA))
        self.assertEqual([len(getattr(feedback, area)) for area in AREAS], [1, 1, 1])
        generate_content.assert_awaited_once()

    def test_unknown_area_or_criterion_is_rejected(self):
        bad_answers = [
            [{"type": "maybe", "criterion": "נכונות התוכן", "text": "לא ברור"}],
            [{"type": "fix", "criterion": "קריטריון שלא קיים", "text": "משהו"}],
            [{"type": "fix", "criterion": "נכונות התוכן", "text": "   "}],
            [],
        ]
        for points in bad_answers:
            with self.subTest(points=points):
                with self.assertRaises(FeedbackProviderError):
                    parse_structured_feedback(_gemini_text(points), CRITERIA)

    def test_saved_points_are_reloaded_in_the_same_areas(self):
        table = FakeFeedbackTable()
        for index, sample in enumerate(SAMPLES):
            feedback = parse_structured_feedback(_gemini_text(sample["points"]), CRITERIA)
            save_feedback_points(table, "stu-1", f"sub-{index}", feedback)

        for index, sample in enumerate(SAMPLES):
            with self.subTest(sample["name"]):
                reloaded = load_feedback(table, f"sub-{index}")
                for area in AREAS:
                    expected = [p["text"] for p in sample["points"] if p["type"] == area]
                    self.assertEqual([p.text for p in getattr(reloaded, area)], expected)

    def test_only_the_latest_feedback_is_reloaded(self):
        table = FakeFeedbackTable()
        for sample in SAMPLES[:2]:
            feedback = parse_structured_feedback(_gemini_text(sample["points"]), CRITERIA)
            save_feedback_points(table, "stu-1", "sub-1", feedback)
        reloaded = load_feedback(table, "sub-1")
        self.assertEqual([len(getattr(reloaded, area)) for area in AREAS], [0, 2, 1])
        self.assertIsNone(load_feedback(table, "unknown"))


class StructuredFeedbackApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.table = FakeFeedbackTable()
        record = submission_repository.save_submission_file(
            filename="hw.pdf",
            content_type="application/pdf",
            raw_bytes=b"%PDF-1.4\n",
            student_id="stu-1",
            assignment_id="hw1",
        )
        self.url = f"/api/ai/submissions/{record.file_id}/feedback"
        feedback = parse_structured_feedback(_gemini_text(SAMPLES[2]["points"]), CRITERIA)
        save_feedback_points(self.table, "stu-1", record.file_id, feedback)
        patcher = patch.object(feedback_router, "get_feedback_client", return_value=self.table)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(app.dependency_overrides.clear)

    def _login_as(self, user_id, role):
        app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "role": role}

    def test_owner_receives_points_in_three_areas(self):
        self._login_as("stu-1", "student")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        for point in SAMPLES[2]["points"]:
            self.assertIn(point["text"], [p["text"] for p in body[point["type"]]])

    def test_other_student_is_refused(self):
        self._login_as("stu-2", "student")
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_lecturer_can_read(self):
        self._login_as("lecturer-1", "lecturer")
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_login_is_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)


if __name__ == "__main__":
    unittest.main()