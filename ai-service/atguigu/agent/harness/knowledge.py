"""FAQ first; BM25 over Chinese character pairs, plus optional embedding reranking."""

import asyncio
import math
import re
from collections import Counter
from functools import lru_cache

import yaml

from atguigu.common.settings import get_settings

from .workflow import ROOT

FAQ = yaml.safe_load((ROOT / "knowledge/faq.yaml").read_text("utf8"))


def grams(s):
    s = re.sub(r"\W", "", s.lower())
    return Counter(s[i : i + 2] for i in range(len(s) - 1))


@lru_cache(maxsize=256)
def vector(model, text):
    from openai import OpenAI

    s = get_settings()
    client = OpenAI(
        api_key=s.llm_fallback_api_key,
        base_url=s.llm_fallback_base_url,
        timeout=4,
        max_retries=0,
    )
    return client.embeddings.create(input=text, model=model).data[0].embedding


async def retrieve(query, chunks):
    for row in FAQ:
        if any(word in query for word in row["keywords"]):
            return row["answer"], row["title"]
    docs = [(v["answer"], v["title"]) for v in FAQ] + [
        (c.content[:600], c.file_name) for c in chunks
    ]
    counts = [grams(a + b) for a, b in docs]
    terms = grams(query)
    n = len(docs)
    avg = sum(map(Counter.total, counts)) / n or 1
    df = Counter(k for d in counts for k in d)
    scores = [
        sum(
            math.log(1 + (n - df[k] + 0.5) / (df[k] + 0.5))
            * d[k]
            * 2.2
            / (d[k] + 1.2 * (0.25 + 0.75 * d.total() / avg))
            for k in terms
        )
        for d in counts
    ]
    model = get_settings().embedding_model
    if model and get_settings().enable_llm:
        try:
            top = sorted(range(n), key=lambda i: -scores[i])[:4]
            q, *emb = await asyncio.gather(
                *(
                    asyncio.to_thread(vector, model, t)
                    for t in [query] + [docs[i][0] for i in top]
                )
            )
            for i, v in zip(top, emb):
                sim = sum(a * b for a, b in zip(q, v)) / (
                    math.hypot(*q) * math.hypot(*v) or 1
                )
                scores[i] += max(0, sim - 0.55) * 6
        except Exception:
            pass  # keep lexical ranking when remote embedding is unavailable
    idx = max(range(n), key=scores.__getitem__)
    return (
        docs[idx]
        if scores[idx] > 2
        else ("没有找到可靠的规则说明。请补充具体问题，或回复「提交工单」。", "")
    )
