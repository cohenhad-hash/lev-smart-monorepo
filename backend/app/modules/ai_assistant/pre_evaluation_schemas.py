from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from .schemas import EvaluationResponse


class PreEvaluationResponse(BaseModel):
    pre_evaluation_id: str | None = None
    assignment_id: str | None = None
    created_at: datetime | None = None
    saved: bool = False
    is_final: Literal[False] = False
    submission_locked: Literal[False] = False
    evaluation: EvaluationResponse