import asyncio
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.context_builder import context_builder
from app.agent.executor import tool_executor
from app.agent.planner import ai_planner
from app.agent.planner_guard import planner_guard
from app.agent.response_generator import response_generator
from app.db.models import AgentRun, Chat, ChatAttachment, Message, User
from app.services.attachment_service import attachment_context, read_storage, render_pdf_pages
from app.ai.provider_manager import ai_provider_manager
from app.db.session import SessionLocal
from app.services.agent_run_store import agent_run_store
from app.services.conversation_state import conversation_state_manager
from app.tools.registry import tool_registry


def _clean_chat_text(value: str, limit: int) -> str:
    return " ".join(value.split()).strip()[:limit]


def _set_initial_chat_metadata(chat: Chat, plan, user_message: str) -> None:
    if chat.title != "New Chat":
        return

    title = _clean_chat_text(plan.chat_title, 80)
    description = _clean_chat_text(plan.chat_description, 180)
    normalized_message = _clean_chat_text(user_message, 80).casefold()
    if not title or title.casefold() == normalized_message:
        defaults = {
            "opportunity_search": ("Opportunity search", "Verified matches and next steps."),
            "profile_update": ("Profile update", "Profile preferences and details."),
            "clarification": ("New conversation", "Gathering the details needed for an accurate answer."),
            "greeting": ("New conversation", "A conversation with Saarthi AI."),
        }
        title, fallback_description = defaults.get(plan.intent, ("New conversation", "A conversation with Saarthi AI."))
        description = description or fallback_description
    chat.title = title
    chat.summary = description or "A conversation with Saarthi AI."


