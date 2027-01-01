# AI evaluation module

This module owns AI processing only. It does not own upload UI, authentication,
student ownership checks, encryption, storage, database persistence, or grade history.

## Supported files
- PDF: passed to Gemini as PDF bytes, including page visuals.
- DOCX: paragraphs and tables extracted to text.
- PPTX: slide text and tables extracted in slide order.
- Maximum size: 10 MB.

Note: embedded images inside DOCX/PPTX are not currently interpreted. If they
must be graded, agree on a conversion/image-extraction interface before extending this module.

## Endpoint: POST /api/ai/evaluate
Use `multipart/form-data`:
- `file`: PDF, DOCX, or PPTX.
- `assignment_description`: assignment instructions.
- `criteria_json`: non-empty JSON array, e.g.
  `[{"name":"Correctness","description":"Technically correct","max_score":60}]`
- `submission_id`: optional correlation ID echoed in the response.

The response contains `total_score`, `max_score`, `overall_feedback`, and
`criteria_results`. Re-evaluation uses the same endpoint with the newly uploaded
version. This module is stateless and does not replace or persist previous grades.

The submissions team must authenticate the caller, verify ownership, retrieve
and decrypt the correct current file securely, call this endpoint, and persist
the response against the correct version. Never expose `GOOGLE_API_KEY` to the browser.

## Configuration
- `GOOGLE_API_KEY` (required; already used by the existing chat integration)
- `GEMINI_EVALUATION_MODEL` (optional; defaults to `gemini-flash-lite-latest`)
- `AI_EVALUATION_TIMEOUT_SECONDS` (optional; defaults to 10)

The timeout is a limit, not a guarantee of the 10-second/95th-percentile SLA.
Measure latency using representative documents before claiming the SLA.
