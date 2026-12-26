import re


def check_input(content):
    text = content.get("text", "").strip()
    if re.fullmatch(
        r"(取消|算了|取消当前任务|不退了|取消退款|不用了|取消提交)[。！]?", text
    ):
        return "cancel"
    if re.fullmatch(r"(继续|恢复|继续刚才的操作|恢复任务)", text):
        return "resume"
    if re.fullmatch(
        r"(确认|确定|确认退款|确认提交|确认提交工单|确认申请|确认工单)[。！]?", text
    ):
        return "confirm"
    return None
