from typing import Literal

from pydantic import BaseModel, Field

from .schemas import EvaluationCriteria, EvaluationResponse


class SubmissionChatContext(BaseModel):
    submission_filename: str | None = Field(default=None, max_length=255)
    assignment_description: str = Field(min_length=1, max_length=5000)
    criteria: list[EvaluationCriteria] = Field(min_length=1)
    evaluation: EvaluationResponse
    submission_text: str | None = Field(default=None, max_length=20000)


class CreateSubmissionChatRequest(BaseModel):
    submission_id: str = Field(min_length=1, max_length=128)
    context: SubmissionChatContext


class SubmissionChatMessageResponse(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class SubmissionChatResponse(BaseModel):
    chat_id: str
    submission_id: str
    created_at: str
    messages: list[SubmissionChatMessageResponse]
    has_submission_text: bool = False


class SendSubmissionChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class SendSubmissionChatMessageResponse(BaseModel):
    chat_id: str
    user_message: SubmissionChatMessageResponse
    assistant_message: SubmissionChatMessageResponse
