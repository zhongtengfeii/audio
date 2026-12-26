import time

import httpx

from ..rule.action import WRITES
from .catalog import TOOL_CATALOG


class BusinessError(Exception):
    pass


class ToolExecutor:
    def __init__(self, client, user_id, steps):
        self.client = client
        self.user_id = user_id
        self.steps = steps

    async def read(self, name, **params):
        return await self._request(
            name, {k: v for k, v in params.items() if v is not None}
        )

    async def submit(self, task):
        return await self._request(
            WRITES[task["id"]], {}, task["body"], task["confirmation_id"]
        )

    async def _request(self, name, params, body=None, key=None):
        path = TOOL_CATALOG.path(name, params, write=body is not None)
        headers = {"X-User-Id": self.user_id}
        if key:
            headers["Idempotency-Key"] = key
        start = time.perf_counter()
        ok = False
        try:
            for attempt in range(2):
                try:
                    r = await self.client.request(
                        "POST" if key else "GET",
                        path,
                        headers=headers,
                        params=params,
                        json=body,
                    )
                    if 400 <= r.status_code < 500:
                        raise BusinessError(r.json().get("message", "业务校验失败"))
                    r.raise_for_status()
                    result = r.json()
                    ok = True
                    return result["data"]
                except httpx.HTTPError:
                    if attempt:
                        raise
        finally:
            self.steps.append(
                {
                    "node": "tool",
                    "tool": name,
                    "success": ok,
                    "ms": round((time.perf_counter() - start) * 1000),
                }
            )
