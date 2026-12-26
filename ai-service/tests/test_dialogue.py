import asyncio
import os
from copy import deepcopy

import pytest

os.environ.update(
    JWT_SECRET="local-test-only-not-a-real-credential",
    INTERNAL_SERVICE_TOKEN="test-only",
    ENABLE_LLM="false",
    AI_DATABASE_URL="sqlite+aiosqlite://",
)
from atguigu.agent.harness.dialogue import DialogueManager
from atguigu.agent.harness.intent import classify


class Tools:
    def __init__(self):
        self.actions = []
        self.steps = []

    async def read(self, name, **kw):
        if name == "recommend_albums":
            assert kw["albumType"] == "audiobook" and kw["keyword"] == "悬疑"
            return {"list": [{"albumId": 2, "albumTitle": "雾港来客", "ratingScore": 9.5}]}
        if name == "list_orders":
            return {"list": [{"orderId": 42, "orderNo": kw["orderNo"]}]}
        if name == "get_refundable_items":
            return {
                "paymentId": 7,
                "items": [
                    {
                        "itemName": "山谷",
                        "orderItemId": i,
                        "refundQuantity": 1,
                        "refundAmount": "9.20",
                    }
                    for i in [3, 4]
                ],
            }
        if name == "get_membership":
            return {
                "member": {
                    "memberLevel": "vip",
                    "memberStatus": "active",
                    "validTo": "2028-01-01",
                }
            }
        if name in ["get_listening_progress", "get_playback_history"]:
            return {
                "list": [
                    {
                        "albumId": 1,
                        "albumTitle": "山谷来信",
                        "trackTitle": "第一章",
                        "positionSeconds": 62,
                        "lastPlayedAt": "昨天",
                    }
                ]
            }
        raise AssertionError(name)

    async def submit(self, task):
        self.actions.append(task)
        return (
            {"refund": {"refundNo": "REF1"}}
            if task["id"] == "refund_apply"
            else {"ticketNo": "TCK1"}
        )


@pytest.fixture
def dialog():
    state = {}
    tools = Tools()

    def say(text="", **extra):
        result = asyncio.run(
            DialogueManager(deepcopy(state), tools, []).turn(
                {"text": text, **extra}, {}
            )
        )
        state.update(result["state"])
        return result

    return say, tools


def test_refund_interrupt_resume_modify_and_fence(dialog):
    say, tools = dialog
    say("我要退款")
    say("ORD1234")
    assert "第一章" in say("昨天听到哪里了？")["text"]
    assert "退款类型" in say("买错了")["text"]
    pending = say("整单退款")["cards"][0]["data"]
    assert "18.40" in pending["summary"]
    assert "2028" in say("会员什么时候到期")["text"]
    assert "新" in say("我的订单号输错了")["text"]
    assert (
        "失效"
        in say(action="confirm_refund", confirmation_id=pending["confirmation_id"])[
            "text"
        ]
    )
    new = say("ORD3456")["cards"][0]["data"]
    assert new["confirmation_id"] != pending["confirmation_id"]
    assert (
        "失效"
        in say(action="confirm_refund", confirmation_id=pending["confirmation_id"])[
            "text"
        ]
    )
    assert not tools.actions
    assert (
        "REF1"
        in say(action="confirm_refund", confirmation_id=new["confirmation_id"])["text"]
    )
    say("确认")
    assert len(tools.actions) == 1


def test_selected_items_and_cancel(dialog):
    say, tools = dialog
    assert "序号" in say("订单ORD1234买错了，申请部分退款")["text"]
    assert "9.20" in say("2")["cards"][0]["data"]["summary"]
    say("取消")
    say("确认")
    assert tools.actions == []


def test_ticket_no_order(dialog):
    say, tools = dialog
    say("我要提交工单")
    say("账号问题")
    say("账号提示异常，无法登录")
    say("确认提交")
    assert tools.actions[0]["body"]["relatedType"] == "none"


def test_ticket_switch_cancel(dialog):
    say, tools = dialog
    say("我要退款")
    say("播放异常，提交工单")
    assert "订单号" in say("取消")["text"]
    assert not tools.actions


def test_playback_object_and_knowledge(dialog):
    say, _ = dialog
    assert "哪一天" in say("查播放记录")["text"]
    assert "第一章" in say(object_type="album", album_id=4)["text"]
    assert "我的订单" in say("如何退款")["text"]
    assert "先咨询" in say("查询订单和收听记录")["text"]


def test_structured_agent_construction(monkeypatch):
    from atguigu.agent.agent import create_ai_agent
    from atguigu.common.settings import get_settings

    monkeypatch.setattr(get_settings(), "enable_llm", True)
    monkeypatch.setattr(get_settings(), "llm_api_key", "local-dummy")
    assert create_ai_agent() is not None


CASES = {
    "refund_apply": [
        "我要退款",
        "申请全额退款",
        "帮我退钱",
        "申请部分退款",
        "我想退款",
    ],
    "ticket_create": ["转人工", "我要投诉", "创建工单", "买的课程播放不了", "提交工单"],
    "knowledge_query": ["如何退款", "下载规则", "会员权益", "版权说明", "离线收听"],
    "content_search": [
        "推荐几本书",
        "找几本高分小说",
        "搜索山谷",
        "有没有悬疑小说",
        "推荐播客",
    ],
    "playback_query": [
        "昨天听到哪一章",
        "查收听记录",
        "播放进度",
        "最近听了什么",
        "这本书我听到哪里了",
    ],
    "order_query": ["查订单", "订单查询", "订单付款了吗", "我的订单", "订单状态"],
    "membership_query": [
        "会员什么时候到期",
        "查会员",
        "VIP什么时候到期",
        "我的会员还剩几天",
        "会员状态",
    ],
}


@pytest.mark.parametrize(
    "intent,text",
    [
        (k, p + t)
        for k, v in CASES.items()
        for t in v
        for p in ("", "您好，", "麻烦帮忙，")
    ],
)
def test_intent(intent, text):
    assert classify(text, {}, None, {}) == intent


def test_confirmation_must_match_task(dialog):
    say, tools = dialog
    say("提交工单")
    say("账号问题")
    say("账号异常，无法登录")
    assert "失效" in say("确认退款")["text"]
    assert not tools.actions
    say("取消")
    say("订单 ORD1234 买错了，整单退款")
    assert "失效" in say("确认提交工单")["text"]
    assert not tools.actions
    assert "重复扣款" in say("修改退款原因改为重复扣款")["cards"][0]["data"]["summary"]
    say("确认退款")
    assert len(tools.actions) == 1


def test_configured_trigger_and_object_conflict(dialog):
    say, tools = dialog
    assert "订单号" in say("申请退费")["text"]
    assert (
        "多个订单号" in say("ORD1234", object_type="order", order_no="ORD3456")["text"]
    )
    assert "退款的原因" in say("ORD3456")["text"]
    assert "退款的原因" in say("我要退款")["text"]
    assert not tools.actions


def test_account_help_does_not_consume_ticket_description(dialog):
    say, _ = dialog
    assert "验证码" in say("无法登录")["text"]
    say("提交工单")
    say("账号问题")
    assert "无法登录" in say("无法登录")["cards"][0]["data"]["summary"]

def test_audiobook_request_does_not_mix_radio_drama(dialog):
    say, _ = dialog
    assert '雾港来客' in say('有没有评分比较高的悬疑有声小说？')['text']
