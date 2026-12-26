"""Redis wakes live sockets; the committed outbox covers missed notifications."""

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from redis.exceptions import RedisError
from sqlalchemy import func, select

from atguigu.app.models.models import RealtimeEvent
from atguigu.app.services.auth import decode_access_token
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import session_factory
from atguigu.infrastructure.redis_client import redis_client

router = APIRouter(prefix="/api/v1", tags=["实时消息"])


async def notifications(channel: str, wake: asyncio.Event):
    while True:
        try:
            async with redis_client.pubsub() as sub:
                await sub.subscribe(channel)
                async for message in sub.listen():
                    if message["type"] == "message":
                        wake.set()
        except RedisError:
            # The sender still catches up from the database while disconnected.
            await asyncio.sleep(5)


async def forward(ws: WebSocket, channel: str, cursor: int, wake: asyncio.Event):
    while True:
        try:
            await asyncio.wait_for(wake.wait(), timeout=5)
        except TimeoutError:
            pass
        wake.clear()
        async with session_factory() as db:
            rows = (
                await db.execute(
                    select(RealtimeEvent.id, RealtimeEvent.data)
                    .where(RealtimeEvent.target == channel, RealtimeEvent.id > cursor)
                    .order_by(RealtimeEvent.id)
                    .limit(100)
                )
            ).all()
        for cursor, data in rows:
            await ws.send_json(data)
        if len(rows) == 100:
            wake.set()


async def disconnected(ws: WebSocket):
    while True:
        if (await ws.receive())["type"] == "websocket.disconnect":
            return


@router.websocket("/realtime")
async def realtime_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        auth = await asyncio.wait_for(ws.receive_json(), timeout=10)
        user = decode_access_token(auth["token"])
        if user.role not in ("user", "staff"):
            raise ValueError("不支持此角色")
    except WebSocketDisconnect:
        return
    except Exception:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION, reason="获取用户信息失败")
        return
    channel = user.user_id if user.role == "user" else "staff"
    async with session_factory() as db:
        cursor = (
            await db.scalar(
                select(func.max(RealtimeEvent.id)).where(
                    RealtimeEvent.target == channel
                )
            )
            or 0
        )
    await ws.send_json({"event_type": "connected"})
    wake = asyncio.Event()
    tasks = [
        asyncio.create_task(forward(ws, channel, cursor, wake)),
        asyncio.create_task(disconnected(ws)),
    ]
    if get_settings().redis_url:
        tasks.append(asyncio.create_task(notifications(channel, wake)))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        pass
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
