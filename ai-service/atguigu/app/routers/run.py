import asyncio
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from atguigu.app.dependencies import (
    AgentExecutorDep,
    UserInfoRole,
    require_internal_service,
)
from atguigu.app.schemas import AgentRunPayload

router = APIRouter(
    prefix="/internal/v1", dependencies=[Depends(require_internal_service)]
)


@router.post("/agent/runs")
async def run(payload: AgentRunPayload, user: UserInfoRole, agent: AgentExecutorDep):
    return await agent.run_execute(payload, user.user_id)


@router.post("/agent/runs/stream")
async def stream(payload: AgentRunPayload, user: UserInfoRole, agent: AgentExecutorDep):
    async def events():
        yield 'data: {"event":"status","data":"正在核对信息"}\n\n'
        result = await agent.run_execute(payload, user.user_id)
        # Never publish unvalidated model output or announce a write before settlement.
        if not result.get("operation"):
            for i in range(0, len(result["text"]), 8):
                yield (
                    "data: "
                    + json.dumps(
                        {"event": "delta", "data": result["text"][i : i + 8]},
                        ensure_ascii=False,
                    )
                    + "\n\n"
                )
                await asyncio.sleep(0.025)
        yield (
            "data: "
            + json.dumps({"event": "result", "data": result}, ensure_ascii=False)
            + "\n\n"
        )

    return StreamingResponse(events(), media_type="text/event-stream")
