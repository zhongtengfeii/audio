import re

from .slot import ORDER
from .workflow import ENGINE


def classify(text, obj, task, model):
    hint = obj.get("intent_hint")
    if (
        task
        and task["id"] == "ticket_create"
        and task.get("step") == "ticket_type"
        and text
        in ("退款", "支付", "退款问题", "播放异常", "账号问题", "投诉", "版权投诉")
    ):
        return "ticket_create"
    if (
        task
        and task["id"] == "playback_query"
        and task.get("step") == "playback_filter"
        and ("《" in text or obj.get("album_id"))
    ):
        return "playback_query"
    if task and re.search("修改|更换|改成|改为|换成|输错", text) and not hint:
        return task["id"]
    if hint in ENGINE.flows or hint in (
        "content_detail",
        "ticket_query",
        "refund_query",
        "content_search",
    ):
        return hint
    trigger = ENGINE.triggers.get(text.strip("。！!?？"))
    if trigger:
        return trigger
    if obj.get("object_type") == "order" and not text:
        return (
            task["id"]
            if task and task["id"] in ("refund_apply", "ticket_create", "order_query")
            else "order_query"
        )
    if obj.get("object_type") == "album" and not text:
        return (
            "playback_query"
            if task and task["id"] == "playback_query"
            else "content_detail"
        )
    if re.search(
        "规则|政策|版权说明|离线|下载|缓存|如何退款|怎么退款|可以退款吗|退款条件|权益|会员有哪|会员有什么|多久到账|怎么投诉",
        text,
    ):
        return "knowledge_query"
    if not task and re.search(
        "无法登录|登录失败|忘记密码|账号问题|转载|转发|会员福利|会员能听|人工服务时间|如何投诉",
        text,
    ):
        return "knowledge_query"
    if re.search("工单.*(查|进度|状态|怎么样)|查.*工单|我的工单", text):
        return "ticket_query"
    if re.search("退款.*(进度|状态|怎么样|到哪)|查.*退款|我的退款", text):
        return "refund_query"
    if re.search("购买.*(播放不了|听不了)|买的.*(播放不了|听不了)", text):
        return "ticket_create"
    if re.search("工单|人工|投诉|反馈", text):
        return "ticket_create"
    if re.search("播放不了|听不了|无法播放|没声音|卡顿|播放异常", text):
        return (
            "ticket_create"
            if task and task["id"] == "ticket_create"
            else "knowledge_query"
        )
    intents = []
    if re.search("退款|退钱|退掉|退一下|申请退|退这单", text):
        intents.append("refund_apply")
    if re.search("听到|听过|收听|播放记录|听了|播放进度|听哪", text):
        intents.append("playback_query")
    if (
        re.search("会员|VIP", text, re.I)
        and not re.search("这本|《|免费听", text)
        and not obj.get("album_id")
    ):
        intents.append("membership_query")
    if re.search(
        "查.{0,6}订单|订单.{0,6}(状态|付|查|金额)|支付了|付款了吗|买了什么|我的订单|订单查询",
        text,
    ):
        intents.append("order_query")
    if len(intents) > 1:
        return "clarify"
    if intents:
        return intents[0]
    if re.search("推荐|高分|评分比较高|找几|有哪些书|搜索|有没有|找一", text):
        return "content_search"
    if re.search(
        "《|这本|多少[章节集]|主播是谁|免费听|这部|讲师|主持人|第[一二三四五1-5][本部个]",
        text,
    ) or obj.get("album_id"):
        return "content_detail"
    if (text in ("订单", "查订单") or ORDER.search(text)) and not task:
        return "order_query"
    if re.fullmatch(
        r"(你好|您好|嗨|谢谢|再见|哈喽|在吗|hello|hi)[！!？?。]*", text, re.I
    ):
        return "chitchat"
    if re.search("怎么|规则|指南|版权", text):
        return "knowledge_query"
    if model.get("intent") not in (None, "continue_task", "clarify"):
        return model["intent"]
    if (
        task
        and task.get("step") not in ("confirmation",)
        and not text.endswith(("？", "?"))
    ):
        return task["id"]
    return model.get("intent") or "clarify"
