from ..rule.action import WRITES


def can_submit(task, content, action):
    if not task or task.get("status") != "confirming" or task["id"] not in WRITES:
        return False
    if action == "confirm" and not content.get("action"):
        text = content.get("text", "")
        if "退款" in text:
            return WRITES[task["id"]] == "create_refund"
        if "工单" in text:
            return WRITES[task["id"]] == "create_ticket"
        return True
    return content.get("confirmation_id") == task["confirmation_id"] and content.get(
        "action"
    ) == WRITES[task["id"]].replace("create_", "confirm_")
