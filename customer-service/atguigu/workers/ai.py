import asyncio
import json
import logging

import httpx
from redis.exceptions import RedisError

from atguigu.app.services.auth import encode_access_token
from atguigu.app.services.chat import ChatService
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import session_factory
from atguigu.infrastructure.redis_client import redis_client

logger = logging.getLogger(__name__)


class AIWorker:
    async def start(self):
        while True:
            try:
                if not await self._claim_process_turn():
                    await asyncio.sleep(
                        get_settings().ai_worker_poll_interval_ms / 1000
                    )
            except Exception as exc:
                logger.error("Worker failed: %s", type(exc).__name__)
                await asyncio.sleep(2)

    async def _claim_process_turn(self):
        async with session_factory() as session:
            chat = ChatService(session)
            claim = await chat.claim_turn_build_payload()
            if not claim:
                return False
            turn, payload, user = claim
            try:
                result = await asyncio.wait_for(
                    self._call_ai_service(payload, user, turn.response_mode == "sse"),
                    get_settings().ai_timeout_seconds,
                )
            except Exception as exc:
                logger.warning("turn %s: %s", turn.id, type(exc).__name__)
                await chat.finish_turn(turn, None, exc)
            else:
                await chat.finish_turn(turn, result, None)
            return True

    async def _call_ai_service(self, payload, user, stream):
        s = get_settings()
        headers = {
            "Authorization": "Bearer " + encode_access_token(user),
            "X-Internal-Service-Token": s.internal_service_token,
        }
        url = s.ai_service_url.rstrip("/") + "/internal/v1/agent/runs"
        async with httpx.AsyncClient(
            headers=headers, timeout=s.ai_timeout_seconds, trust_env=False
        ) as client:
            if not stream:
                r = await client.post(url, json=payload)
                r.raise_for_status()
                return r.json()
            publish = bool(s.redis_url)
            async with client.stream("POST", url + "/stream", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    if event["event"] == "result":
                        return event["data"]
                    if publish:
                        try:
                            await redis_client.publish(
                                "turn:" + payload["turn_id"], line[6:]
                            )
                        except RedisError:
                            publish = False
            raise RuntimeError("AI 流未完整结束")
