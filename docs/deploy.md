# 部署规范 deploy v1.0

> 部署相关的唯一正本；`docs/core/development.md` §8 只保留原则性条目，细节以本文为准。
> 基线：**PostgreSQL 为主**、**GitHub Actions 门禁**、**服务器本机构建 + Docker Compose 部署**、**Caddy 反代**。MySQL 项目按变体章节替换。

---

## 1. 部署架构

```
GitHub (main)                服务器（单机）
   │ PR 门禁: Actions            ┌─────────────────────────────┐
   │  lint → test → build        │ Caddy (:80/:443, 自动 HTTPS) │
   │ squash merge 后             │   ├─ /api/*  → server:8000  │
   ▼                             │   └─ /*      → web:3000     │
 服务器 git pull                 │ compose: web / server       │
   → docker compose build       │          postgres / caddy   │
   → alembic upgrade head       └─────────────────────────────┘
   → docker compose up -d
```

- **镜像在服务器本机构建**，不推 registry：无外部凭据管理，`NODE_OPTIONS=--max-old-space-size=1024` 限内存。
- **Actions 只做门禁**（lint/test/build 验证），不承担部署；部署由服务器上的脚本执行。
- 任一门禁失败禁止合入 main；main 任何时刻可部署。

## 2. infra/ 目录约定

```
infra/
├── compose.yml            # 生产编排（本仓库主模板）
├── compose.dev.yml        # 本地开发编排（可选，覆盖卷与端口）
├── Caddyfile              # 反代与 HTTPS
└── workflows/deploy.yml   # GitHub Actions 门禁模板
```

## 3. compose.yml 模板

```yaml
services:
  web:
    build: { context: ../apps/web, args: { NODE_OPTIONS: "--max-old-space-size=1024" } }
    restart: unless-stopped
    environment:
      - NODE_ENV=production
    depends_on:
      server: { condition: service_healthy }
    networks: [internal]

  server:
    build: ../apps/server
    restart: unless-stopped
    env_file: ../apps/server/.env # 密钥只在此处，永不进仓库
    environment:
      - DATABASE_URL=postgresql+asyncpg://app:${POSTGRES_PASSWORD}@postgres:5432/app
    depends_on:
      postgres: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8000/api/health"]
      interval: 15s
      timeout: 5s
      retries: 5
    networks: [internal]

  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      - POSTGRES_USER=app
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
      - POSTGRES_DB=app
      - POSTGRES_INITDB_ARGS=--encoding=UTF8
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 10s
      timeout: 5s
      retries: 5
    networks: [internal]
    # 不映射宿主端口：只允许 compose 网络内访问

  caddy:
    image: caddy:2-alpine
    restart: unless-stopped
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
    networks: [internal]

volumes:
  pgdata:
  caddy_data:
  caddy_config:

networks:
  internal:
    driver: bridge
```

> 变体：需要 Redis/MQ 时按门槛清单确认后才加 service，同样不映射宿主端口。

## 4. Caddyfile 模板

```
example.com {
    encode gzip

    handle /api/* {
        reverse_proxy server:8000
    }

    handle {
        reverse_proxy web:3000
    }
}
```

- Caddy 自动申请/续期 HTTPS 证书，无需 certbot。
- 数据卷 `caddy_data` 必须持久化，否则证书反复申请会被限流。

## 5. GitHub Actions 门禁模板

```yaml
name: ci
on:
  pull_request:
    branches: [main]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: pnpm }
      - run: pnpm install --frozen-lockfile
      - run: pnpm lint:web
      - uses: astral-sh/setup-uv@v5
      - run: uv run ruff check . && uv run mypy app # 后端目录内
      - run: pnpm test:web

  test-server:
    runs-on: ubuntu-latest # ubuntu-latest 自带 Docker，testcontainers 可直接跑真 PG
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync
      - run: uv run pytest

  build:
    needs: [lint, test-server]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: pnpm }
      - run: pnpm install --frozen-lockfile && pnpm build:web
```

## 6. 服务器部署流程

部署脚本固定顺序（写成 `infra/deploy.sh`，禁止手动逐步执行）：

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /srv/app

git pull --ff-only origin main

# 1. 迁移先于新容器启动；失败即终止回滚
docker compose run --rm server uv run alembic upgrade head

# 2. 构建与旧容器停机错峰；与 Playwright 跑批错峰由 cron 保证
docker compose build --pull web server

# 3. 滚动替换
docker compose up -d --wait

# 4. 探活
curl -fsS https://example.com/api/health || { docker compose rollback 2>/dev/null || docker compose up -d; exit 1; }

# 5. 清理悬空镜像
docker image prune -f
```

- **迁移纪律**：alembic 迁移 autogenerate 后必须人工审查再提交；迁移必须**可前滚**，禁止在迁移里做不可逆的数据变换（先加列迁移数据再删列）。
- **回滚**：按 tag 回退 `git checkout <tag> && 上述流程重跑`；数据回滚依赖第 8 节的备份恢复，禁止依赖"反向迁移"。

## 7. 环境变量与密钥

- `.env` gitignore + `.env.example` 提交；服务器 `.env` 权限 600。
- 后端用 pydantic-settings 校验，缺启动必需变量时**启动即失败**，不允许静默默认值。
- 密钥只存在于：服务器 `.env`、GitHub（仅仓库级 Secrets，用于需推送场景）。永不进仓库、永不进日志。

## 8. 数据库备份与恢复

**PG（主）**：cron 每日 03:00 逻辑备份：

```bash
# crontab -e（服务器）
0 3 * * * docker compose -f /srv/app/infra/compose.yml exec -T postgres \
  pg_dump -U app -Fc app > /srv/backups/app-$(date +\%F).dump
0 4 * * * find /srv/backups -name 'app-*.dump' -mtime +14 -delete && \
  rsync -az /srv/backups/ backup-host:/srv/backups/app/
```

- 本地保留 **14 天** + 每日同步异机/对象存储。
- 恢复：`pg_restore -U app -d app --clean --if-exists app-YYYY-MM-DD.dump`。
- **没演练过的备份等于没有备份**：每季度做一次恢复演练，结果记入 `docs/decides/`。

**MySQL（变体）**：`mysqldump --single-transaction --default-character-set=utf8mb4`，其余策略一致。

## 9. 日志与可观测

- loguru：文件轮转（500 MB/文件，保留 30 天），格式含 `request_id`（中间件生成、响应头返回）。
- 500 详情只进日志，响应固定"服务器内部错误"。
- 容器 stdout 同样保留（`docker compose logs`），文件日志为主、stdout 为辅。

## 10. 版本与发布

- 部署以 **semver tag** 为单位（v0.x 阶段），`git describe` 注入构建信息。
- 每个 tag 对应一条手写 CHANGELOG 记录（feat/fix 分列）。
- 回滚 = 回退到上一个 tag 重跑部署脚本。

---

## 变更记录

| 版本 | 日期       | 说明                                                                    |
| ---- | ---------- | ----------------------------------------------------------------------- |
| v1.0 | 2026-11-20 | 初版：PG 基线、Actions 门禁、服务器本机构建、Caddy 反代、备份与回滚约定 |
