from sqlalchemy.orm import Session

from app.db.models import Chat, Message, User
from app.services.conversation_state import conversation_state_manager
from app.services.memory_manager import memory_manager


class ContextBuilder:
    def build(self, db: Session, user: User, chat: Chat, current_message: Message) -> dict:
        context = memory_manager.build_context(db, user, chat)
        context["current_message"] = {
            "id": str(current_message.id),
            "content": current_message.content,
            "created_at": current_message.created_at.isoformat() if current_message.created_at else "",
        }
        context["conversation_state"] = conversation_state_manager.as_context(db, user, chat)
        return context


context_builder = ContextBuilder()
