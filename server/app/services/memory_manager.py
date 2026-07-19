import re
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Chat, ChatAttachment, Memory, Message, Profile, User
from app.services.attachment_service import attachment_context


class MemoryManager:
    def build_context(self, db: Session, user: User, chat: Chat) -> dict:
        # Read the profile in the current request session so a just-saved
        # preference is present even when this is the first turn of a new chat.
        profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
        recent_messages = db.scalars(
            select(Message).where(Message.chat_id == chat.id).order_by(Message.created_at.desc()).limit(12)
        ).all()
        latest_message = recent_messages[0] if recent_messages else None
        memories = db.scalars(
            select(Memory).where(
                Memory.user_id == user.id,
                or_(Memory.expires_at.is_(None), Memory.expires_at >= datetime.now(timezone.utc)),
            ).limit(100)
        ).all()
        message_terms = set(re.findall(r"[a-z0-9]{3,}", (latest_message.content if latest_message else "").lower()))
        if message_terms:
            memories.sort(
                key=lambda memory: (
                    len(message_terms & set(re.findall(r"[a-z0-9]{3,}", f"{memory.key} {memory.value}".lower()))),
                    memory.confidence,
                    memory.updated_at or memory.created_at or datetime.min.replace(tzinfo=timezone.utc),
                ),
                reverse=True,
            )
            relevant_memories = memories[:30]
        else:
            # A greeting has no useful retrieval signal. Keeping memory out prevents
            # the assistant from opening with unrelated profile or history details.
            relevant_memories = []
        chat_attachments = db.scalars(
            select(ChatAttachment).where(ChatAttachment.chat_id == chat.id, ChatAttachment.user_id == user.id).order_by(ChatAttachment.created_at)
        ).all()
        return {
            "profile": {
                "name": user.name,
                "first_name": profile.first_name if profile else "",
                "last_name": profile.last_name if profile else "",
                "language": profile.language if profile else "English",
                "theme_preference": profile.theme_preference if profile else "light",
                "phone": user.phone,
                "skills": profile.skills if profile else "",
                "education": profile.education if profile else "",
                "location": profile.location if profile else "",
                "income_range": profile.income_range if profile else "",
                "family_context": profile.family_context if profile else "",
                "desired_job": profile.desired_job if profile else "",
                "opportunity_focus": profile.opportunity_focus if profile else "",
                "account_type": profile.account_type if profile else "seeker",
            },
            "current_chat": {"id": str(chat.id), "title": chat.title, "summary": chat.summary, "intent": chat.intent},
            "recent_messages": [
                {"sender": message.sender, "content": message.content, "created_at": message.created_at.isoformat()}
                for message in reversed(recent_messages)
            ],
            # These are persisted per chat and never loaded from another chat
            # or account. The agent can therefore answer follow-up questions
            # about an earlier resume, spreadsheet, code file, or document.
            "attachment_context": attachment_context(chat_attachments),
            "memories": [
                {"scope": memory.scope, "key": memory.key, "value": memory.value, "confidence": memory.confidence}
                for memory in relevant_memories
            ],
        }

memory_manager = MemoryManager()
