import asyncio
import json
import os
import re

from google import genai
from google.genai import types
from pydantic import ValidationError

from .explanations_prompts import build_explanation_prompt
from .explanations_schemas import (
    ExampleState,
    ExplanationExample,
    ExplanationRequest,
    ExplanationResponse,
)

DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE = (
    "לא ניתן ליצור דוגמה מתאימה לסוג ההערה הזו כרגע – ניתן להיעזר בהסבר המפורט שלמעלה."
)

# Common SQL/programming/schema words that are naturally generic and allowed in examples
_GENERIC_ALLOWED_TOKENS = {
    "id",
    "pk",
    "fk",
    "name",
    "title",
    "date",
    "time",
    "type",
    "code",
    "text",
    "data",
    "info",
    "list",
    "item",
    "items",
    "value",
    "count",
    "total",
    "price",
    "email",
    "phone",
    "status",
    "table",
    "tables",
    "column",
    "columns",
    "field",
    "fields",
    "index",
    "query",
    "select",
    "where",
    "from",
    "join",
    "create",
    "insert",
    "update",
    "delete",
    "primary",
    "foreign",
    "references",
    "varchar",
    "integer",
    "boolean",
    "numeric",
    "timestamp",
    "return",
    "function",
    "class",
    "const",
    "async",
    "await",
    "true",
    "false",
    "none",
    "null",
    "string",
    "number",
    "array",
    "object",
    "result",
    "input",
    "output",
    "error",
    "many",
    "relation",
    "relationship",
    "entity",
    "entities",
    "normal",
    "form",
}

_RELATIONAL_KEYWORDS = (
    "m:n",
    "n:m",
    "many-to-many",
    "many to many",
    "רבים לרבים",
    "טבלת קשר",
    "מפתח זר",
    "מפתח ראשי",
    "foreign key",
    "primary key",
    "1nf",
    "2nf",
    "3nf",
    "נרמול",
    "erd",
)

_MN_KEYWORDS = ("m:n", "n:m", "many-to-many", "many to many", "רבים לרבים", "טבלת קשר")


class ExplanationConfigurationError(RuntimeError):
    pass


class ExplanationProviderError(RuntimeError):
    pass


def extract_submission_identifiers(submission_text: str) -> set[str]:
    """Extract distinctive custom English identifiers (table/entity/variable names) from submission."""
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9_]{3,}", submission_text or "")
    identifiers: set[str] = set()
    for token in tokens:
        lower = token.lower()
        if lower in _GENERIC_ALLOWED_TOKENS:
            continue
        # Only track distinctive custom identifiers: PascalCase, camelCase, snake_case,
        # or longer domain-specific words (>= 5 chars)
        is_structured_name = (
            "_" in token
            or (token[0].isupper() and any(ch.islower() for ch in token[1:]))
            or (any(ch.isupper() for ch in token[1:]) and any(ch.islower() for ch in token))
        )
        if is_structured_name or len(token) >= 6:
            identifiers.add(token)
    return identifiers


def _collect_example_identifier_text(example: ExplanationExample) -> str:
    parts: list[str] = [example.title]
    for state in (example.before, example.after):
        if state.code:
            parts.append(state.code)
        for table in state.tables:
            parts.append(table.name)
            for col in table.columns:
                parts.append(col.name)
                if col.references:
                    parts.append(col.references)
    return " ".join(parts)


def find_leaked_submission_names(
    example: ExplanationExample, submission_text: str
) -> list[str]:
    """Return distinctive identifiers from submission_text that leaked into the example."""
    submission_ids = extract_submission_identifiers(submission_text)
    if not submission_ids:
        return []
    example_text = _collect_example_identifier_text(example)
    example_tokens_lower = {
        tok.lower() for tok in re.findall(r"[A-Za-z][A-Za-z0-9_]{2,}", example_text)
    }
    leaked = [
        ident for ident in sorted(submission_ids) if ident.lower() in example_tokens_lower
    ]
    return leaked


def _state_has_content(state: ExampleState) -> bool:
    has_tables = bool(
        state.tables
        and all(
            table.name.strip()
            and table.columns
            and all(col.name.strip() for col in table.columns)
            for table in state.tables
        )
    )
    has_code = bool(state.code and state.code.strip())
    return bool(state.label.strip() and state.summary.strip() and (has_tables or has_code))


def _states_are_identical(before: ExampleState, after: ExampleState) -> bool:
    before_tables = [
        (t.name.strip().lower(), [(c.name.strip().lower(), c.key_type, (c.references or "").strip().lower()) for c in t.columns])
        for t in before.tables
    ]
    after_tables = [
        (t.name.strip().lower(), [(c.name.strip().lower(), c.key_type, (c.references or "").strip().lower()) for c in t.columns])
        for t in after.tables
    ]
    before_code = (before.code or "").strip()
    after_code = (after.code or "").strip()
    return before_tables == after_tables and before_code == after_code


