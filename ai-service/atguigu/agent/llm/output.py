from typing import Literal

from pydantic import BaseModel, Field


class AgentOutput(BaseModel):
    intent: Literal[
        "content_search",
        "content_detail",
        "membership_query",
        "order_query",
        "playback_query",
        "refund_apply",
        "refund_query",
        "ticket_create",
        "ticket_query",
        "knowledge_query",
        "chitchat",
        "clarify",
        "continue_task",
    ]
    album_name: str | None = None
    keyword: str | None = None
    reason: str | None = None
    description: str | None = None
    greeting: str | None = Field(default=None, max_length=100)
    clarification: str | None = Field(default=None, max_length=150)
