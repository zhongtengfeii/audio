from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.models import Conversation, Message, RealtimeEvent
from atguigu.common.utils import get_utcnow


class RealtimeService:
    def __init__(self, session: AsyncSession):
        self._session = session

    def add_event(
        self,
        message: Message,
        conversation: Conversation,
        *,
        notify_user: bool = False,
        notify_staff: bool = False,
    ):
        """
        职责： 通用实时事件通知方法，调用方可以在任何需要给两个端展示数据的时候调用
        :param message:
        :param conversation:
        :param notify_user:
        :param notify_staff:
        :return:
        """

        # 1. 确定目标通道
        target_channels = []
        if notify_user:
            target_channels.append(conversation.user_id)
        if notify_staff:
            target_channels.append("staff")

        # 2. 确定通道数据
        channel_data = {
            "conversation_mode": conversation.mode,  # 会话模式（服务于用户端的右上角徽章实时变化、客服端）
            "conversation_id": conversation.id,
            "message_id": message.message_id,
            "turn_id": message.turn_id,
            "role": message.role,  # 头像以及气泡区位置，消息的角色
            "content": message.content,  # 消息内容
        }

        # 3.  插入
        for channel in target_channels:
            self._session.add(RealtimeEvent(target=channel, data=channel_data))

    async def claim_event(self) -> RealtimeEvent:
        """
        职责：查询未发布的事件（每次只获取一条未发布的事件）
        """
        stmt = (
            select(RealtimeEvent)
            .where(RealtimeEvent.published_at.is_(None))
            .order_by(RealtimeEvent.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        return await self._session.scalar(stmt)

    async def mark_event(self, event: RealtimeEvent):

        event.published_at = get_utcnow()

        await self._session.commit()
