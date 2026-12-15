import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.ai_assistant.explanation_router import explain
from app.modules.ai_assistant.explanations_prompts import build_explanation_prompt
from app.modules.ai_assistant.explanations_schemas import ExplanationRequest
from app.modules.ai_assistant.explanations_service import (
    ExplanationConfigurationError,
    ExplanationProviderError,
    explain_feedback,
)


def _mock_genai_client(response_text: str | None = None, side_effect: Exception | None = None):
    generate_content = AsyncMock(
        return_value=SimpleNamespace(text=response_text),
        side_effect=side_effect,
    )
    return SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content)
        )
    )


class TestAIExplanation(unittest.IsolatedAsyncioTestCase):
    def test_prompt_includes_submission_rubric_and_feedback(self):
        request = ExplanationRequest(
            submission_text="זיכרון RAM שומר נתונים גם כשהמחשב כבוי.",
            rubric_expectation="להסביר ש-RAM הוא זיכרון נדיף שנמחק בכיבוי.",
            feedback="ההסבר על תכונת הנדיפות של RAM שגוי.",
        )

        prompt = build_explanation_prompt(request)

        self.assertIn(request.submission_text, prompt)
        self.assertIn(request.rubric_expectation, prompt)
        self.assertIn(request.feedback, prompt)

    def test_request_schema_rejects_empty_fields(self):
        with self.assertRaises(ValidationError):
            ExplanationRequest(
                submission_text="",
                rubric_expectation="ציפייה מהמחוון",
                feedback="הערת משוב",
            )

    async def test_explain_feedback_with_exact_location(self):
        request = ExplanationRequest(
            submission_text="זיכרון RAM שומר נתונים גם כשהמחשב כבוי. זיכרון ROM מיועד לאחסון קבוע.",
            rubric_expectation="להסביר ש-RAM הוא זיכרון נדיף שנמחק בכיבוי.",
            feedback="תיארת לא נכון מה קורה לנתונים ב-RAM כשהמחשב נכבה.",
        )
        payload = {
            "explanation": "המחוון ציפה שתסבירי שזיכרון RAM הוא זיכרון נדיף. בעבודה כתבת שהוא שומר נתונים גם כשהמחשב כבוי, אבל בפועל המידע בו נמחק בכיבוי.",
            "error_location": "זיכרון RAM שומר נתונים גם כשהמחשב כבוי.",
        }
        client = _mock_genai_client(json.dumps(payload, ensure_ascii=False))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            result = await explain_feedback(request)

        self.assertEqual(result.explanation, payload["explanation"])
        self.assertEqual(result.error_location, payload["error_location"])

    async def test_explain_feedback_without_location(self):
        request = ExplanationRequest(
            submission_text="האינטרנט שינה את הדרך שבה אנשים מתקשרים ולומדים.",
            rubric_expectation="להציג לפחות שתי דוגמאות קונקרטיות להשפעת האינטרנט על למידה.",
            feedback="חסרות דוגמאות קונקרטיות בעבודה.",
        )
        payload = {
            "explanation": "המחוון ציפה לראות לפחות שתי דוגמאות מוחשיות. כתבת משפט כללי על השפעת האינטרנט, אך לא הוספת דוגמאות מהמציאות.",
            "error_location": None,
        }
        client = _mock_genai_client(json.dumps(payload, ensure_ascii=False))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            result = await explain_feedback(request)

        self.assertEqual(result.explanation, payload["explanation"])
        self.assertIsNone(result.error_location)

    async def test_explain_feedback_strips_non_verbatim_error_location(self):
        request = ExplanationRequest(
            submission_text="הפרויקט נכתב בפייתון בלבד.",
            rubric_expectation="להסביר את הארכיטקטורה של צד שרת וצד לקוח.",
            feedback="חסר הסבר על צד הלקוח.",
        )
        payload = {
            "explanation": "המחוון ציפה להסבר על שני הצדדים, ובעבודה התייחסת רק לפייתון.",
            "error_location": "ציטוט שלא באמת מופיע בעבודה",
        }
        client = _mock_genai_client(json.dumps(payload, ensure_ascii=False))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            result = await explain_feedback(request)

        self.assertIsNone(result.error_location)

    async def test_explain_feedback_missing_api_key_raises_config_error(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה",
            rubric_expectation="ציפייה מהמחוון",
            feedback="הערת משוב",
        )
        env = {k: v for k, v in os.environ.items() if k != "GOOGLE_API_KEY"}

        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(ExplanationConfigurationError):
                await explain_feedback(request)

    async def test_explain_feedback_provider_failure_raises_provider_error(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה",
            rubric_expectation="ציפייה מהמחוון",
            feedback="הערת משוב",
        )
        client = _mock_genai_client(side_effect=RuntimeError("upstream failure"))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            with self.assertRaises(ExplanationProviderError):
                await explain_feedback(request)

    async def test_explain_feedback_invalid_json_raises_provider_error(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה",
            rubric_expectation="ציפייה מהמחוון",
            feedback="הערת משוב",
        )
        client = _mock_genai_client("not-valid-json")

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            with self.assertRaises(ExplanationProviderError):
                await explain_feedback(request)

    async def test_router_maps_provider_error_to_502(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה",
            rubric_expectation="ציפייה מהמחוון",
            feedback="הערת משוב",
        )

        with patch(
            "app.modules.ai_assistant.explanation_router.explain_feedback",
            new=AsyncMock(side_effect=ExplanationProviderError("Gemini failed")),
        ):
            with self.assertRaises(HTTPException) as exc_info:
                await explain(request)

        self.assertEqual(exc_info.exception.status_code, 502)

    async def test_router_maps_config_error_to_503(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה",
            rubric_expectation="ציפייה מהמחוון",
            feedback="הערת משוב",
        )

        with patch(
            "app.modules.ai_assistant.explanation_router.explain_feedback",
            new=AsyncMock(side_effect=ExplanationConfigurationError("Missing key")),
        ):
            with self.assertRaises(HTTPException) as exc_info:
                await explain(request)

        self.assertEqual(exc_info.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
