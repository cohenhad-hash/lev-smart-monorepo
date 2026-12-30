import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.ai_assistant.explanation_router import explain
from app.modules.ai_assistant.explanations_prompts import (
    build_explanation_prompt,
    build_generic_example_instructions,
)
from app.modules.ai_assistant.explanations_schemas import (
    ExplanationExample,
    ExplanationRequest,
)
from app.modules.ai_assistant.explanations_service import (
    DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE,
    ExplanationConfigurationError,
    ExplanationProviderError,
    explain_feedback,
    find_leaked_submission_names,
    validate_example,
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

    def test_generic_example_prompt_includes_error_type_and_anti_copy_rules(self):
        instructions = build_generic_example_instructions(
            error_type="פירוק יחס M:N לטבלת קשר",
            forbidden_terms=["VetClinic", "PetPatients"],
        )
        self.assertIn("M:N", instructions)
        self.assertIn("PK+FK", instructions)
        self.assertIn("VetClinic", instructions)
        self.assertIn("גנרית", instructions)

    async def test_explain_feedback_returns_structured_mn_example_with_pk_fk(self):
        request = ExplanationRequest(
            submission_text="בטבלת VetClinic חיברתי ישירות בין PetPatients לבין MedicalTreatments ביחס M:N.",
            rubric_expectation="לפרק כל יחס M:N לטבלת קשר עם PK ו-FK.",
            feedback="יחס ה-M:N לא פורק לטבלת קשר.",
            error_type="פירוק יחס M:N",
        )
        payload = {
            "explanation": "המחוון ציפה שתפרקי את יחס ה-M:N לטבלת קשר נפרדת.",
            "error_location": "חיברתי ישירות בין PetPatients לבין MedicalTreatments ביחס M:N.",
            "example": {
                "error_type": "פירוק יחס M:N לטבלת קשר",
                "title": "דוגמה גנרית: קישור בין ספרים למחברים",
                "before": {
                    "label": "לפני – מצב שגוי",
                    "summary": "שתי טבלאות עם ניסיון קישור ישיר ליחס רבים-לרבים.",
                    "tables": [
                        {
                            "name": "Books",
                            "columns": [
                                {"name": "book_id", "key_type": "PK", "references": None},
                                {"name": "author_ids", "key_type": "NONE", "references": None},
                            ],
                        },
                        {
                            "name": "Authors",
                            "columns": [
                                {"name": "author_id", "key_type": "PK", "references": None},
                                {"name": "author_name", "key_type": "NONE", "references": None},
                            ],
                        },
                    ],
                    "code": None,
                },
                "after": {
                    "label": "אחרי – מצב מתוקן",
                    "summary": "נוספה טבלת קשר BookAuthors עם מפתח מורכב PK+FK.",
                    "tables": [
                        {
                            "name": "Books",
                            "columns": [
                                {"name": "book_id", "key_type": "PK", "references": None},
                                {"name": "title", "key_type": "NONE", "references": None},
                            ],
                        },
                        {
                            "name": "Authors",
                            "columns": [
                                {"name": "author_id", "key_type": "PK", "references": None},
                                {"name": "author_name", "key_type": "NONE", "references": None},
                            ],
                        },
                        {
                            "name": "BookAuthors",
                            "columns": [
                                {"name": "book_id", "key_type": "PK+FK", "references": "Books.book_id"},
                                {"name": "author_id", "key_type": "PK+FK", "references": "Authors.author_id"},
                            ],
                        },
                    ],
                    "code": None,
                },
                "keys_summary": ["BookAuthors מחזיקה PK+FK לשתי הטבלאות."],
                "steps": [
                    {"step_number": 1, "title": "הפרדת ישויות", "description": "לכל ישות טבלה עם PK משלה."},
                    {"step_number": 2, "title": "יצירת טבלת קשר", "description": "מוסיפים טבלה שלישית עם PK+FK."},
                ],
            },
        }
        client = _mock_genai_client(json.dumps(payload, ensure_ascii=False))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            result = await explain_feedback(request)

        self.assertIsNotNone(result.example)
        self.assertIsNone(result.example_unavailable_message)
        self.assertEqual(len(result.example.after.tables), 3)
        self.assertEqual(find_leaked_submission_names(result.example, request.submission_text), [])

    async def test_validation_rejects_identical_and_incomplete_examples_with_fallback(self):
        request = ExplanationRequest(
            submission_text="יחס M:N לא פורק בין טבלאות.",
            rubric_expectation="לפרק יחס M:N לטבלת קשר.",
            feedback="חסר פירוק M:N.",
        )
        identical = ExplanationExample.model_validate(
            {
                "error_type": "פירוק יחס M:N",
                "title": "דוגמה זהה",
                "before": {
                    "label": "לפני",
                    "summary": "מצב לפני",
                    "tables": [{"name": "Books", "columns": [{"name": "book_id", "key_type": "PK"}]}],
                },
                "after": {
                    "label": "אחרי",
                    "summary": "מצב אחרי",
                    "tables": [{"name": "Books", "columns": [{"name": "book_id", "key_type": "PK"}]}],
                },
                "steps": [{"step_number": 1, "title": "שלב", "description": "תיאור"}],
            }
        )
        validated, msg = validate_example(identical, request)
        self.assertIsNone(validated)
        self.assertEqual(msg, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE)

        # Explicit null example returns clear unavailable message while preserving explanation
        client = _mock_genai_client(
            json.dumps(
                {"explanation": "הסבר ברור ותקין.", "error_location": None, "example": None},
                ensure_ascii=False,
            )
        )
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            res = await explain_feedback(request)
        self.assertEqual(res.explanation, "הסבר ברור ותקין.")
        self.assertIsNone(res.example)
        self.assertEqual(res.example_unavailable_message, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE)

    async def test_validation_detects_leaked_submission_names_and_retries_generically(self):
        request = ExplanationRequest(
            submission_text="במערכת VetClinic חיברתי PetPatients אל MedicalTreatments ביחס M:N.",
            rubric_expectation="לפרק יחס M:N לטבלת קשר עם PK ו-FK.",
            feedback="יחס M:N לא פורק.",
        )
        leaked_payload = {
            "explanation": "צריך לפרק את יחס ה-M:N.",
            "error_location": None,
            "example": {
                "error_type": "פירוק יחס M:N",
                "title": "דוגמה שדלפה",
                "before": {
                    "label": "לפני",
                    "summary": "מצב לפני",
                    "tables": [
                        {"name": "PetPatients", "columns": [{"name": "patient_id", "key_type": "PK"}]},
                    ],
                },
                "after": {
                    "label": "אחרי",
                    "summary": "מצב אחרי",
                    "tables": [
                        {"name": "PetPatients", "columns": [{"name": "patient_id", "key_type": "PK"}]},
                        {"name": "MedicalTreatments", "columns": [{"name": "treatment_id", "key_type": "PK"}]},
                        {
                            "name": "PatientTreatments",
                            "columns": [
                                {"name": "patient_id", "key_type": "PK+FK", "references": "PetPatients.patient_id"},
                                {"name": "treatment_id", "key_type": "PK+FK", "references": "MedicalTreatments.treatment_id"},
                            ],
                        },
                    ],
                },
                "steps": [{"step_number": 1, "title": "פירוק", "description": "טבלת קשר"}],
            },
        }
        generic_payload = {
            **leaked_payload,
            "example": {
                "error_type": "פירוק יחס M:N",
                "title": "דוגמה גנרית: לקוחות ומוצרים",
                "before": {
                    "label": "לפני",
                    "summary": "שתי טבלאות בלבד",
                    "tables": [
                        {"name": "Customers", "columns": [{"name": "customer_id", "key_type": "PK"}]},
                        {"name": "Products", "columns": [{"name": "product_id", "key_type": "PK"}]},
                    ],
                },
                "after": {
                    "label": "אחרי",
                    "summary": "נוספה טבלת קשר",
                    "tables": [
                        {"name": "Customers", "columns": [{"name": "customer_id", "key_type": "PK"}]},
                        {"name": "Products", "columns": [{"name": "product_id", "key_type": "PK"}]},
                        {
                            "name": "OrderItems",
                            "columns": [
                                {"name": "customer_id", "key_type": "PK+FK", "references": "Customers.customer_id"},
                                {"name": "product_id", "key_type": "PK+FK", "references": "Products.product_id"},
                            ],
                        },
                    ],
                },
                "steps": [{"step_number": 1, "title": "טבלת קשר", "description": "הוספת OrderItems עם PK+FK."}],
            },
        }
        generate_content = AsyncMock(
            side_effect=[
                SimpleNamespace(text=json.dumps(leaked_payload, ensure_ascii=False)),
                SimpleNamespace(text=json.dumps(generic_payload, ensure_ascii=False)),
            ]
        )
        client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            res = await explain_feedback(request)

        self.assertEqual(generate_content.await_count, 2)
        self.assertIsNotNone(res.example)
        self.assertEqual(res.example.title, "דוגמה גנרית: לקוחות ומוצרים")
        self.assertEqual(find_leaked_submission_names(res.example, request.submission_text), [])

    async def test_malformed_example_subobject_preserves_explanation_with_unavailable_message(self):
        request = ExplanationRequest(
            submission_text="תוכן הגשה כלשהו.",
            rubric_expectation="ציפייה מהמחוון.",
            feedback="הערה כללית.",
        )
        payload = {
            "explanation": "ההסבר המילולי תקין לחלוטין.",
            "error_location": None,
            "example": {"broken": True},
        }
        client = _mock_genai_client(json.dumps(payload, ensure_ascii=False))

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False), patch(
            "app.modules.ai_assistant.explanations_service.genai.Client",
            return_value=client,
        ):
            res = await explain_feedback(request)

        self.assertEqual(res.explanation, "ההסבר המילולי תקין לחלוטין.")
        self.assertIsNone(res.example)
        self.assertEqual(res.example_unavailable_message, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE)


if __name__ == "__main__":
    unittest.main()
