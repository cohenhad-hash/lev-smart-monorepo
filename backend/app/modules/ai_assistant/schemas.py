from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


class EvaluationCriteria(BaseModel):
    name: str
    description: str
    max_score: float = Field(gt=0)


class CriterionResult(BaseModel):
    name: str
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    feedback: str


class EvaluationResponse(BaseModel):
    submission_id: str | None = None
    total_score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    overall_feedback: str
    criteria_results: list[CriterionResult]


class AiFileValidation(BaseModel):
    status: Literal["valid", "unreadable_or_empty", "unavailable"]
    message: str


class FileMetadataResponse(BaseModel):
    file_id: str
    file_name: str
    file_size: int
    file_type: str
    student_id: str
    assignment_id: str
    uploaded_at: datetime
    access_scope: Literal["owner_and_lecturer_only"] = "owner_and_lecturer_only"
    ai_validation: AiFileValidation | None = None