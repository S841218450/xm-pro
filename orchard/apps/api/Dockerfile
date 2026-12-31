# orchard api / worker 共享镜像
# 口径依据：orchard/docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md
# 构建上下文必须是仓库根（镜像要同时带上 orchard/apps/api 与 packages/extractor）：
#   docker build -f orchard/apps/api/Dockerfile -t orchard-api:local .

# 采集解析经 Node 桥调用 packages/extractor/run_parser.mjs，镜像内必须有 Node ≥ 20
FROM node:22-bookworm-slim AS node

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MALLOC_ARENA_MAX=2 \
    PATH="/app/.venv/bin:$PATH"

# uv（按锁文件装依赖）+ Node 二进制 + Node 运行所需的 libstdc++6
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN apt-get update \
    && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

# 依赖层：只复制清单，代码变更不触发重装（锁文件必须与 pyproject 同步）
# uv 缓存用完即清，避免几十 MB 缓存留在镜像层里（镜像只占磁盘，常驻内存由 mem_limit 控制）
COPY orchard/apps/api/pyproject.toml orchard/apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --extra browser \
    && uv cache clean

# browser-worker 用：Chromium + 系统依赖装进镜像（PLAYWRIGHT_BROWSERS_PATH 对所有用户可读）
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN .venv/bin/playwright install --with-deps chromium \
    && chmod -R a+rX /ms-playwright

# 应用层：代码 + 迁移 + 解析器（NodeParser 从 /app 向上找到 packages/extractor/run_parser.mjs）
COPY orchard/apps/api/app ./app
COPY orchard/apps/api/migrations ./migrations
COPY orchard/apps/api/alembic.ini ./
COPY packages/extractor ./packages/extractor
# 部署前自检（deploy.sh 用 compose run 调用，见 scripts/start_preflight.py）
COPY orchard/apps/api/scripts/start_preflight.py ./scripts/start_preflight.py

# 运行时可写目录（日志与文件资产，compose 挂命名卷覆盖）；非 root 运行
RUN useradd -r -u 10001 appuser \
    && mkdir -p /app/logs /app/data \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
