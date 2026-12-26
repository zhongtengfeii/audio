from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


class WorkflowEngine:
    def __init__(self, directory=ROOT / "configs/workflows"):
        self.flows = {
            p.stem: yaml.safe_load(p.read_text("utf8"))
            for p in sorted(directory.glob("*.yaml"))
        }
        self.triggers = {}
        for name, f in self.flows.items():
            for trigger in f.get("triggers", []):
                if (
                    not isinstance(trigger, str)
                    or not trigger
                    or trigger in self.triggers
                ):
                    raise ValueError(f"无效或重复的工作流触发词: {trigger}")
                self.triggers[trigger] = name
            if f["action"] not in {
                "refund",
                "ticket",
                "playback",
                "order",
            } or not isinstance(f["slots"], dict):
                raise ValueError("无效工作流")
            fields = {
                "order": {"order_no"},
                "playback": {"playback_filter"},
                "refund": {"order_no", "refund_type", "refund_reason"},
                "ticket": {"ticket_type", "order_no", "description"},
            }
            if set(f["slots"]) != fields[f["action"]]:
                raise ValueError(f"{name} 的槽位与业务动作不匹配")

    def missing(self, task):
        for key, prompt in self.flows[task["id"]]["slots"].items():
            if not task["slots"].get(key):
                task.update(step=key, status="collecting")
                return prompt
        return None


ENGINE = WorkflowEngine()
