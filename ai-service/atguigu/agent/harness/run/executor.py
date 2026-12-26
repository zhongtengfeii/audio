import asyncio
import json
import time
from copy import deepcopy

import httpx
from sqlalchemy import select

from atguigu.app.models.models import (
    AgentRunStep,
    AgentToolCall,
    AgentTrace,
    KnowledgeChunk,
)
from atguigu.common.settings import get_settings
from atguigu.common.utils import get_uid

from ..dialogue import DialogueManager
from ..intent import classify
from ..tool.executor import BusinessError, ToolExecutor
from ..validator.validator import Validator
from .context import RequestContext


class AgentExecutor:
    def __init__(self, session, agent=None):
        self.session = session
        self.agent = agent
        self.settings = get_settings()

    async def run_execute(self, payload, user_id):
        start = time.perf_counter()
        steps = []
        state = deepcopy(payload.state)
        state.setdefault("global_context", {})["user_id"] = user_id
        trace = AgentTrace(
            conversation_id=payload.conversation_id,
            status="RUNNING",
            model_name=self.settings.llm_model if self.agent else "local-rules",
            prompt_version=self.settings.prompt_version,
            input_tokens=0,
            output_tokens=0,
        )
        self.session.add(trace)
        await self.session.commit()
        try:
            obj = payload.current_messages[-1]["content"].copy()
            if len(payload.current_messages) > 1:
                obj["text"] = "，".join(
                    m["content"].get("text", "") for m in payload.current_messages
                )
            model = {}
            task = state.get("current_task") or {}
            preliminary = classify(obj.get("text", ""), obj, task, {})
            skill = (
                "CONTENT"
                if preliminary in ("content_search", "content_detail")
                else "GENERAL"
            )
            if self.agent and obj.get("text") and not obj.get("action"):
                from langchain_core.callbacks import UsageMetadataCallbackHandler

                cb = UsageMetadataCallbackHandler()
                try:
                    msg = {
                        "task": task.get("id"),
                        "step": task.get("step"),
                        "text": obj["text"],
                        "context": [
                            m["content"].get("text", "")[:200]
                            for m in payload.history_messages[-4:]
                        ],
                    }
                    async with httpx.AsyncClient(
                        base_url=self.settings.audio_base_url.rstrip("/") + "/",
                        timeout=self.settings.audio_timeout_seconds,
                        trust_env=False,
                    ) as client:
                        context = RequestContext(
                            trace.id, skill, ToolExecutor(client, user_id, steps)
                        )
                        response = await asyncio.wait_for(
                            self.agent.ainvoke(
                                {
                                    "messages": [
                                        ("user", json.dumps(msg, ensure_ascii=False))
                                    ],
                                    "skill_code": skill,
                                },
                                context=context,
                                config={"callbacks": [cb], "recursion_limit": 6},
                            ),
                            timeout=18,
                        )
                    model = response["structured_response"].model_dump()
                    for data in cb.usage_metadata.values():
                        trace.input_tokens += data["input_tokens"]
                        trace.output_tokens += data["output_tokens"]
                except Exception as exc:
                    steps.append(
                        {"node": "model_fallback", "error": type(exc).__name__}
                    )
            steps.append(
                {
                    "node": "understand",
                    "ms": round((time.perf_counter() - start) * 1000),
                }
            )
            chunks = []
            if (
                preliminary == "knowledge_query"
                or model.get("intent") == "knowledge_query"
            ):
                chunks = (
                    await self.session.scalars(
                        select(KnowledgeChunk)
                        .order_by(KnowledgeChunk.created_at.desc())
                        .limit(300)
                    )
                ).all()
                await self.session.commit()
            async with httpx.AsyncClient(
                base_url=self.settings.audio_base_url.rstrip("/") + "/",
                timeout=self.settings.audio_timeout_seconds,
                trust_env=False,
            ) as client:
                dialog = DialogueManager(
                    state, ToolExecutor(client, user_id, steps), chunks
                )
                try:
                    result = Validator.validate(await dialog.turn(obj, model))
                except BusinessError as exc:
                    result = dialog.reply(str(exc) + "。请重新核对资料。", finish=True)
            current = state.get("current_task") or {}
            steps.append(
                {
                    "node": "decision",
                    "skill": skill,
                    "intent": state.get("current_intent"),
                    "workflow": current.get("id"),
                    "step": current.get("step"),
                    "slots": list(current.get("slots", {})),
                }
            )
            trace.status = "COMPLETED"
            trace.result = {
                "intent": state.get("current_intent"),
                "cards": [c["type"] for c in result["cards"]],
            }
        except Exception as exc:
            trace.status = "FAILED"
            trace.result = {"error": type(exc).__name__}
            raise
        finally:
            trace.latency_ms = round((time.perf_counter() - start) * 1000)
            for step in steps:
                self.session.add(
                    AgentRunStep(trace_id=trace.id, turn_id=payload.turn_id, data=step)
                )
                if "tool" in step:
                    self.session.add(
                        AgentToolCall(
                            trace_id=trace.id,
                            tool_name=step["tool"],
                            tool_call_id=get_uid("call"),
                            arguments={},
                            success=step["success"],
                            latency_ms=step["ms"],
                        )
                    )
            await self.session.commit()
        result["diagnostics"] = {
            "trace_id": trace.id,
            "turn_id": payload.turn_id,
            "steps": steps,
            "ms": trace.latency_ms,
            "tokens": trace.input_tokens + trace.output_tokens,
        }
        return result
