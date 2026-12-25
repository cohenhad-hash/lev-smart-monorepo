from typing import Literal

from pydantic import BaseModel, Field

FeedbackType = Literal["good", "fix", "improve"]


class FeedbackPoint(BaseModel):
    type: FeedbackType
    criterion: str
    text: str = Field(min_length=1)


class StructuredFeedback(BaseModel):
    submission_id: str | None = None
    good: list[FeedbackPoint] = []
    fix: list[FeedbackPoint] = []
    improve: list[FeedbackPoint] = []
