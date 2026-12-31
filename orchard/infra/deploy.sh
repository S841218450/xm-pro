#!/usr/bin/env bash
# orchard 后端部署脚本（在服务器仓库里执行）
# 流程：可选拉代码 → 构建镜像 → 部署前自检 → alembic 迁移 → 起服务 → 就绪探针
# 依据：orchard/docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md
#
# 用法：
#   bash orchard/infra/deploy.sh                  # 构建 → 自检 → 迁移 → 起 api + worker + browser
#   bash orchard/infra/deploy.sh --pull           # 先 git pull --ff-only 再部署
#   bash orchard/infra/deploy.sh --service worker # 只重建/重启 worker，不动 api
#   bash orchard/infra/deploy.sh --service browser-worker # 只重建/重启浏览器 worker
#   bash orchard/infra/deploy.sh --skip-migrate   # 本次不改模型时跳过迁移
#   bash orchard/infra/deploy.sh --skip-preflight # 跳过部署前自检（不推荐）
#
# 前置：Docker + compose 插件已装；1panel-network 已存在；
#       orchard/apps/api/deploy/.env 已按同目录 .env.example 填好（chmod 600）。
# 首次部署之后还需：跑一次 seed、把 nginx/orchard.conf.snippet 配进 1Panel 站点。

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="$ROOT/orchard/apps/api/deploy/compose.yaml"
ENV_FILE="$ROOT/orchard/apps/api/deploy/.env"

PULL=0
SERVICE=""
MIGRATE=1
PREFLIGHT=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pull) PULL=1; shift ;;
    --service) SERVICE="${2:?--service 需要服务名（api / worker）}"; shift 2 ;;
    --skip-migrate) MIGRATE=0; shift ;;
    --skip-preflight) PREFLIGHT=0; shift ;;
    -h | --help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "未知参数：$1（-h 看用法）" >&2; exit 2 ;;
  esac
done

command -v docker >/dev/null 2>&1 || { echo "缺少 docker" >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "缺少 docker compose 插件" >&2; exit 1; }
docker network inspect 1panel-network >/dev/null 2>&1 \
  || { echo "缺少 docker 网络 1panel-network（1Panel 安装后应已存在）" >&2; exit 1; }
[[ -f "$ENV_FILE" ]] \
  || { echo "缺少 $ENV_FILE：cp .env.example .env 填好密钥后 chmod 600 再执行" >&2; exit 1; }

compose() { docker compose -f "$COMPOSE_FILE" "$@"; }

if [[ $PULL -eq 1 ]]; then
  echo "==> git pull --ff-only"
  git -C "$ROOT" pull --ff-only
fi

echo "==> 构建镜像"
compose build api

if [[ $PREFLIGHT -eq 1 ]]; then
  echo "==> 部署前自检（配置红线 + PostgreSQL/Redis 可达性）"
  if ! compose run --rm --no-deps api python scripts/start_preflight.py; then
    echo "部署前自检未通过：已中止，服务未重启" >&2
    exit 1
  fi
fi

if [[ $MIGRATE -eq 1 ]]; then
  echo "==> alembic upgrade head"
  compose run --rm migrate
fi

if [[ -n "$SERVICE" ]]; then
  echo "==> 重启 $SERVICE"
  compose up -d --no-build --no-deps "$SERVICE"
else
  echo "==> 重启 api + worker + browser-worker"
  compose up -d --no-build
fi

# 被替换下来的悬空层只占磁盘，及时清掉避免累积
docker image prune -f >/dev/null 2>&1 || true

echo "==> 就绪探针 http://127.0.0.1:8100/api/health/ready"
for i in $(seq 1 30); do
  code="$(curl -s -o /tmp/orchard-ready.json -w '%{http_code}' \
    http://127.0.0.1:8100/api/health/ready || true)"
  if [[ "$code" == "200" ]]; then
    echo "就绪：$(cat /tmp/orchard-ready.json)"
    echo "==> 完成。看日志：docker compose -f $COMPOSE_FILE logs -f --tail=100"
    exit 0
  fi
  sleep 2
done

echo "健康检查失败（HTTP ${code:-000}）：$(cat /tmp/orchard-ready.json 2>/dev/null)" >&2
echo "排查：docker compose -f $COMPOSE_FILE ps && docker compose -f $COMPOSE_FILE logs --tail=100" >&2
exit 1
