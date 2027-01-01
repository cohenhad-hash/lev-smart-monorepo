import json
from .schemas import EvaluationCriteria

def build_evaluation_prompt(assignment_description: str, criteria: list[EvaluationCriteria], extracted_text: str | None) -> str:
    rubric = json.dumps([c.model_dump() for c in criteria], ensure_ascii=False)
    content = ("The assignment is attached as a PDF. Read and evaluate the attached file."
               if extracted_text is None else f"Extracted assignment content:\n{extracted_text}")
    return f"""
You are an academic assignment evaluation assistant. Evaluate only the submitted work
against the assignment description and rubric. Do not invent evidence or assume facts
about the student. Be fair, constructive, and specific.

Assignment description:
{assignment_description}

Rubric JSON:
{rubric}

{content}

Return ONLY valid JSON:
{{
  "total_score": number,
  "max_score": number,
  "overall_feedback": "string",
  "criteria_results": [
    {{"name": "criterion name", "score": number, "max_score": number, "feedback": "specific evidence-based feedback"}}
  ]
}}

Include exactly one result per criterion. Scores must be within each criterion's
maximum. total_score must equal the sum of scores; max_score must equal the sum
of maximum scores. If content is insufficient to assess a criterion, say so.
""".strip()
