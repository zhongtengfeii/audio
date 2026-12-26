import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ORDER = re.compile(r"(?<![A-Z0-9])(?:ORD|CO|OD|ORDER)[A-Z0-9_-]*\d[A-Z0-9_-]*", re.I)
TYPES = {
    "播放": "content_issue",
    "卡顿": "content_issue",
    "听不了": "content_issue",
    "版权": "copyright_complaint",
    "退款": "payment_issue",
    "支付": "payment_issue",
    "账号": "account_issue",
    "登录": "account_issue",
    "投诉": "other",
    "反馈": "usage_feedback",
}


def dates(text):
    now = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    explicit = re.findall(r"\d{4}-\d{2}-\d{2}", text)
    if explicit:
        return {"start": explicit[0], "end": explicit[-1]}
    for word, d1, d2 in [
        ("昨天", 1, 1),
        ("昨日", 1, 1),
        ("今天", 0, 0),
        ("前天", 2, 2),
        ("上周", now.weekday() + 7, now.weekday() + 1),
        ("最近七天", 6, 0),
        ("最近7天", 6, 0),
        ("上星期", now.weekday() + 7, now.weekday() + 1),
    ]:
        if word in text:
            return {
                "start": str(now - timedelta(days=d1)),
                "end": str(now - timedelta(days=d2)),
            }
    return None


def extract(text, obj, model):
    out = {}
    order = ORDER.search(text)
    title = re.search("《([^》]+)》", text)
    if obj.get("order_no") or order:
        out["order_no"] = obj.get("order_no") or order[0].upper()
    if obj.get("album_id"):
        out["album_id"] = int(obj["album_id"])
    if title:
        out["album_name"] = title[1]
    elif model.get("album_name") and model["album_name"] in text:
        out["album_name"] = model["album_name"]
    elif (
        match := re.search(
            r"^(?:帮我查一下|我想知道|请问)?([\u4e00-\u9fff]{2,18}?)(?:我听到|有多少集|有多少章|更新到|一共有多少)",
            text,
        )
    ) and match[1] not in ("这本书", "这本", "昨天", "最近"):
        out["album_name"] = match[1]
    for word, kind in TYPES.items():
        if word in text:
            out["ticket_type"] = kind
            break
    if re.search("全额|整单|全部退", text):
        out["refund_type"] = "full"
    elif re.search("明细|部分退", text):
        out["refund_type"] = "selected_items"
    cause = re.search(
        "(?:原因(?:改为|改成|是)?|因为)[：: ]?([^，,。]+)|(?:买错了?|购买错误|重复购买|误购|不想听了|内容不符|重复扣款)",
        text,
    )
    if cause:
        out["refund_reason"] = cause[1] or cause[0]
    for key, source in [("refund_reason", "reason"), ("description", "description")]:
        if model.get(source) and model[source] in text:
            out[key] = model[source]
    if dates(text):
        out["range"] = dates(text)
    return out
