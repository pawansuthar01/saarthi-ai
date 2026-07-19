from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import Chat, ChatAttachment, ConversationState, Message, User
from app.db.session import get_db
from app.routes.deps import get_current_user
from app.schemas.chat import ChatCreate, ChatSessionOut, MessageCreate, MessageOut, iso
from app.services.chat_orchestrator import stream_assistant_response
from app.services.insights import get_session_insights
from app.services.attachment_service import MAX_ATTACHMENTS_PER_MESSAGE, UPLOAD_ROOT, attachment_context, attachment_kind, extract_content, save_upload


router = APIRouter(tags=["chats"])


def _active_account_type(user: User) -> str:
    return (user.profile.account_type if user.profile else None) or "seeker"


def _chat_belongs_to_account(db: Session, chat: Chat, user: User) -> bool:
    state = db.scalar(select(ConversationState).where(ConversationState.chat_id == chat.id, ConversationState.user_id == user.id))
    return bool(state and (state.metadata_json or {}).get("account_type") == _active_account_type(user))


def chat_to_out(chat: Chat) -> ChatSessionOut:
    return ChatSessionOut(
        id=str(chat.id),
        title=chat.title,
        description=chat.summary or "",
        createdAt=iso(chat.created_at),
        updatedAt=iso(chat.updated_at),
    )


def message_to_out(message: Message) -> MessageOut:
    return MessageOut(
        id=str(message.id),
        chatId=str(message.chat_id),
        sender=message.sender,
        content=message.content,
        createdAt=iso(message.created_at),
        blocks=message.blocks_json,
        attachments=[{"id": str(item.id), "name": item.filename, "mimeType": item.mime_type, "kind": item.kind, "size": item.size_bytes, "status": item.extraction_status, "error": item.extraction_error} for item in getattr(message, "_attachments", [])],
    )


@router.get("/chats", response_model=list[ChatSessionOut])
def list_chats(limit: int = 10, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ChatSessionOut]:
    rows = db.scalars(select(Chat).where(Chat.user_id == user.id).order_by(desc(Chat.updated_at)).limit(max(1, min(limit, 50)))).all()
    return [chat_to_out(chat) for chat in rows if _chat_belongs_to_account(db, chat, user)]


@router.post("/chats", response_model=ChatSessionOut)
def create_chat(payload: ChatCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ChatSessionOut:
    chat = Chat(user_id=user.id, title=payload.title or "New Chat", last_message_at=datetime.now(timezone.utc))
    db.add(chat)
    db.flush()
    db.add(ConversationState(user_id=user.id, chat_id=chat.id, metadata_json={"account_type": _active_account_type(user)}))
    db.commit()
    db.refresh(chat)
    return chat_to_out(chat)


@router.delete("/chats/{chat_id}")
def delete_chat(chat_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, bool]:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    db.delete(chat)
    db.commit()
    return {"success": True}


@router.get("/chats/{chat_id}/messages", response_model=list[MessageOut])
def get_messages(chat_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[MessageOut]:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    messages = db.scalars(select(Message).where(Message.chat_id == chat.id).order_by(Message.created_at)).all()
    attachment_rows = db.scalars(select(ChatAttachment).where(ChatAttachment.chat_id == chat.id, ChatAttachment.user_id == user.id, ChatAttachment.message_id.is_not(None))).all()
    grouped: dict[UUID, list[ChatAttachment]] = {}
    for attachment in attachment_rows: grouped.setdefault(attachment.message_id, []).append(attachment)
    for message in messages: message._attachments = grouped.get(message.id, [])
    return [message_to_out(message) for message in messages]


@router.post("/chats/{chat_id}/attachments")
async def upload_attachments(chat_id: UUID, files: list[UploadFile] = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat or not _chat_belongs_to_account(db, chat, user): raise HTTPException(status_code=404, detail="Chat not found")
    if not files or len(files) > MAX_ATTACHMENTS_PER_MESSAGE: raise HTTPException(status_code=422, detail="Attach up to 5 files per message")
    output = []
    for upload in files:
        key, raw, filename = await save_upload(upload, str(user.id), str(chat.id))
        status, extracted, error = extract_content(filename, raw)
        item = ChatAttachment(chat_id=chat.id, user_id=user.id, filename=filename, mime_type=upload.content_type or "application/octet-stream", kind=attachment_kind(filename), size_bytes=len(raw), storage_key=key, extraction_status=status, extracted_text=extracted, extraction_error=error)
        db.add(item); db.flush()
        output.append({"id": str(item.id), "name": filename, "mimeType": item.mime_type, "kind": item.kind, "size": len(raw), "status": status, "error": error})
    db.commit()
    return output


@router.get("/chats/{chat_id}/attachments/{attachment_id}/download")
def download_attachment(chat_id: UUID, attachment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(ChatAttachment).where(ChatAttachment.id == attachment_id, ChatAttachment.chat_id == chat_id, ChatAttachment.user_id == user.id))
    if not item:
        raise HTTPException(status_code=404, detail="Attachment not found")
    path = UPLOAD_ROOT / item.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Attachment file is unavailable")
    return FileResponse(path, media_type=item.mime_type, filename=item.filename)


@router.get("/chats/{chat_id}/insights")
def get_chat_insights(chat_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    return get_session_insights(db, user, chat)


@router.post("/chats/{chat_id}/messages", response_model=MessageOut)
def create_message(chat_id: UUID, payload: MessageCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MessageOut:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    if not payload.content.strip() and not payload.attachmentIds: raise HTTPException(status_code=422, detail="Add a message or attachment")
    message = Message(chat_id=chat.id, user_id=user.id, sender="user", content=payload.content)
    chat.last_message_at = datetime.now(timezone.utc)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message_to_out(message)


@router.post("/chats/{chat_id}/stream")
def stream_chat(chat_id: UUID, payload: MessageCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat or not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    if not payload.content.strip() and not payload.attachmentIds: raise HTTPException(status_code=422, detail="Add a message or attachment")
    attachments = []
    if payload.attachmentIds:
        try: attachment_ids = [UUID(value) for value in payload.attachmentIds]
        except ValueError: raise HTTPException(status_code=422, detail="Invalid attachment")
        attachments = db.scalars(select(ChatAttachment).where(ChatAttachment.id.in_(attachment_ids), ChatAttachment.chat_id == chat.id, ChatAttachment.user_id == user.id, ChatAttachment.message_id.is_(None))).all()
        if len(attachments) != len(attachment_ids): raise HTTPException(status_code=404, detail="Attachment not found")
        if len(attachments) > MAX_ATTACHMENTS_PER_MESSAGE: raise HTTPException(status_code=422, detail="Attach up to 5 files per message")
    return stream_assistant_response(db=db, user=user, chat_id=chat_id, content=payload.content, attachments=attachments)


@router.post("/chats/{chat_id}/retry")
def retry_chat(chat_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not _chat_belongs_to_account(db, chat, user):
        raise HTTPException(status_code=404, detail="Chat not found")
    last_message = db.scalar(
        select(Message).where(Message.chat_id == chat.id, Message.user_id == user.id).order_by(desc(Message.created_at)).limit(1)
    )
    if not last_message or last_message.sender != "user":
        raise HTTPException(status_code=409, detail="There is no failed message to retry")
    return stream_assistant_response(db=db, user=user, chat_id=chat_id, existing_message_id=last_message.id)
