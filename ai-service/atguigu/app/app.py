from contextlib import asynccontextmanager

from fastapi import FastAPI

from atguigu.agent.agent import create_ai_agent
from atguigu.app.routers import admin, run
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import engine, init_db


@asynccontextmanager
async def lifespan(app):
    if get_settings().auto_create_tables:
        await init_db()
    app.state.agent = create_ai_agent()
    yield
    await engine.dispose()


app = FastAPI(title="悦听 · 智能客服引擎", lifespan=lifespan)
app.include_router(run.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"status": "ok", "model": bool(app.state.agent)}
