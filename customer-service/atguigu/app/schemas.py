from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class CurrentUser(BaseModel):
    user_id: str
    role: Literal["user", "staff", "admin"] = "user"


class Content(BaseModel):
    text: str = Field("", max_length=2000)
    object_type: Literal["album", "order", "ticket", "refund"] | None = None
    order_no: str | None = Field(None, max_length=64, pattern="^[a-zA-Z0-9_-]+$")
    album_id: int | None = Field(None, gt=0)
    track_id: int | None = Field(None, gt=0)
    position_seconds: int | None = Field(None, ge=0)
    ticket_id: int | None = Field(None, gt=0)
    refund_id: int | None = Field(None, gt=0)
    intent_hint: str | None = Field(None, max_length=40)
    action: Literal["confirm_refund", "confirm_ticket"] | None = None
    confirmation_id: str | None = Field(None, max_length=64)


class ChatMessageRequest(BaseModel):
    message_id: str = Field(min_length=1, max_length=80)
    type: Literal["text", "object", "action"]
    content: dict[str, Any]
    conversation_id: str | None = None

    @model_validator(mode="after")
    def validate_content(self):
        data = Content.model_validate(self.content)
        if self.type == "action":
            if not data.action or not data.confirmation_id:
                raise ValueError("缺少确认编号")
        elif data.action or data.confirmation_id:
            raise ValueError("操作类型错误")
        if self.type == "text" and not data.text.strip():
            raise ValueError("请输入问题")
        if self.type == "object" and not getattr(
            data,
            {
                "album": "album_id",
                "ticket": "ticket_id",
                "refund": "refund_id",
                "order": "order_no",
            }.get(data.object_type, "invalid"),
            None,
        ):
            raise ValueError("缺少业务对象")
        self.content = data.model_dump(exclude_none=True)
        return self


class ReplyMessageRequest(BaseModel):
    text: str
