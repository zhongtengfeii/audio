"""Explicit web-facing allowlist. Identity comes from JWT, never query or forwarded headers."""

import asyncio

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from atguigu.app.dependencies import UserRoleDep
from atguigu.app.services.auth import encode_access_token
from atguigu.common.settings import get_settings

router = APIRouter(prefix="/api/v1")


class DemoLogin(BaseModel):
    user_id: str


async def fetch(client, user, path, params=None, method="GET", body=None):
    try:
        r = await client.request(
            method, path, headers={"X-User-Id": user}, params=params, json=body
        )
        data = r.json()
        if r.is_error:
            raise HTTPException(r.status_code, data.get("message", "业务请求失败"))
        return data["data"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(502, "听书服务暂不可用，请稍后重试") from exc


@router.get("/auth/demo-users")
async def demo_users():
    s = get_settings()
    return s.demo_users if s.demo_login else []


@router.post("/auth/demo-login")
async def login(data: DemoLogin, request: Request):
    s = get_settings()
    if not s.demo_login or data.user_id not in s.demo_users:
        raise HTTPException(403, "演示登录未启用或账号不可用")
    profile = await fetch(request.app.state.audio, data.user_id, "me")
    if (
        data.user_id in ("910001", "910002")
        and profile["user"]["userNo"] != "YT00" + data.user_id[-1]
    ):
        raise HTTPException(403, "演示身份不匹配")
    return {
        "token": encode_access_token(data.user_id),
        "profile": profile,
        "debug": s.debug_chat,
    }


@router.get("/home")
async def home(user: UserRoleDep, request: Request):
    async def get(path, **params):
        return await fetch(request.app.state.audio, user.user_id, path, params)

    albums, latest, history, ranking = await asyncio.gather(
        get("albums", pageSize=12),
        get("albums", sortBy="newest", pageSize=6),
        get("listening-progress", pageSize=1),
        get("rankings", rankingType="hot_album"),
    )
    return {
        "albums": albums["list"],
        "latest": latest["list"],
        "recent": history["list"],
        "rankings": ranking["rankings"],
    }


ROUTES = {
    "GET": [
        "categories",
        "tags",
        "albums",
        "albums/{id}",
        "albums/{id}/tracks",
        "tracks/{id}",
        "rankings",
        "comments",
        "listening-progress",
        "playback-history",
        "bookshelf",
        "me",
        "vip-plans",
        "entitlements",
        "orders",
        "orders/{id}",
        "refunds",
        "support-tickets",
        "support-tickets/{id}",
        "search",
    ],
    "POST": ["tracks/{id}/play-url", "play-sessions", "bookshelf"],
    "PATCH": ["play-sessions/{id}"],
    "PUT": ["listening-progress"],
    "DELETE": ["bookshelf/{id}"],
}


def route(path, method):
    async def proxy(request: Request, user: UserRoleDep, id: int):
        if id < 1:
            raise HTTPException(422, "编号不正确")
        return await call(request, user, path.format(id=id))

    async def simple(request: Request, user: UserRoleDep):
        return await call(request, user, path)

    async def call(request, user, target):
        params = dict(request.query_params)
        if target == "search":
            target = "albums"
        body = None
        if method in ("PUT", "POST", "PATCH") and await request.body():
            try:
                body = await request.json()
            except ValueError as exc:
                raise HTTPException(422, "无效请求") from exc
        return await fetch(
            request.app.state.audio, user.user_id, target, params, method, body
        )

    router.add_api_route(
        "/" + path,
        proxy if "{id}" in path else simple,
        methods=[method],
        name=method + " " + path,
    )


for method, paths in ROUTES.items():
    for path in paths:
        route(path, method)
