from typing import Literal

from pydantic import BaseModel, Field


class ExplanationRequest(BaseModel):
    submission_text: str = Field(min_length=1, max_length=20000)
    rubric_expectation: str = Field(min_length=1, max_length=4000)
    feedback: str = Field(min_length=1, max_length=4000)
    error_type: str | None = Field(default=None, max_length=200)


class ExampleColumn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    key_type: Literal["PK", "FK", "PK+FK", "NONE"] = "NONE"
    references: str | None = Field(default=None, max_length=150)


class ExampleTable(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    columns: list[ExampleColumn] = Field(min_length=1)


class ExampleState(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=500)
    tables: list[ExampleTable] = Field(default_factory=list)
    code: str | None = Field(default=None, max_length=2000)


class ExampleStep(BaseModel):
    step_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=500)


class ExplanationExample(BaseModel):
    error_type: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=200)
    before: ExampleState
    after: ExampleState
    keys_summary: list[str] = Field(default_factory=list)
    steps: list[ExampleStep] = Field(min_length=1)


class ExplanationResponse(BaseModel):
    explanation: str
    error_location: str | None = None
    example: ExplanationExample | None = None
    example_unavailable_message: str | None = None
