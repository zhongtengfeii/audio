import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from atguigu.app.routers import admin, audio, chat, realtime, session
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import engine, init_db
from atguigu.infrastructure.redis_client import redis_client
from atguigu.workers.ai import AIWorker
from atguigu.workers.realtime import RealtimeWorker


@asynccontextmanager
async def lifespan(app):
    s = get_settings()
    if s.auto_create_tables:
        await init_db()
    async with httpx.AsyncClient(
        base_url=s.audio_base_url.rstrip("/") + "/", trust_env=False, timeout=12
    ) as client:
        app.state.audio = client
        tasks = [asyncio.create_task(AIWorker().start())]
        if s.redis_url:
            tasks.append(asyncio.create_task(RealtimeWorker().start()))
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await redis_client.aclose()
            await engine.dispose()


app = FastAPI(title="悦听书屋 · 用户与客服", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for module in (chat, admin, realtime, session, audio):
    app.include_router(module.router)


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc: IntegrityError):
    return JSONResponse({"detail": "状态已更新，请刷新会话。"}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok"}
