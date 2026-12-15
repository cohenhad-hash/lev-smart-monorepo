
import asyncio
import json
import os

from google import genai
from google.genai import types
from pydantic import ValidationError

from .file_processor import ProcessedAssignment
from .prompts import build_evaluation_prompt
from .schemas import EvaluationCriteria, EvaluationResponse


class EvaluationConfigurationError(RuntimeError):
    pass


class EvaluationProviderError(RuntimeError):
    pass


async def evaluate_assignment(
    assignment: ProcessedAssignment,
    assignment_description: str,
    criteria: list[EvaluationCriteria],
    submission_id: str | None = None,
) -> EvaluationResponse:

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise EvaluationConfigurationError(
            "GOOGLE_API_KEY is not configured."
        )

    model = os.getenv("GEMINI_EVALUATION_MODEL", "gemini-flash-lite-latest")
    timeout = float(os.getenv("AI_EVALUATION_TIMEOUT_SECONDS", "60"))

    prompt = build_evaluation_prompt(
        assignment_description,
        criteria,
        assignment.extracted_text,
    )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    contents = (
        [
            prompt,
            types.Part.from_bytes(
                data=assignment.raw_bytes,
                mime_type=assignment.mime_type,
            ),
        ]
        if assignment.extension == ".pdf"
        else prompt
    )

    try:
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            ),
            timeout=timeout,
        )

    except asyncio.TimeoutError as exc:
        print(
            f"Gemini timeout: {type(exc).__name__}: {exc}"
        )
        raise EvaluationProviderError(
            f"Evaluation exceeded the {timeout:g}-second timeout."
        ) from exc

    except Exception as exc:
        print(
            f"Gemini error: {type(exc).__name__}: {exc}"
        )
        raise EvaluationProviderError(
            "Gemini evaluation request failed."
        ) from exc

    if not getattr(response, "text", None):
        raise EvaluationProviderError(
            "Gemini returned an empty evaluation."
        )

    try:
        payload = json.loads(response.text)

        result = EvaluationResponse.model_validate(
            {
                "submission_id": submission_id,
                **payload,
            }
        )

        _validate_result(result, criteria)

        return result

    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        print(
            f"Gemini response validation error: {type(exc).__name__}: {exc}"
        )
        raise EvaluationProviderError(
            "Gemini returned an invalid evaluation format."
        ) from exc


def _validate_result(
    result: EvaluationResponse,
    criteria: list[EvaluationCriteria],
) -> None:

    expected = {
        criterion.name: criterion.max_score
        for criterion in criteria
    }

    names = [
        item.name
        for item in result.criteria_results
    ]

    if len(names) != len(expected) or set(names) != set(expected):
        raise ValueError(
            "Returned criteria do not match the rubric."
        )

    for item in result.criteria_results:
        if item.max_score != expected[item.name]:
            raise ValueError(
                "Criterion maximum does not match the rubric."
            )

    if result.max_score != sum(expected.values()):
        raise ValueError(
            "Maximum score total is inconsistent."
        )

    if abs(
        result.total_score
        - sum(item.score for item in result.criteria_results)
    ) > 0.01:
        raise ValueError(
            "Score total is inconsistent."
        )
