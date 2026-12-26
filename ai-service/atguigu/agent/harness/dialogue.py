"""One turn in, one serializable state out. No DB sessions or model objects in tasks."""

import re
from decimal import Decimal
from uuid import uuid4

from atguigu.common.settings import get_settings

from .intent import classify
from .knowledge import retrieve
from .slot import ORDER, extract
from .tool.executor import BusinessError
from .validator.jev import check_input
from .validator.validator import Validator
from .workflow import ENGINE

STATUS = {
    "created": "待支付",
    "paid": "已支付",
    "paying": "支付中",
    "refunding": "退款中",
    "refunded": "已退款",
    "cancelled": "已取消",
    "requested": "已提交",
    "submitted": "已提交",
    "success": "已成功",
    "approved": "已通过",
    "rejected": "未通过",
    "failed": "失败",
    "closed": "已关闭",
    "processing": "处理中",
}
KINDS = {
    "audiobook": "有声书",
    "radio": "广播剧",
    "course": "知识课程",
    "podcast": "播客",
    "program": "节目",
}
ISSUES = {
    "content_issue": "播放异常",
    "account_issue": "账号问题",
    "payment_issue": "退款与支付",
    "copyright_complaint": "版权投诉",
    "usage_feedback": "使用反馈",
    "other": "一般投诉",
}


