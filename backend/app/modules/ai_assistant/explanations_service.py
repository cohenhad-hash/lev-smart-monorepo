import asyncio
import json
import os

from google import genai
from google.genai import types
from pydantic import ValidationError

from .explanations_prompts import build_explanation_prompt
from .explanations_schemas import ExplanationRequest, ExplanationResponse


class ExplanationConfigurationError(RuntimeError):
    pass


class ExplanationProviderError(RuntimeError):
    pass

async def explain_feedback(request: ExplanationRequest) -> ExplanationResponse:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ExplanationConfigurationError("GOOGLE_API_KEY is not configured.")
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    prompt = build_explanation_prompt(request)

    try:
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    thinking_config=types.ThinkingConfig(thinking_level="low"),
                ),
            ),
            timeout=120,
        )
    except Exception as exc:
        print(f"Gemini explanation error: {type(exc).__name__}: {exc}")
        raise ExplanationProviderError("Gemini explanation request failed.") from exc

    try:
        result = ExplanationResponse.model_validate(json.loads(response.text or ""))
    except (json.JSONDecodeError, ValidationError) as exc:
        print(f"Gemini explanation format error: {type(exc).__name__}: {exc}")
        raise ExplanationProviderError("Gemini returned an invalid explanation.") from exc

    if not result.explanation.strip():
        raise ExplanationProviderError("Gemini returned an empty explanation.")

    if result.error_location and result.error_location not in request.submission_text:
        result.error_location = None

    return result