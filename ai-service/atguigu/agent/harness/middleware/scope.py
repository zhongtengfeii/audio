from langchain.agents.middleware import AgentMiddleware

from atguigu.agent.harness.rule.skill import SKILLS


class SkillScopeMiddleware(AgentMiddleware):
    async def awrap_model_call(self, request, handler):
        names = SKILLS.get(request.state.get("skill_code"), set())
        return await handler(
            request.override(
                tools=[
                    t
                    for t in request.tools
                    if t.name in names or t.name == "AgentOutput"
                ]
            )
        )
