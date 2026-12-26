from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import and_, or_, select, update

from atguigu.app.models.models import (
    ActionExecution,
    Conversation,
    ConversationState,
    ConversationTurn,
    Message,
)
from atguigu.app.services.realtime import RealtimeService
from atguigu.common.settings import get_settings
from atguigu.common.utils import get_uid, get_utcnow


def public_state(data):
    def summary(task):
        if not task:
            return None
        return {k: v for k, v in task.items() if k not in ("body", "card")}

    return {
        "current_intent": data.get("current_intent"),
        "current_task": summary(data.get("current_task")),
        "task_stack": [summary(t) for t in data.get("task_stack", [])],
    }


class ChatService:
    def __init__(self, session):
        self.db = session
        self.settings = get_settings()
        self.realtime = RealtimeService(session)

    async def owned(self, user, cid):
        conv = await self.db.get(Conversation, cid)
        if not conv or conv.user_id != user:
            raise HTTPException(404, "找不到会话")
        return conv

    async def active(self, user):
        return await self.db.scalar(
            select(Conversation)
            .where(Conversation.user_id == user, Conversation.mode != "CLOSED")
            .with_for_update()
        )

    async def state(self, cid):
        snapshot = await self.db.get(ConversationState, cid)
        if not snapshot:
            snapshot = ConversationState(conversation_id=cid, data={}, version=0)
            self.db.add(snapshot)
            await self.db.flush()
        return snapshot

    async def busy(self, cid):
        return await self.db.scalar(
            select(ConversationTurn)
            .where(
                ConversationTurn.conversation_id == cid,
                ConversationTurn.status.in_(["RUNNING", "COLLECTING"]),
            )
            .with_for_update()
        )

    async def activate(self, user, target=None):
        previous = await self.active(user)
        if previous and previous.id == target:
            return previous
        if previous:
            if previous.mode != "AI" or await self.busy(previous.id):
                raise HTTPException(409, "请等待当前会话处理完成")
            previous.mode = "CLOSED"
            await self.db.flush()
        if target:
            conv = await self.owned(user, target)
            conv.mode = "AI"
            conv.last_active_at = get_utcnow()
        else:
            conv = Conversation(id=get_uid("conv"), user_id=user, mode="AI")
            self.db.add(conv)
        await self.db.flush()
        await self.state(conv.id)
        await self.db.commit()
        return conv

    async def history(self, user, cid=None):
        query = (
            select(Message)
            .join(Conversation)
            .where(Conversation.user_id == user)
            .order_by(Message.id)
        )
        if cid:
            await self.owned(user, cid)
            query = query.where(Message.conversation_id == cid)
        return [
            {
                "conversation_id": m.conversation_id,
                "message_id": m.message_id,
                "role": m.role,
                "type": m.message_type,
                "content": m.content,
            }
            for m in (await self.db.scalars(query)).all()
        ]

    async def get_chat_history(self, user):
        conv = await self.active(user) or await self.activate(user)
        return {
            "conversation_id": conv.id,
            "conversation_mode": conv.mode,
            "messages": await self.history(user, conv.id),
        }

    async def process_chat(self, user, payload, mode="async"):
        conv = await self.active(user) or await self.activate(user)
        if payload.conversation_id and payload.conversation_id != conv.id:
            raise HTTPException(409, "请先恢复该会话")
        old = await self.db.scalar(
            select(Message).where(Message.message_id == payload.message_id)
        )
        if old:
            if (
                old.conversation_id != conv.id
                or old.content != payload.content
                or old.message_type != payload.type
            ):
                raise HTTPException(409, "消息编号已使用")
            await self.db.commit()
            return old.turn_id
        msg = Message(
            message_id=payload.message_id,
            role="USER",
            message_type=payload.type,
            content=payload.content,
            conversation_id=conv.id,
        )
        if conv.mode != "AI":
            if mode != "async":
                raise HTTPException(409, "会话正在由人工处理")
            self.db.add(msg)
            self.realtime.add_event(msg, conv, notify_staff=True)
            await self.db.commit()
            return None
        turn = await self.busy(conv.id)
        if turn and not (
            turn.status == "COLLECTING"
            and mode == turn.response_mode == "async"
            and not turn.attempts
            and payload.type == "text"
        ):
            raise HTTPException(409, "上一条消息正在处理，请稍后再发送")
        state = await self.state(conv.id)
        if not turn:
            turn = ConversationTurn(
                id=get_uid("turn"),
                conversation_id=conv.id,
                response_mode=mode,
                state_version=state.version,
                status="COLLECTING",
            )
            self.db.add(turn)
        turn.collect_until = get_utcnow() + timedelta(
            milliseconds=self.settings.message_merge_delay_ms if mode == "async" else 0
        )
        conv.last_active_at = get_utcnow()
        msg.turn_id = turn.id
        self.db.add(msg)
        await self.db.flush()
        turn.snapshot_message_id = msg.id
        await self.db.commit()
        return turn.id

    async def claim_turn_build_payload(self):
        now = get_utcnow()
        query = (
            select(ConversationTurn)
            .where(
                or_(
                    and_(
                        ConversationTurn.status == "COLLECTING",
                        ConversationTurn.collect_until <= now,
                    ),
                    and_(
                        ConversationTurn.status == "RUNNING",
                        ConversationTurn.lease_until <= now,
                    ),
                )
            )
            .order_by(ConversationTurn.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        turn = await self.db.scalar(query)
        if not turn:
            return None
        conv = await self.db.get(Conversation, turn.conversation_id)
        state = await self.state(conv.id)
        turn.status = "RUNNING"
        turn.attempts += 1
        turn.lease_until = now + timedelta(
            seconds=self.settings.ai_timeout_seconds + 30
        )
        msgs = list(
            (
                await self.db.scalars(
                    select(Message)
                    .where(
                        Message.conversation_id == conv.id,
                        Message.id <= turn.snapshot_message_id,
                    )
                    .order_by(Message.id.desc())
                    .limit(40)
                )
            ).all()
        )[::-1]
        payload = {
            "turn_id": turn.id,
            "conversation_id": conv.id,
            "state": state.data,
            "state_version": state.version,
            "current_messages": [],
            "history_messages": [],
        }
        for m in msgs:
            payload[
                "current_messages" if m.turn_id == turn.id else "history_messages"
            ].append({"role": m.role, "type": m.message_type, "content": m.content})
        await self.db.commit()
        return turn, payload, conv.user_id

    async def finish_turn(self, claimed, result, error):
        # Fence expired workers: only the current lease owner may settle.
        # Lock the parent first, as in process_chat/activate, to avoid lock inversion.
        attempt = claimed.attempts
        conv = await self.db.get(
            Conversation,
            claimed.conversation_id,
            with_for_update=True,
            populate_existing=True,
        )
        turn = await self.db.scalar(
            select(ConversationTurn)
            .where(
                ConversationTurn.id == claimed.id,
                ConversationTurn.status == "RUNNING",
                ConversationTurn.attempts == attempt,
            )
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        if not turn:
            return
        state = await self.db.get(ConversationState, conv.id, populate_existing=True)
        if state.version != turn.state_version:
            turn.status = "SUPERSEDED"
            await self.db.commit()
            return
        if error and attempt < self.settings.ai_worker_max_attempts:
            turn.status = "COLLECTING"
            turn.collect_until = get_utcnow() + timedelta(
                seconds=self.settings.ai_worker_retry_delay_seconds
            )
            await self.db.commit()
            return
        if error:
            turn.status = "FAILED"
            turn.diagnostics = {"error": type(error).__name__}
            result = {
                "text": "服务暂时不可用，本轮结果未确认。请查看申请记录或稍后重试。",
                "cards": [],
            }
        else:
            turn.status = "COMPLETED"
            turn.diagnostics = result.pop("diagnostics", {})
            state.data = result.pop("state")
            state.version += 1
            operation = result.pop("operation", None)
            if operation:
                record = await self.db.get(ActionExecution, operation["id"])
                if not record or record.conversation_id != conv.id:
                    raise ValueError("操作编号不匹配")
                record.status = "submitted"
                record.result = operation
            live = [
                t.get("confirmation_id")
                for t in (
                    state.data.get("task_stack", [])
                    + [state.data.get("current_task") or {}]
                )
                if t.get("confirmation_id")
            ]
            await self.db.flush()
            await self.db.execute(
                update(ActionExecution)
                .where(
                    ActionExecution.conversation_id == conv.id,
                    ActionExecution.status == "pending",
                    ActionExecution.id.not_in(live),
                )
                .values(status="cancelled")
            )
            pending = (state.data.get("current_task") or {}).get("confirmation_id")
            if pending and not await self.db.get(ActionExecution, pending):
                self.db.add(
                    ActionExecution(
                        id=pending, conversation_id=conv.id, status="pending"
                    )
                )
        turn.finished_at = conv.last_active_at = get_utcnow()
        turn.result = {
            **result,
            "conversation_id": conv.id,
            "turn_id": turn.id,
            "state": public_state(state.data),
            "version": state.version,
        }
        msg = Message(
            message_id=get_uid("msg"),
            conversation_id=conv.id,
            turn_id=turn.id,
            role="AI",
            message_type="text",
            content=result,
        )
        self.db.add(msg)
        self.realtime.add_event(msg, conv, notify_user=True)
        await self.db.commit()
