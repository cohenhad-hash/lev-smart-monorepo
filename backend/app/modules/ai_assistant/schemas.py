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