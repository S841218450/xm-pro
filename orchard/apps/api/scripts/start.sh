#!/usr/bin/env bash
# orchard API 本地启动脚本：依赖同步 → 环境自检 → 迁移/种子 → uvicorn。
# 用法：bash scripts/start.sh [--skip-migrate] [--skip-seed] [--reload|--no-reload]
#                              [--host H] [--port P] [-- 其它 uvicorn 参数]
# .env 仍由 pydantic-settings 读取；本脚本只校验它与覆盖项，不打印任何密钥。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_DIR"

SKIP_MIGRATE=0
SKIP_SEED=0
RELOAD=""
HOST_OVERRIDE=""
PORT_OVERRIDE=""
PASS_ARGS=()

usage() { sed -n '2,5p' "$0"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-migrate) SKIP_MIGRATE=1; shift ;;
    --skip-seed) SKIP_SEED=1; shift ;;
    --reload) RELOAD=1; shift ;;
    --no-reload) RELOAD=0; shift ;;
    --host) HOST_OVERRIDE="${2:?--host 需要值}"; shift 2 ;;
    --port) PORT_OVERRIDE="${2:?--port 需要值}"; shift 2 ;;
    -h | --help) usage; exit 0 ;;
    --) shift; PASS_ARGS+=(${1+"$@"}); break ;;
    -*) echo "未知参数：$1（-h 看用法）" >&2; exit 2 ;;
    *) PASS_ARGS+=("$1"); shift ;;
  esac
done

say() { echo "==> $*"; }
die() { echo "!! $*" >&2; exit 1; }

command -v uv >/dev/null 2>&1 \
  || die "缺少 uv：先安装 https://docs.astral.sh/uv/ ，装完重开终端再跑"
[[ -f .env ]] \
  || die "缺少 $APP_DIR/.env：先 cp .env.example .env 填好 PG_*/REDIS_URL/JWT_SECRET"

say "同步依赖（uv sync --frozen）"
uv sync --frozen

say "环境自检（配置红线 + PostgreSQL / Redis 可达性）"
uv run --no-sync python scripts/start_preflight.py \
  || die "环境自检未通过，已中止启动（修完上面的 [fail] 再重跑）"

if [[ $SKIP_MIGRATE -eq 0 ]]; then
  say "应用数据库迁移（alembic upgrade head）"
  uv run --no-sync alembic upgrade head
else
  say "已跳过数据库迁移（--skip-migrate）"
fi

if [[ $SKIP_SEED -eq 0 ]]; then
  say "初始化种子数据（幂等）"
  uv run --no-sync python -m app.modules.auth.seed
  uv run --no-sync python -m app.modules.decision.seed
else
  say "已跳过种子数据（--skip-seed）"
fi

# 地址取 settings 计算出的值：.env 里的 API_HOST/API_PORT 同样生效，与启动横幅一致
eval "$(uv run --no-sync python - <<'PY'
import shlex
from app.core.config import settings
print(f"ORCHARD_APP_ENV={shlex.quote(settings.app_env)}")
print(f"ORCHARD_API_HOST={shlex.quote(settings.api_host)}")
print(f"ORCHARD_API_PORT={shlex.quote(str(settings.api_port))}")
PY
)"
HOST="${HOST_OVERRIDE:-$ORCHARD_API_HOST}"
PORT="${PORT_OVERRIDE:-$ORCHARD_API_PORT}"
if [[ -z "$RELOAD" ]]; then
  if [[ "$ORCHARD_APP_ENV" == "dev" ]]; then RELOAD=1; else RELOAD=0; fi
fi

# 让应用内启动横幅（读 settings.api_host/api_port）与真实监听地址一致
export API_HOST="$HOST"
export API_PORT="$PORT"

UVICORN_ARGS=(app.main:app --host "$HOST" --port "$PORT")
if [[ "$RELOAD" -eq 1 ]]; then UVICORN_ARGS+=(--reload); fi
if [[ ${PASS_ARGS[@]+x} ]]; then UVICORN_ARGS+=(${PASS_ARGS[@]+"${PASS_ARGS[@]}"}); fi

say "启动 API：http://${HOST}:${PORT} （APP_ENV=${ORCHARD_APP_ENV}，reload=${RELOAD}）"
exec uv run --no-sync uvicorn "${UVICORN_ARGS[@]}"
