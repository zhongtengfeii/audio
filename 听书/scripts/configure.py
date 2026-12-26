"""Create only the demo Compose configuration. Never touch service-local secrets."""

from pathlib import Path
from secrets import token_urlsafe

path = Path(__file__).resolve().parents[1] / ".env"
if path.exists():
    print("已存在 .env，未修改。")
else:
    with path.open("x", encoding="utf8") as out:
        for name in [
            "JWT_SECRET",
            "INTERNAL_SERVICE_TOKEN",
            "PG_PASSWORD",
            "MYSQL_ROOT_PASSWORD",
            "DB_PASSWORD",
        ]:
            print(f"{name}={token_urlsafe(36)}", file=out)
        print(
            "DEBUG_CHAT=true\nENABLE_LLM=false\nLLM_API_KEY=\nLLM_FALLBACK_API_KEY=\nEMBEDDING_MODEL=\nTICKET_ETA=",
            file=out,
        )
    print("已生成演示配置。")
