from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import User


ToolPermission = Literal["safe_read", "user_data_write", "external_fetch", "admin"]


class ToolContext(BaseModel):
    user_id: str
    chat_id: str
    context: dict[str, Any]


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1
    backoff_ms: int = 150


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]
    permission: ToolPermission
    timeout_seconds: int
    retry_policy: RetryPolicy
    handler: Callable[[Session, User, BaseModel, ToolContext], dict[str, Any]]

    def metadata(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema.model_json_schema() if hasattr(self.input_schema, "model_json_schema") else {"type": "object"},
            "output_schema": self.output_schema.model_json_schema() if hasattr(self.output_schema, "model_json_schema") else {"type": "object"},
            "permission": self.permission,
            "timeout_seconds": self.timeout_seconds,
            "retry_policy": {
                "max_attempts": self.retry_policy.max_attempts,
                "backoff_ms": self.retry_policy.backoff_ms,
            },
        }
