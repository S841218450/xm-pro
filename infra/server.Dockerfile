# xm-pro server 镜像：B0 单阶段（B3 agent-worker 需追加 Node/uv 层）
FROM python:3.12-slim

WORKDIR /app

# uv 安装依赖（锁文件存在时用 --frozen；仅复制清单层缓存）
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# 运行时用 venv 里的 Python，非 root
ENV PATH="/app/.venv/bin:$PATH" \
    MALLOC_ARENA_MAX=2
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
