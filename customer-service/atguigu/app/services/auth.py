from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException
from pydantic import ValidationError

from atguigu.app.schemas import CurrentUser
from atguigu.common.settings import get_settings


def authorized_user(authorization, *roles):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "请先登录")
    user = decode_access_token(authorization[7:])
    if user.role not in roles:
        raise HTTPException(403, "无访问权限")
    return user


def decode_access_token(access_token):
    settings = get_settings()
    try:
        return CurrentUser.model_validate(
            jwt.decode(
                access_token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                options={"require": ["exp", "user_id"]},
            )
        )
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise HTTPException(401, "登录已失效") from exc


def encode_access_token(user_id):
    settings = get_settings()
    return jwt.encode(
        {
            "user_id": str(user_id),
            "role": "user",
            "exp": datetime.now(UTC) + timedelta(hours=8),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
