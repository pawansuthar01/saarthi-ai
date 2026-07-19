from typing import Literal

from pydantic import BaseModel, Field


class CardAction(BaseModel):
    label: str
    prompt: str


class CardItem(BaseModel):
    title: str
    description: str | None = None
    source: str | None = None
    cta: str | None = None
    prompt: str | None = None
    actions: list[CardAction] | None = None
    meta: dict[str, str] | None = None


class QuestionItem(BaseModel):
    question: str
    options: list[str] | None = None
    placeholder: str | None = None


class SummaryField(BaseModel):
    label: str
    value: str


class AIBlock(BaseModel):
    type: Literal["text", "list", "table", "cards", "questions", "steps", "summary"]
    title: str | None = None
    content: str | None = None
    items: list[str] | None = None
    columns: list[str] | None = None
    rows: list[list[str]] | None = None
    cards: list[CardItem] | None = None
    questions: list[QuestionItem] | None = None
    steps: list[str] | None = None
    fields: list[SummaryField] | None = None


class AIResponse(BaseModel):
    content: str
    blocks: list[AIBlock] = Field(default_factory=list)
    provider: str | None = None
    model: str | None = None