def stream_assistant_response(
    db: Session,
    user: User,
    chat_id: UUID,
    content: str | None = None,
    existing_message_id: UUID | None = None,
    attachments: list[ChatAttachment] | None = None,
) -> StreamingResponse:
    chat = db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user.id))
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    if existing_message_id:
        user_message = db.scalar(
            select(Message).where(
                Message.id == existing_message_id,
                Message.chat_id == chat.id,
                Message.user_id == user.id,
                Message.sender == "user",
            )
        )
        if not user_message:
            raise HTTPException(status_code=404, detail="Message not found")
        content = user_message.content
    else:
        if not content and not attachments:
            raise HTTPException(status_code=422, detail="Message content or attachment is required")
        user_message = Message(chat_id=chat.id, user_id=user.id, sender="user", content=content or "")
        db.add(user_message)
        db.flush()
        for attachment in attachments or []: attachment.message_id = user_message.id
        chat.last_message_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user_message)
    agent_run = agent_run_store.start(db, user, chat, user_message)
    run_id = agent_run.id
    user_id = user.id

    async def event_stream():
        with SessionLocal() as stream_db:
            run = stream_db.scalar(select(AgentRun).where(AgentRun.id == run_id))
            stream_user = stream_db.scalar(select(User).where(User.id == user_id))
            stream_chat = stream_db.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id))
            stream_message = stream_db.scalar(select(Message).where(Message.id == user_message.id, Message.user_id == user_id))
            if not run or not stream_user or not stream_chat or not stream_message:
                yield f"data: {json.dumps({'type': 'error', 'error': 'Agent run could not start'})}\n\n"
                return

            try:
                yield f"data: {json.dumps({'type': 'agent_started', 'run_id': str(run.id)})}\n\n"
                context = context_builder.build(stream_db, stream_user, stream_chat, stream_message)
                current_attachments = stream_db.scalars(select(ChatAttachment).where(ChatAttachment.message_id == stream_message.id, ChatAttachment.user_id == user_id)).all()
                if current_attachments:
                    yield f"data: {json.dumps({'type': 'attachment_reading', 'attachments': [{'name': item.filename, 'kind': item.kind, 'status': item.extraction_status} for item in current_attachments]})}\n\n"
                for attachment in current_attachments:
                    try:
                        if attachment.kind == "image" and attachment.extracted_text.startswith("[Image attached"):
                            attachment.extracted_text = await ai_provider_manager.describe_image(read_storage(attachment.storage_key), attachment.mime_type)
                        elif attachment.filename.lower().endswith(".pdf") and attachment.extraction_status == "failed":
                            pages = render_pdf_pages(read_storage(attachment.storage_key))
                            descriptions = [await ai_provider_manager.describe_image(page, "image/png") for page in pages]
                            attachment.extracted_text = f"[Scanned PDF document: {attachment.filename}]\n" + "\n\n".join(descriptions)
                            attachment.extraction_status = "ready"
                            attachment.extraction_error = ""
                        else:
                            continue
                    except Exception:
                        # Preserve the attachment and let the response be honest
                        # about vision availability rather than inventing content.
                        attachment.extraction_status = "failed"
                        attachment.extraction_error = "This image could not be analyzed by the configured vision model."
                stream_db.flush()
                context["current_attachments"] = [
                    {"id": str(item.id), "name": item.filename, "kind": item.kind, "status": item.extraction_status,
                     "error": item.extraction_error, "text": (item.extracted_text or "")[:30_000]}
                    for item in current_attachments
                ]
                prompt_content = content or "Please analyze the uploaded attachment(s)."
                plan = await ai_planner.plan(prompt_content, context, tool_registry.metadata())
                plan = planner_guard.validate(plan, context=context, user_message=prompt_content)
                agent_run_store.save_plan(stream_db, run, plan)
                plan_payload = plan.model_dump(mode="json", exclude_none=True)
                yield f"data: {json.dumps({'type': 'plan_ready', 'plan': plan_payload})}\n\n"

                tool_results = tool_executor.execute(stream_db, stream_user, stream_chat, plan, context)
                planned_calls = {call.id: call for call in plan.tool_calls}
                for result in tool_results:
                    agent_run_store.save_tool_result(stream_db, run, planned_calls.get(result.tool_call_id), result)
                    yield f"data: {json.dumps({'type': 'tool_result', 'result': result.model_dump(mode='json', exclude_none=True)})}\n\n"

                yield f"data: {json.dumps({'type': 'response_started'})}\n\n"
                response = await response_generator.generate(prompt_content, context, plan, tool_results)
                import re
                tokens = re.split(r"(\s+)", response.content)
                visible = ""
                for token in tokens:
                    if not token:
                        continue
                    visible += token
                    yield f"data: {json.dumps({'type': 'content', 'content': visible})}\n\n"
                for block in response.blocks:
                    yield f"data: {json.dumps({'type': 'block', 'block': block.model_dump(mode='json', exclude_none=True)})}\n\n"
                final_response = response.model_dump(mode="json", exclude_none=True)

                assistant = Message(
                    chat_id=stream_chat.id,
                    user_id=stream_user.id,
                    sender="assistant",
                    content=final_response["content"],
                    blocks_json=final_response.get("blocks", []),
                    model_provider=final_response.get("provider"),
                    model_name=final_response.get("model"),
                )
                stream_chat.intent = plan.intent
                _set_initial_chat_metadata(stream_chat, plan, content or "")
                stream_chat.last_message_at = datetime.now(timezone.utc)
                stream_db.add(assistant)
                stream_db.flush()
                conversation_state_manager.update_after_run(stream_db, stream_user, stream_chat, plan, tool_results, final_response)
                agent_run_store.complete(stream_db, run, final_response)
                stream_db.commit()
                yield f"data: {json.dumps({'type': 'done', 'response': final_response})}\n\n"
            except asyncio.CancelledError:
                stream_db.rollback()
                agent_run_store.fail(stream_db, run, "Client cancelled the stream")
                raise
            except Exception as exc:
                import traceback
                traceback.print_exc()
                stream_db.rollback()
                agent_run_store.fail(stream_db, run, str(exc))
                yield f"data: {json.dumps({'type': 'error', 'error': 'Agent failed to complete this request'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
