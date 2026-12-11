# orchard api / worker 共享镜像
# 采集解析经 Node 桥调用 packages/extractor（决策 §11），镜像内必须有 Node ≥ 20。
FROM node:22-bookworm-slim AS node

FROM python:3.12-slim

WORKDIR /app

# uv 安装依赖（锁文件存在时用 --frozen；仅复制清单层缓存）
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN apt-get update \
    && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

COPY orchard/apps/api/pyproject.toml orchard/apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY orchard/apps/api/app ./app
COPY orchard/apps/api/migrations ./migrations
COPY orchard/apps/api/alembic.ini ./
# 解析器源码随镜像：NodeParser 从 /app 向上找到 packages/extractor/run_parser.mjs
COPY packages/extractor ./packages/extractor

# 运行时用 venv 里的 Python，非 root
ENV PATH="/app/.venv/bin:$PATH" \
    MALLOC_ARENA_MAX=2
RUN useradd -r -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
