from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain.tools import ToolRuntime, tool

from atguigu.common.settings import get_settings

from .harness.middleware.scope import SkillScopeMiddleware
from .harness.run.context import AgentRunState, RequestContext
from .llm.adapter import get_fallback_llm_model_client, get_main_llm_model_client
from .llm.output import AgentOutput
from .llm.prompt import get_system_prompt


@tool
def load_skill():
    """列出可用的听书技能；绝不执行写操作。"""
    from .harness.rule.skill import SKILLS

    return list(SKILLS)


@tool
async def search_albums(keyword: str, runtime: ToolRuntime[RequestContext]):
    """仅在需要识别作者、类别或作品名称时检索已发布专辑。"""
    items = await runtime.context.tools.read(
        "search_albums", keyword=keyword[:80], pageSize=3
    )
    return [row["albumTitle"] for row in items["list"]]


def create_ai_agent():
    settings = get_settings()
    if not settings.enable_llm or not (
        settings.llm_api_key or settings.llm_fallback_api_key
    ):
        return None
    models = []
    if settings.llm_api_key:
        models.append(get_main_llm_model_client())
    if settings.llm_fallback_api_key:
        models.append(get_fallback_llm_model_client())
    middleware = [SkillScopeMiddleware()]
    if len(models) > 1:
        middleware.append(ModelFallbackMiddleware(models[1]))
    return create_agent(
        model=models[0],
        tools=[load_skill, search_albums],
        system_prompt=get_system_prompt(),
        middleware=middleware,
        context_schema=RequestContext,
        state_schema=AgentRunState,
        response_format=AgentOutput,
        name="yueting",
    )
