from typing import Any, Literal

from pydantic import BaseModel


class AgentRunPayload(BaseModel):
    conversation_id: str
    current_messages: list[dict[str, Any]]
    history_messages: list[dict[str, Any]]

    turn_id: str = "adhoc"
    state: dict[str, Any] = {}
    state_version: int = 0


class CurrentUser(BaseModel):
    user_id: str
    role: Literal["user", "admin"]
    access_token: str
