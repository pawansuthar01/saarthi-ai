from typing import Any, Literal

from pydantic import BaseModel, Field


AgentIntent = Literal[
    "general_chat",
    "greeting",
    "opportunity_search",
    "follow_up",
    "profile_update",
    "clarification",
    "out_of_scope",
    "complaint",
    "feedback",
]

ResponseStyle = Literal["chat", "cards", "questions", "table", "refusal"]


class InsightDirective(BaseModel):
    """Safe presentation data for the optional, agent-controlled context panel."""
    id: str
    type: Literal["task", "progress", "decision", "missing_information", "warning", "status", "match", "profile_gap", "candidate", "deadline", "next_action", "summary"]
    priority: Literal["low", "normal", "high"] = "normal"
    title: str
    description: str = ""
    status: str = ""
    action: str = ""
    dismissible: bool = True
    expires_when: str = ""


class PlannedToolCall(BaseModel):
    id: str
    tool_name: str
    input: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    can_run_parallel: bool = True
    required: bool = True
    failure_policy: Literal["fail_run", "continue", "ask_user", "fallback"] = "continue"
    max_retries: int = 1


class PlannedQuestion(BaseModel):
    question: str
    options: list[str] | None = None
    placeholder: str | None = None


class AIPlan(BaseModel):
    intent: AgentIntent
    confidence: float = 0.5
    reasoning_summary: str = ""
    requires_follow_up: bool = False
    follow_up_questions: list[PlannedQuestion] = Field(default_factory=list)
    profile_updates: dict[str, str] = Field(default_factory=dict)
    memory_writes: list[dict[str, Any]] = Field(default_factory=list)
    tool_calls: list[PlannedToolCall] = Field(default_factory=list)
    response_style: ResponseStyle = "chat"
    chat_title: str = ""
    chat_description: str = ""
    insights_visible: bool = False
    insights_operation: Literal["replace", "merge", "hide"] = "hide"
    insights: list[InsightDirective] = Field(default_factory=list)
    remove_insight_ids: list[str] = Field(default_factory=list)


class ToolResult(BaseModel):
    tool_call_id: str
    tool_name: str
    status: Literal["success", "failed", "skipped"]
    output: dict[str, Any] = Field(default_factory=dict)
    error: str = ""
    latency_ms: int = 0


class AgentRunResult(BaseModel):
    plan: AIPlan
    tool_results: list[ToolResult] = Field(default_factory=list)
    response: dict[str, Any]
