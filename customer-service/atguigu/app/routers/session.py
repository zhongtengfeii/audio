import asyncio
import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError
from sqlalchemy import select

from atguigu.app.dependencies import ChatServiceDep, UserRoleDep
from atguigu.app.models.models import Conversation, ConversationTurn, Message
from atguigu.app.schemas import ChatMessageRequest
from atguigu.app.services.chat import public_state
from atguigu.common.settings import get_settings
from atguigu.common.utils import get_uid
from atguigu.infrastructure.db import session_factory
from atguigu.infrastructure.redis_client import redis_client

router = APIRouter(prefix="/api/v1")


@router.get("/sessions")
async def sessions(user: UserRoleDep, chat: ChatServiceDep):
    first = (
        select(Message.content)
        .where(Message.conversation_id == Conversation.id)
        .order_by(Message.id)
        .limit(1)
        .scalar_subquery()
    )
    rows = await chat.db.execute(
        select(Conversation, first)
        .where(Conversation.user_id == user.user_id)
        .order_by(Conversation.last_active_at.desc())
    )
    return [
        {
            "id": c.id,
            "active": c.mode != "CLOSED",
            "title": (m or {}).get("text", "")[:30] or "新会话",
            "updated_at": c.last_active_at,
        }
        for c, m in rows
    ]


@router.post("/sessions")
async def create(user: UserRoleDep, chat: ChatServiceDep):
    return {"id": (await chat.activate(user.user_id)).id}


@router.post("/sessions/{cid}/restore")
async def restore(cid: str, user: UserRoleDep, chat: ChatServiceDep):
    return {"id": (await chat.activate(user.user_id, cid)).id}


@router.get("/sessions/{cid}/messages")
async def messages(cid: str, user: UserRoleDep, chat: ChatServiceDep):
    return await chat.history(user.user_id, cid)


@router.get("/sessions/{cid}/state")
async def state(cid: str, user: UserRoleDep, chat: ChatServiceDep):
    await chat.owned(user.user_id, cid)
    s = await chat.state(cid)
    return {
        **public_state(s.data),
        "version": s.version,
        "busy": bool(await chat.busy(cid)),
    }


@router.get("/sessions/{cid}/traces")
async def traces(cid: str, user: UserRoleDep, chat: ChatServiceDep):
    if not get_settings().debug_chat:
        raise HTTPException(404)
    await chat.owned(user.user_id, cid)
    return (
        await chat.db.scalars(
            select(ConversationTurn.diagnostics)
            .where(ConversationTurn.conversation_id == cid)
            .order_by(ConversationTurn.created_at.desc())
            .limit(30)
        )
    ).all()


async def events(tid, streaming=True):
    # Redis is a latency optimization. A late subscriber can always recover the committed text.
    yield "start", {"turn_id": tid}
    sub = None
    sent = ""
    deadline = time.monotonic() + get_settings().ai_worker_max_attempts * (
        get_settings().ai_timeout_seconds + 10
    )
    try:
        if streaming and get_settings().redis_url:
            try:
                sub = redis_client.pubsub()
                await sub.subscribe("turn:" + tid)
            except RedisError:
                if sub:
                    await sub.aclose()
                sub = None
        while time.monotonic() < deadline:
            if sub:
                try:
                    msg = await sub.get_message(
                        ignore_subscribe_messages=True, timeout=0.1
                    )
                    if msg:
                        e = json.loads(msg["data"])
                        if e["event"] == "delta":
                            sent += e["data"]
                        yield e["event"], e["data"]
                        continue
                except RedisError:
                    await sub.aclose()
                    sub = None
            else:
                await asyncio.sleep(0.1)
            async with session_factory() as db:
                turn = await db.get(ConversationTurn, tid)
            if not turn or turn.status == "SUPERSEDED":
                break
            if not turn.result:
                continue
            result = turn.result
            if not result["text"].startswith(sent):
                yield "reset", ""
                sent = ""
            for i in range(len(sent), len(result["text"]), 8):
                yield "delta", result["text"][i : i + 8]
            for card in result.get("cards", []):
                yield "card", card
            yield "state", result["state"]
            yield "done", result
            return
        yield "error", "处理超时，请刷新会话查看结果。"
    finally:
        if sub:
            await sub.aclose()


@router.post("/chat/stream")
async def stream(msg: ChatMessageRequest, user: UserRoleDep, chat: ChatServiceDep):
    tid = await chat.process_chat(user.user_id, msg, "sse")

    async def generate():
        async for event, data in events(tid):
            yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.post("/chat/completions")
async def complete(msg: ChatMessageRequest, user: UserRoleDep, chat: ChatServiceDep):
    tid = await chat.process_chat(user.user_id, msg, "sync")
    async for event, data in events(tid, False):
        if event == "done":
            return data
    raise HTTPException(504, "等待超时，请重新加载会话")


@router.post("/sessions/{cid}/cancel")
async def cancel(cid: str, user: UserRoleDep, chat: ChatServiceDep):
    return await complete(
        ChatMessageRequest(
            conversation_id=cid,
            message_id=get_uid("cancel"),
            type="text",
            content={"text": "取消"},
        ),
        user,
        chat,
    )
