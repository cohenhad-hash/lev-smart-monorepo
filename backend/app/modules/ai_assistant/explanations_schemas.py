from pydantic import BaseModel, Field


class ExplanationRequest(BaseModel):
    submission_text: str = Field(min_length=1, max_length=20000)
    rubric_expectation: str = Field(min_length=1, max_length=4000)
    feedback: str = Field(min_length=1, max_length=4000)


class ExplanationResponse(BaseModel):
    explanation: str
    error_location: str | None = None