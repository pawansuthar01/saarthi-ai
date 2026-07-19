from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.ai import AIBlock


class ChatSessionOut(BaseModel):
    id: str
    title: str
    description: str = ""
    createdAt: str
    updatedAt: str


class ChatCreate(BaseModel):
    title: str = "New Chat"


class MessageOut(BaseModel):
    id: str
    chatId: str
    sender: str
    content: str
    createdAt: str
    blocks: list[AIBlock] | None = None
    attachments: list[dict] = []


class MessageCreate(BaseModel):
    content: str = Field(default="", max_length=12000)
    attachmentIds: list[str] = Field(default_factory=list, max_length=5)


def iso(value: datetime | None) -> str:
    return value.isoformat() if value else datetime.utcnow().isoformat()
