import asyncio
import os

import pytest

os.environ.update(
    JWT_SECRET="local-test-only-not-a-real-credential",
    INTERNAL_SERVICE_TOKEN="test-only",
    DATABASE_URL="sqlite+aiosqlite://",
    DEMO_LOGIN="false",
)
from datetime import timedelta

from atguigu.app.models.models import ActionExecution, Base
from atguigu.app.schemas import ChatMessageRequest
from atguigu.app.services.auth import authorized_user, encode_access_token
from atguigu.app.services.chat import ChatService
from atguigu.common.utils import get_utcnow
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def test_session_roundtrip_and_expired_worker(tmp_path):
    async def test():
        engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "test.db"))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with sessions() as db:
            chat = ChatService(db)
            cid = (await chat.activate("11")).id
            payload = ChatMessageRequest(
                message_id="1",
                type="text",
                content={"text": "申请退款"},
                conversation_id=cid,
            )
            tid = await chat.process_chat("11", payload, "sync")
            assert tid == await chat.process_chat("11", payload, "sync")
            with pytest.raises(HTTPException):
                await chat.activate("11")
            await db.rollback()
            old, body, user = await chat.claim_turn_build_payload()
            assert user == "11" and body["state"] == {}
            old.lease_until = get_utcnow() - timedelta(seconds=5)
            await db.commit()
            async with sessions() as second:
                current = ChatService(second)
                new, _, _ = await current.claim_turn_build_payload()
                assert new.attempts == 2
                await chat.finish_turn(old, {"text": "late", "state": {}}, None)
                await current.finish_turn(
                    new,
                    {
                        "text": "请确认",
                        "state": {
                            "current_task": {
                                "id": "refund_apply",
                                "confirmation_id": "confirm1",
                            }
                        },
                    },
                    None,
                )
        async with sessions() as db:
            chat = ChatService(db)
            assert (await chat.state(cid)).version == 1
            assert (await db.get(ActionExecution, "confirm1")).status == "pending"
            assert len(await chat.history("11", cid)) == 2
            with pytest.raises(HTTPException):
                await chat.history("22", cid)
            await chat.activate("11")
            await chat.activate("11", cid)
            assert (await chat.state(cid)).data["current_task"]["id"] == "refund_apply"
        await engine.dispose()

    asyncio.run(test())


def test_auth_and_message_validation():
    assert (
        authorized_user("Bearer " + encode_access_token("11"), "user").user_id == "11"
    )
    with pytest.raises(HTTPException):
        authorized_user("Bearer invalid", "user")
    with pytest.raises(ValueError):
        ChatMessageRequest(
            message_id="1", type="action", content={"action": "confirm_ticket"}
        )
    with pytest.raises(ValueError):
        ChatMessageRequest(
            message_id="1",
            type="object",
            content={"object_type": "album", "album_id": -3},
        )