def _is_relational_error(example: ExplanationExample, request: ExplanationRequest) -> bool:
    combined = " ".join(
        [
            example.error_type or "",
            request.error_type or "",
            request.feedback or "",
            request.rubric_expectation or "",
        ]
    ).lower()
    return any(keyword in combined for keyword in _RELATIONAL_KEYWORDS)


def _is_mn_error(example: ExplanationExample, request: ExplanationRequest) -> bool:
    combined = " ".join(
        [
            example.error_type or "",
            request.error_type or "",
            request.feedback or "",
            request.rubric_expectation or "",
        ]
    ).lower()
    return any(keyword in combined for keyword in _MN_KEYWORDS)


def validate_example(
    example: ExplanationExample | None,
    request: ExplanationRequest,
) -> tuple[ExplanationExample | None, str | None]:
    """Validate that a generated example is complete, relevant, and generic (Task 341)."""
    if example is None:
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    if not example.error_type.strip() or not example.title.strip():
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    if not _state_has_content(example.before) or not _state_has_content(example.after):
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    if _states_are_identical(example.before, example.after):
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    valid_steps = [
        step for step in example.steps if step.title.strip() and step.description.strip()
    ]
    if not valid_steps:
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    # Relational / ERD error consistency check
    if _is_relational_error(example, request):
        if example.after.tables:
            after_key_types = {
                col.key_type
                for table in example.after.tables
                for col in table.columns
            }
            if not (after_key_types & {"PK", "FK", "PK+FK"}):
                return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE
            if _is_mn_error(example, request):
                has_link_keys = bool(after_key_types & {"FK", "PK+FK"})
                expanded_tables = (
                    len(example.after.tables) > len(example.before.tables)
                    or len(example.after.tables) >= 3
                )
                if not (has_link_keys and expanded_tables):
                    return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE
        else:
            code_upper = (example.after.code or "").upper()
            if "KEY" not in code_upper and "PK" not in code_upper and "FK" not in code_upper:
                return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    if find_leaked_submission_names(example, request.submission_text):
        return None, DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE

    return example, None


async def _call_gemini_explanation(
    client: genai.Client,
    prompt: str,
) -> dict:
    model = os.getenv("GEMINI_EXPLANATION_MODEL", "gemini-flash-lite-latest")
    timeout = float(os.getenv("AI_EXPLANATION_TIMEOUT_SECONDS", "120"))
    try:
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    thinking_config=types.ThinkingConfig(thinking_level="low"),
                ),
            ),
            timeout=timeout,
        )
    except Exception as exc:
        print(f"Gemini explanation error: {type(exc).__name__}: {exc}")
        raise ExplanationProviderError("Gemini explanation request failed.") from exc

    try:
        payload = json.loads(response.text or "")
        if not isinstance(payload, dict):
            raise ValueError("Expected JSON object")
        return payload
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"Gemini explanation format error: {type(exc).__name__}: {exc}")
        raise ExplanationProviderError("Gemini returned an invalid explanation.") from exc


def _parse_explanation_payload(payload: dict) -> tuple[ExplanationResponse, bool]:
    """Parse payload cleanly; if only `example` is malformed, preserve `explanation`."""
    try:
        return ExplanationResponse.model_validate(payload), False
    except ValidationError:
        if isinstance(payload.get("explanation"), str) and payload["explanation"].strip():
            raw_location = payload.get("error_location")
            safe_location = raw_location if isinstance(raw_location, str) else None
            return (
                ExplanationResponse(
                    explanation=payload["explanation"],
                    error_location=safe_location,
                    example=None,
                    example_unavailable_message=DEFAULT_EXAMPLE_UNAVAILABLE_MESSAGE,
                ),
                True,
            )
        raise


async def explain_feedback(request: ExplanationRequest) -> ExplanationResponse:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ExplanationConfigurationError("GOOGLE_API_KEY is not configured.")
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    payload = await _call_gemini_explanation(client, build_explanation_prompt(request))
    try:
        result, example_failed_parse = _parse_explanation_payload(payload)
    except ValidationError as exc:
        print(f"Gemini explanation format error: {type(exc).__name__}: {exc}")
        raise ExplanationProviderError("Gemini returned an invalid explanation.") from exc

    if not result.explanation.strip():
        raise ExplanationProviderError("Gemini returned an empty explanation.")

    if result.error_location and result.error_location not in request.submission_text:
        result.error_location = None

    # If the example leaked unique submission identifiers, do one corrective retry
    if result.example is not None:
        leaked = find_leaked_submission_names(result.example, request.submission_text)
        if leaked:
            try:
                retry_payload = await _call_gemini_explanation(
                    client,
                    build_explanation_prompt(request, forbidden_terms=leaked),
                )
                retry_result, _ = _parse_explanation_payload(retry_payload)
                if retry_result.example is not None:
                    result.example = retry_result.example
            except (ExplanationProviderError, ValidationError):
                pass

    if not example_failed_parse:
        validated_example, unavailable_msg = validate_example(result.example, request)
        result.example = validated_example
        result.example_unavailable_message = unavailable_msg

    return result
