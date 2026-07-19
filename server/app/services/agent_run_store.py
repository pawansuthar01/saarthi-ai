from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agent.schemas import AIPlan, PlannedToolCall, ToolResult
from app.db.models import AgentRun, AgentToolCall, Chat, Message, User


class AgentRunStore:
    def start(self, db: Session, user: User, chat: Chat, message: Message) -> AgentRun:
        run = AgentRun(user_id=user.id, chat_id=chat.id, message_id=message.id, status="started")
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    def save_plan(self, db: Session, run: AgentRun, plan: AIPlan) -> None:
        run.status = "planned"
        run.intent = plan.intent
        run.confidence = plan.confidence
        run.plan_json = plan.model_dump(mode="json", exclude_none=True)
        db.commit()

    def save_tool_result(self, db: Session, run: AgentRun, call: PlannedToolCall | None, result: ToolResult) -> None:
        row = AgentToolCall(
            agent_run_id=run.id,
            tool_call_id=result.tool_call_id,
            tool_name=result.tool_name,
            status=result.status,
            input_json=call.input if call else {},
            output_json=result.output,
            error=result.error,
            latency_ms=result.latency_ms,
        )
        db.add(row)
        db.commit()

    def complete(self, db: Session, run: AgentRun, response: dict) -> None:
        run.status = "completed"
        run.response_json = response
        run.completed_at = datetime.now(timezone.utc)
        db.commit()

    def fail(self, db: Session, run: AgentRun, error: str) -> None:
        run.status = "failed"
        run.error = error[:4000]
        run.completed_at = datetime.now(timezone.utc)
        db.commit()


agent_run_store = AgentRunStore()
