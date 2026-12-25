import asyncio
import json
import os

from google import genai
from google.genai import types
from pydantic import ValidationError

from .feedback_prompts import build_structured_feedback_prompt
from .feedback_schemas import FeedbackPoint, StructuredFeedback
from .file_processor import ProcessedAssignment
from .schemas import EvaluationCriteria


class FeedbackConfigurationError(RuntimeError):
    pass


class FeedbackProviderError(RuntimeError):
    pass


def parse_structured_feedback(
    raw_text: str,
    criteria: list[EvaluationCriteria],
) -> StructuredFeedback:
    try:
        payload = json.loads(raw_text)
        points = [FeedbackPoint.model_validate(item) for item in payload["points"]]
    except (json.JSONDecodeError, KeyError, TypeError, ValidationError) as exc:
        raise FeedbackProviderError("AI returned an invalid feedback structure.") from exc

    rubric_names = {criterion.name for criterion in criteria}
    feedback = StructuredFeedback()
    for point in points:
        if point.criterion not in rubric_names or not point.text.strip():
            raise FeedbackProviderError("AI returned a point outside the rubric.")
        getattr(feedback, point.type).append(point)

    if not (feedback.good or feedback.fix or feedback.improve):
        raise FeedbackProviderError("AI returned no feedback points.")
    return feedback


async def generate_structured_feedback(
    assignment: ProcessedAssignment,
    assignment_description: str,
    criteria: list[EvaluationCriteria],
) -> StructuredFeedback:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise FeedbackConfigurationError("GOOGLE_API_KEY is not configured.")

    model = os.getenv("GEMINI_EVALUATION_MODEL", "gemini-flash-lite-latest")
    timeout = float(os.getenv("AI_EVALUATION_TIMEOUT_SECONDS", "60"))
    prompt = build_structured_feedback_prompt(
        assignment_description, criteria, assignment.extracted_text
    )
    contents = (
        [prompt, types.Part.from_bytes(data=assignment.raw_bytes, mime_type=assignment.mime_type)]
        if assignment.extension == ".pdf"
        else prompt
    )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    try:
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            ),
            timeout=timeout,
        )
    except Exception as exc:
        print(f"Gemini feedback error: {type(exc).__name__}: {exc}")
        raise FeedbackProviderError("Gemini feedback request failed.") from exc

    return parse_structured_feedback(response.text or "", criteria)