class DialogueManager:
    def __init__(self, state, tools, chunks):
        self.state = state
        self.tools = tools
        self.chunks = chunks
        self.stack = state.setdefault("task_stack", [])
        self.context = state.setdefault("global_context", {})
        self.task = state.get("current_task")

    def reply(self, text, *cards, finish=False, operation=None):
        if finish:
            self.task = self.stack.pop() if self.stack else None
            if self.task:
                flow = ENGINE.flows.get(self.task["id"], {"slots": {}})
                if self.task.get("status") == "confirming":
                    text += "\n回到刚才的申请，请核对后再确认。"
                    cards = (*cards, self.task["card"])
                else:
                    text += "\n继续刚才的任务：" + flow["slots"].get(
                        self.task.get("step"), "请补充信息。"
                    )
        self.state["current_task"] = self.task
        return {
            "reply_type": "ANSWER",
            "text": text,
            "cards": list(cards),
            "state": self.state,
            "operation": operation,
        }

    async def turn(self, obj, model):
        text = obj.get("text", "").strip()
        control = check_input(obj)
        if control or obj.get("action"):
            self.state["current_intent"] = control or "confirm"
        if obj.get("action") or control == "confirm":
            if not Validator.can_submit(self.task, obj, control):
                return self.reply("没有匹配的待确认申请，或该确认已失效。")
            task = self.task
            result = await self.tools.submit(task)
            refund = ENGINE.flows[task["id"]]["action"] == "refund"
            data = result["refund"] if refund else result
            name = "退款申请" if refund else "工单"
            code = data["refundNo" if refund else "ticketNo"]
            eta = get_settings().ticket_eta
            return self.reply(
                f"{name}已提交，编号 {code}。"
                + (
                    "请在「我的退款」查看审核进度。"
                    if refund
                    else (
                        "预计处理时间：" + eta if eta else "请在「我的工单」跟进进度。"
                    )
                ),
                {"type": "refund" if refund else "ticket", "data": data},
                finish=True,
                operation={"id": task["confirmation_id"], "number": code},
            )
        if control == "cancel":
            return self.reply(
                "已取消当前任务，未提交申请。"
                if self.task
                else "当前没有待取消的任务。",
                finish=True,
            )
        if control == "resume":
            if self.stack:
                return self.reply("已结束当前咨询。", finish=True)
            if self.task and self.task.get("card"):
                return self.reply("请核对以下内容。", self.task["card"])
            return self.reply(
                (
                    ENGINE.missing(self.task)
                    if self.task and self.task["id"] in ENGINE.flows
                    else None
                )
                or "请说明要继续办理的事项。"
            )
        intent = classify(text, obj, self.task, model)
        if intent == "continue_task":
            intent = self.task["id"] if self.task else "clarify"
        if self.task and intent in ENGINE.flows and self.task["id"] in ENGINE.flows:
            current = ENGINE.flows[self.task["id"]]
            if (
                current["action"] == ENGINE.flows[intent]["action"]
                and not obj.get("intent_hint")
                and text not in ENGINE.triggers
            ):
                intent = self.task["id"]
        self.state["current_intent"] = intent
        if intent == "clarify":
            return self.reply(
                model.get("clarification")
                or "您想先咨询书籍、查看收听记录、查询订单，还是办理售后？"
            )
        if intent == "chitchat":
            return self.reply(
                (model.get("greeting") or "您好，我是悦听助手。")
                + "我可以帮您找书、查询收听进度、会员或订单，也可以办理售后。"
            )
        numbers = {n.upper() for n in ORDER.findall(text)}
        if obj.get("order_no"):
            numbers.add(obj["order_no"].upper())
        if len(numbers) > 1:
            return self.reply("发现多个订单号，请一次选择一个订单。")
        info = extract(text, obj, model)
        if (
            intent == "refund_apply"
            and "order_no" not in info
            and not self.task
            and self.context.get("order_no")
            and re.search("这笔|刚才|这单|这个订单", text)
        ):
            info["order_no"] = self.context["order_no"]
        if intent in ("content_detail", "playback_query"):
            index = re.search("第([一二三四五1-5])(?:本|部|个)", text)
            if index:
                i = (
                    "一二三四五".find(index[1])
                    if not index[1].isdigit()
                    else int(index[1]) - 1
                )
                if i < len(self.context.get("recommendations", [])):
                    info["album_id"] = self.context["recommendations"][i]
        if not self.task or self.task["id"] != intent:
            if len(self.stack) >= 8:
                return self.reply("已有多项未完成任务，请先完成或取消当前任务。")
            if self.task and self.task["id"] in ENGINE.flows:
                self.stack.append(self.task)
            self.task = {"id": intent, "slots": {}, "status": "collecting"}
        try:
            if intent not in ENGINE.flows:
                return await self.consult(intent, text, info, obj, model)
            return await self.workflow(text, info, obj)
        except BusinessError as exc:
            return self.reply(str(exc), finish=intent not in ENGINE.flows)

    async def album(self, slots):
        if slots.get("album_name") and not slots.get("album_id"):
            data = await self.tools.read(
                "search_albums", keyword=slots["album_name"], pageSize=5
            )
            items = data["list"]
            exact = [a for a in items if a["albumTitle"] == slots["album_name"]]
            if len(exact) == 1:
                items = exact
            if not items:
                raise BusinessError("没有找到这本专辑，请核对书名。")
            if len(items) > 1:
                return self.reply(
                    "找到多个版本，请选择对应专辑。", {"type": "albums", "data": items}
                )
            slots["album_id"] = items[0]["albumId"]
        if slots.get("album_id"):
            self.context["album_id"] = slots["album_id"]
        return None

    async def consult(self, intent, text, info, obj, model):
        read = self.tools.read
        if intent == "knowledge_query":
            answer, source = await retrieve(text, self.chunks)
            self.tools.steps.append({"node": "knowledge", "source": source})
            return self.reply(answer, finish=True)
        if intent == "membership_query":
            member = (await read("get_membership")).get("member") or {}
            self.context["membership"] = member
            msg = (
                f"您的 {member.get('memberLevel', '').upper()} 会员有效期至 {member.get('validTo')}。"
                if member.get("memberStatus") == "active"
                else "您目前没有生效中的会员。"
            )
            return self.reply(msg, {"type": "membership", "data": member}, finish=True)
        if intent in ("ticket_query", "refund_query"):
            ticket = intent == "ticket_query"
            key = "ticket" if ticket else "refund"
            if ticket and obj.get("ticket_id"):
                rows = [(await read("get_ticket", ticketId=obj["ticket_id"]))["ticket"]]
            else:
                rows = (
                    await read(
                        "list_tickets" if ticket else "list_refunds",
                        pageSize=10,
                        refundId=obj.get("refund_id"),
                    )
                )["list"]
            if obj.get("refund_id"):
                rows = [r for r in rows if r["refundId"] == obj["refund_id"]]
            if not rows:
                return self.reply("没有找到相关记录。", finish=True)
            data = rows[0]
            status = data[key + "Status"]
            return self.reply(
                f"编号 {data[key + 'No']}，状态：{STATUS.get(status, status)}。",
                {"type": key, "data": data},
                finish=True,
            )
        if intent == "content_search":
            kind = next((k for k, v in KINDS.items() if v in text), None)
            if not kind and "小说" in text:
                kind = "audiobook"
            elif not kind and "课程" in text:
                kind = "course"
            keyword = (
                next(
                    (
                        k
                        for k in (
                            "悬疑",
                            "科幻",
                            "古风",
                            "摄影",
                            "旅行",
                            "成长",
                            "儿童",
                        )
                        if k in text
                    ),
                    None,
                )
                or info.get("album_name")
                or model.get("keyword")
            )
            if not keyword and re.match("搜索|找一本", text):
                keyword = re.sub("^(搜索|找一本)", "", text).strip()
            rows = (
                await read(
                    "recommend_albums",
                    keyword=keyword,
                    albumType=kind,
                    sortBy="rating",
                    pageSize=5,
                )
            )["list"]
            if not rows:
                return self.reply(
                    "没有找到匹配的专辑，可以换个关键词试试。", finish=True
                )
            self.context["recommendations"] = [a["albumId"] for a in rows]
            return self.reply(
                "按评分为您找到以下专辑：\n"
                + "\n".join(
                    f"《{a['albumTitle']}》 · {a['ratingScore']} 分 · {(a.get('primaryAuthor') or {}).get('authorName', '')} / {(a.get('primaryNarrator') or {}).get('narratorName', '')}\n{(a.get('summary') or '')[:80]}"
                    for a in rows
                ),
                {"type": "albums", "data": rows},
                finish=True,
            )
        if not info.get("album_name") and not info.get("album_id"):
            info["album_id"] = self.context.get("album_id")
        choice = await self.album(info)
        if choice:
            return choice
        if not info.get("album_id"):
            return self.reply("请发送书籍卡片，或告诉我《书名》。", finish=True)
        result = await read("get_album_detail", albumId=info["album_id"])
        a = result["album"]
        kind = a["albumType"]
        host = "、".join(x["narratorName"] for x in result["narrators"])
        author = "、".join(x["authorName"] for x in result["authors"])
        label = {"radio": "配音", "podcast": "主持人", "course": "讲师"}.get(
            kind, "主播"
        )
        pricing = {
            "free": "免费收听",
            "vip_free": "会员免费",
            "album_paid": "整本付费",
            "track_paid": "按章节付费",
        }.get((result.get("priceRule") or {}).get("priceType"), "请查看章节权限")
        msg = f"《{a['albumTitle']}》共 {a['trackCount']} 集，{a['totalDurationSeconds'] // 60} 分钟，评分 {a['ratingScore']}。{pricing}。\n作者：{author or '暂无'} · {label}：{host or '暂无'}。更新于 {a.get('updatedAt', '')}。\n{a.get('summary') or ''}"
        return self.reply(msg, {"type": "album", "data": a}, finish=True)

    async def workflow(self, text, info, obj):
        task = self.task
        slots = task["slots"]
        step = task.get("step")
        action = ENGINE.flows[task["id"]]["action"]
        read = self.tools.read
        if (
            "订单" in text
            and re.search("输错|修改|更换|换订单", text)
            and not info.get("order_no")
            and action in ("order", "refund", "ticket")
        ):
            for k in ("order_no", "order_id", "selected"):
                slots.pop(k, None)
            for k in ("body", "card", "confirmation_id"):
                task.pop(k, None)
            task.update(step="order_no", status="collecting")
            return self.reply("请提供新的订单号。")
        if task.get("status") == "confirming":
            if (
                not re.search("修改|更换|改成|改为|换成|输错", text)
                and info.get("order_no") != slots.get("order_no")
                and info.get("order_no")
            ):
                return self.reply(
                    "新订单与当前申请不一致。要切换请回复「更换订单」并附上订单号。"
                )
            if not re.search("修改|更换|改成|改为|换成|输错", text) and not info:
                return self.reply("请确认、修改或取消当前申请。", task["card"])
            for k in ("card", "confirmation_id", "body"):
                task.pop(k, None)
            if "原因" in text or "修改" == text:
                slots.pop(
                    "refund_reason" if action == "refund" else "description", None
                )
            if "订单" in text:
                slots.pop("order_no", None)
                slots.pop("order_id", None)
            if "类型" in text:
                slots.pop("refund_type" if action == "refund" else "ticket_type", None)
            if "描述" in text:
                slots.pop("description", None)
            task["status"] = "collecting"
        if action == "playback":
            if info.get("album_name"):
                slots.pop("album_id", None)
            slots.update(
                {
                    k: v
                    for k, v in info.items()
                    if k in ("range", "album_id", "album_name")
                }
            )
            if step == "playback_filter" and not info and "最近" not in text:
                slots["album_name"] = text
            if "这本" in text and self.context.get("album_id"):
                slots["album_id"] = self.context["album_id"]
            choice = await self.album(slots)
            if choice:
                return choice
            if (
                slots.get("range")
                or slots.get("album_id")
                or re.search("最近|刚才|上次|最新", text)
            ):
                slots["playback_filter"] = True
        else:
            if (
                action == "refund"
                and not slots.get("order_no")
                and self.context.get("order_no")
                and "order_no" not in info
                and text in ("我要退款", "申请退款")
            ):
                return self.reply(
                    "要对刚才那笔订单申请退款吗？回复「退这单」，或发送其他订单号。"
                )
            if action == "refund" and text == "退这单" and self.context.get("order_no"):
                info["order_no"] = self.context["order_no"]
            if info.get("order_no") and info["order_no"] != slots.get("order_no"):
                if slots.get("order_no") and not re.search(
                    "更换|修改|换成|改为|换订单", text
                ):
                    return self.reply(
                        "订单与前文不一致，请回复「更换订单」并附上新订单号。"
                    )
                rows = (await read("list_orders", orderNo=info["order_no"]))["list"]
                if not rows:
                    return self.reply("没有找到该订单，请核对订单号或从「订单」选择。")
                slots.update(order_no=rows[0]["orderNo"], order_id=rows[0]["orderId"])
                self.context["order_no"] = slots["order_no"]
                slots.pop("selected", None)
            if action == "refund":
                if slots.get("order_id") and info.get("order_no"):
                    try:
                        preview = await read(
                            "get_refundable_items", orderId=slots["order_id"]
                        )
                    except BusinessError as exc:
                        return self.reply(str(exc), finish=True)
                    if not preview["items"]:
                        return self.reply("该订单已无可退款明细。", finish=True)
                for k in ("refund_reason", "refund_type"):
                    if info.get(k):
                        slots[k] = info[k]
                if (
                    step == "refund_reason"
                    and not any(
                        k in info for k in ("order_no", "refund_type", "refund_reason")
                    )
                    and text
                    and text not in ("申请退款", "我要退款", "退款", "修改")
                ):
                    slots["refund_reason"] = text
                if step == "selected" and text.isdigit():
                    slots["selected"] = int(text)
            elif action == "ticket":
                if info.get("ticket_type"):
                    slots["ticket_type"] = info["ticket_type"]
                if (
                    slots.get("ticket_type") == "account_issue"
                    or "无订单" in text
                    or "没有订单" in text
                ):
                    slots.setdefault("order_no", "无订单")
                if info.get("description"):
                    slots["description"] = info["description"]
                if (
                    (
                        step == "description"
                        or re.search(
                            "播放不了|听不了|无法播放|卡顿|出现|报错|一直", text
                        )
                    )
                    and len(text) > 2
                    and not info.get("order_no")
                ):
                    slots["description"] = text
                if info.get("album_id"):
                    slots["album_id"] = info["album_id"]
                    if obj.get("track_id") and slots.get("description"):
                        slots["description"] += (
                            f"（章节 #{obj['track_id']}，播放位置 {obj.get('position_seconds', 0)} 秒）"
                        )
        prompt = ENGINE.missing(task)
        if prompt:
            return self.reply(prompt)
        if action == "order":
            result = await read("get_order", orderId=slots["order_id"])
            o = result["order"]
            status = o["orderStatus"]
            o["firstItemName"] = "、".join(i["itemName"] for i in result["items"])
            return self.reply(
                f"订单 {o['orderNo']} · {o['firstItemName']}，{STATUS.get(status, status)}，金额 ¥{o['payableAmount']}。"
                + (f"支付时间：{o['paidAt']}。" if o["paidAt"] else "")
                + (
                    "退款申请正在处理中，可前往「我的退款」查看。"
                    if o.get("hasPendingRefund")
                    else ""
                ),
                {"type": "order", "data": o},
                finish=True,
            )
        if action == "playback":
            rows = (
                await read(
                    "get_playback_history"
                    if slots.get("range")
                    else "get_listening_progress",
                    albumId=slots.get("album_id"),
                    pageSize=1,
                    **slots.get("range", {}),
                )
            )["list"]
            if not rows:
                return self.reply("没有找到该范围的收听记录。", finish=True)
            row = rows[0]
            self.context["album_id"] = row["albumId"]
            m, s = divmod(row["positionSeconds"], 60)
            return self.reply(
                f"{row['lastPlayedAt']}，您听到《{row['albumTitle']}》的「{row['trackTitle']}」，进度 {m} 分 {s} 秒。",
                {"type": "playback", "data": row},
                finish=True,
            )
        if action == "refund":
            preview = await read("get_refundable_items", orderId=slots["order_id"])
            items = preview["items"]
            if not items:
                return self.reply("暂无可退明细。", finish=True)
            if slots["refund_type"] == "selected_items" and len(items) > 1:
                idx = slots.get("selected", 0)
                if not 1 <= idx <= len(items):
                    task["step"] = "selected"
                    return self.reply(
                        "请回复要退的明细序号：\n"
                        + "\n".join(
                            f"{i}. {item['itemName']} ¥{item['refundAmount']}"
                            for i, item in enumerate(items, 1)
                        )
                    )
                items = [items[idx - 1]]
            body = {
                "paymentId": preview["paymentId"],
                "refundReason": slots["refund_reason"],
                "items": [
                    {k: v for k, v in i.items() if k != "itemName"} for i in items
                ],
            }
            amount = sum(Decimal(str(i["refundAmount"])) for i in items)
            summary = (
                f"{slots['order_no']} · {'整单' if slots['refund_type'] == 'full' else '按明细'}退款 ¥{amount:.2f}\n"
                + "、".join(i["itemName"] for i in items)
                + "\n原因："
                + slots["refund_reason"]
            )
        else:
            related = (
                "content_order"
                if slots.get("order_id")
                else "album"
                if slots.get("album_id")
                else "none"
            )
            body = {
                "ticketType": slots["ticket_type"],
                "ticketTitle": ISSUES[slots["ticket_type"]],
                "ticketContent": slots["description"],
                "relatedType": related,
                "relatedId": slots.get("order_id") or slots.get("album_id"),
            }
            summary = (
                f"{body['ticketTitle']} · {slots['order_no']}\n{body['ticketContent']}"
            )
        cid = uuid4().hex
        card = {
            "type": action + "_confirm",
            "data": {"confirmation_id": cid, "summary": summary},
        }
        task.update(
            step="confirmation",
            status="confirming",
            confirmation_id=cid,
            body=body,
            card=card,
        )
        return self.reply("请核对以下信息，确认后才会提交。", card)
