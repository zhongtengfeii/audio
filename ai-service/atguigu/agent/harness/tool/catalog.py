from ..rule.skill import SKILLS
from .definitions import READ_PATHS, WRITE_PATHS


class ToolCatalog:
    def path(self, name, params, write=False):
        template = (WRITE_PATHS if write else READ_PATHS)[name]
        if not write and not any(name in tools for tools in SKILLS.values()):
            raise ValueError("未注册工具")
        for field in ("albumId", "ticketId", "orderId"):
            if "{" + field + "}" in template:
                template = template.replace(
                    "{" + field + "}", str(int(params.pop(field)))
                )
        return template


TOOL_CATALOG = ToolCatalog()
