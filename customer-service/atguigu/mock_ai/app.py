from typing import Any

import uvicorn
from fastapi import FastAPI

app = FastAPI(title="Mock AI Service (v2.0)")


@app.post("/internal/v1/agent/runs")
async def start_run(request: dict[str, Any]) -> dict[str, Any]:
    return {
        "reply_type": "ANSWER",
        "text": "模拟回复：请提供书名或订单号。",
        "cards": [],
        "state": request.get("state", {}),
    }


if __name__ == "__main__":
    uvicorn.run("atguigu.mock_ai.app:app", host="0.0.0.0", port=8002)
