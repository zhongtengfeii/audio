from dataclasses import dataclass

from langchain.agents import AgentState


@dataclass
class RequestContext:
    trace_id: str
    skill_code: str = "GENERAL"
    tools: object | None = None


class AgentRunState(AgentState):
    skill_code: str
