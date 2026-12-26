FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --python /usr/local/bin/python
COPY atguigu ./atguigu
COPY migrations ./migrations
COPY alembic.ini ./
COPY knowledge ./knowledge
COPY configs ./configs
CMD ["sh","-c","alembic upgrade head && exec python -m atguigu.main"]
