"""Presentation-only access to the AI Agent's persisted session insights."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chat, ConversationState, User


def get_session_insights(db: Session, user: User, chat: Chat) -> dict:
    state = db.scalar(select(ConversationState).where(ConversationState.chat_id == chat.id, ConversationState.user_id == user.id))
    metadata = state.metadata_json if state else {}
    insights = metadata.get("insights") or []
    return {"visible": bool(metadata.get("insights_visible") and insights), "insights": insights}
