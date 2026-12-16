from typing import Literal

from pydantic import BaseModel

from .schemas import EvaluationResponse


class PreEvaluationResponse(BaseModel):
    assignment_id: str | None = None
    is_final: Literal[False] = False
    submission_locked: Literal[False] = False
    evaluation: EvaluationResponse