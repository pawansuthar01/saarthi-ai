from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chat, Message, User
from app.tools.base import ToolContext


class GetChatHistoryInput(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)


class SearchChatHistoryInput(GetChatHistoryInput):
    query: str = Field(min_length=2, max_length=240)


class GetChatHistoryOutput(BaseModel):
    messages: list[dict]


class SummarizeChatInput(BaseModel):
    pass


class SummarizeChatOutput(BaseModel):
    summary: str


def _messages(db: Session, user: User, context: ToolContext, limit: int, query: str | None = None) -> list[dict]:
    stmt = select(Message).where(Message.chat_id == context.chat_id, Message.user_id == user.id)
    if query:
        stmt = stmt.where(Message.content.ilike(f"%{query}%"))
    rows = db.scalars(stmt.order_by(Message.created_at.desc()).limit(limit)).all()
    return [
        {"sender": row.sender, "content": row.content, "created_at": row.created_at.isoformat() if row.created_at else ""}
        for row in reversed(rows)
    ]


def get_chat_history(db: Session, user: User, payload: GetChatHistoryInput, context: ToolContext) -> dict:
    return {"messages": _messages(db, user, context, payload.limit)}


def search_chat_history(db: Session, user: User, payload: SearchChatHistoryInput, context: ToolContext) -> dict:
    return {"messages": _messages(db, user, context, payload.limit, payload.query)}


def summarize_chat(db: Session, user: User, _payload: SummarizeChatInput, context: ToolContext) -> dict:
    chat = db.scalar(select(Chat).where(Chat.id == context.chat_id, Chat.user_id == user.id))
    return {"summary": chat.summary if chat else ""}
