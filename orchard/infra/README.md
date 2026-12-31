# 部署（待建）

orchard 是共享主机上的**租户之一**：边缘由 1Panel nginx 承担，数据层复用主机现有 PG/Redis，**不自带 Caddy / PostgreSQL / Redis 容器**。完整取舍见[部署口径统一](../docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)，容量口径见[系统架构 §6](../docs/架构/系统架构.md)。

## 目录与编排

```text
orchard/infra/
├── compose.yaml                # 整体编排：include ../apps/api/deploy/compose.yaml
└── nginx/orchard.conf.snippet  # 1Panel 站点片段（/orchard/ 静态、/orchard/api 反代）
orchard/apps/api/
├── Dockerfile                  # api / worker / migrate 共享镜像（内含 Node 解析桥）
└── deploy/
    ├── compose.yaml            # 服务级编排：可单独 up/rebuild api 或 worker
    └── .env.example            # 生产环境变量模板（复制为同目录 .env）
```

- 服务：api（容器 8000 → 宿主 `127.0.0.1:8100`）、worker（PG 队列消费 + APScheduler，无端口）、browser-worker（批次 B：只消费 `collect_browser` 任务，Playwright 并发 1、1.5G）、migrate（一次性 `alembic upgrade head`，`profiles: [tools]`，只在 `run` 时执行）。
- 单服务改动只重建该服务：`docker compose -f orchard/apps/api/deploy/compose.yaml up -d --build worker`；整体收敛：`docker compose -f orchard/infra/compose.yaml up -d`。
- scheduler 并入 worker 同进程（`app/worker/main.py`），内存紧张时不再单列容器。

## 部署流程（服务器）

首次部署（只做一次）：

1. **代码**：`git clone` 到服务器固定目录（建议 `/opt/orchard`），私有仓库先配 deploy key / token。
2. **数据层**：1Panel 里建 `orchard` 库 + 独立用户；Redis 选一个空闲 db index。
3. **环境变量**：`cp orchard/apps/api/deploy/.env.example orchard/apps/api/deploy/.env`，填 PG/Redis 密码与 `JWT_SECRET`（`openssl rand -hex 32`），`chmod 600`。
4. **网络**：`docker network ls` 里要有 `1panel-network`（1Panel 安装后自带）。
5. **起服务**：`bash orchard/infra/deploy.sh`（构建镜像 → 部署前自检 → 迁移 → 起 api/worker → 就绪探针）。
6. **初始化数据**（仅首次）：
   `docker compose -f orchard/apps/api/deploy/compose.yaml run --rm api python -m app.modules.auth.seed`，
   再跑 `... python -m app.modules.decision.seed`。
7. **边缘**：把 `nginx/orchard.conf.snippet` 追加进 1Panel 站点的 server 块，`nginx -t` 通过后 reload；admin 静态产物放站点目录。

日常发布（改了后端代码）：

1. `git pull --ff-only`（或直接 `bash orchard/infra/deploy.sh --pull`）；
2. `bash orchard/infra/deploy.sh`；只动 worker 用 `--service worker`，本次没改模型可加 `--skip-migrate`；
   部署前会先在容器里跑 `scripts/start_preflight.py`（配置红线 + PG/Redis 可达），自检不过直接中止且不重启服务；
3. 脚本最后打 `http://127.0.0.1:8100/api/health/ready`，200 即发布完成，失败会打印容器排查命令。

> 2026-12-31：首次服务器部署已实跑通过（构建 → 部署前自检 → 迁移 → 起 api+worker →
> 就绪探针 200；`alembic current = e4a7c1b9d2f3`）。唯一警告是
> `SESSION_COOKIE_SECURE=false`，HTTPS 域名就绪后应在 `deploy/.env` 打开。

- 当前是「服务器源码构建」模式（需要 git + docker），不是镜像仓库分发；构建峰值吃内存，和 xm-pro 重活错峰执行。
- 回滚：`git checkout <上一个提交>` 后重跑脚本；迁移不会自动回退，需要时手工 `alembic downgrade`。

## 自动部署（GitHub Actions SSH）

CI（`.github/workflows/ci.yml`）在 main 上全绿后，`.github/workflows/deploy.yml` 经 `workflow_run` 触发 `ubuntu-latest` runner，SSH 到服务器执行：

```bash
cd /opt/orchard && flock -w 900 /tmp/orchard-deploy.lock bash orchard/infra/deploy.sh --pull
```

- 不引入 Jenkins，也不加 webhook 监听器 / self-hosted runner（[B0 方案 §8](../../docs/方案/2026-12-08-B0-Monorepo初始化与部署方案.md) 已定）。
- 触发条件：`push` 到 `main` 且 CI `conclusion == success`；PR 不触发。
- 部署并发：`concurrency: orchard-deploy` 且 `cancel-in-progress: false`，新 push 排队不打断正在进行的构建；服务器端 `flock` 再保证与手动执行互斥。
- 需要配置的 GitHub secrets（Settings → Secrets and variables → Actions）：
  - `ORCHARD_DEPLOY_HOST` / `ORCHARD_DEPLOY_USER` / `ORCHARD_DEPLOY_PORT`（默认 22）
  - `ORCHARD_DEPLOY_SSH_KEY`：专用部署私钥
  - `ORCHARD_DEPLOY_KNOWN_HOSTS`：`ssh-keyscan -p <port> <host>` 的输出，非 22 端口要写成 `[host]:port` 形式
- 服务器前置：仓库固定在 `/opt/orchard`；部署用户在 `docker` 组（可免密执行 docker）；仓库 remote 支持非交互拉取（私有库用 SSH remote + 只读 deploy key，或 PAT）；防火墙允许 GitHub 托管 runner 访问 SSH。生产 `.env` 只留服务器，不进 GitHub Secrets。
- 已知边界：`--pull` 拉的是服务器当前 main，不保证恰为 CI 验证的那个 commit（短时间连续 push 可能多带一个未验证提交）；CI 路径过滤未命中时不触发部署；`deploy.sh` 先 `migrate` 后重启服务，迁移失败时新镜像已构建但旧服务仍在跑，需看 Actions 失败与容器日志处理。
- 首次部署仍手动：seed、nginx 片段、`.env` 不归自动部署管。

分期（与 M 批次绑定，避免空转占内存）：

| 阶段 | 容器 | 说明 |
| --- | --- | --- |
| M0–M5 | api + worker | 首版可用面 |
| M6 | + info-worker | 静态页/RSS 采集 |
| M7 | + browser-worker | Playwright，并发 1，内存上限 1.5G |
| M8 | + agent-worker | 研判/知识库，并发 1 |

## 站点与路径

orchard 挂在站点子路径下，不与 xm-pro 争 `/` 与 `/api/`：

```nginx
location /orchard/api/ {
  rewrite ^/orchard(/api/.*)$ $1 break;
  proxy_pass http://127.0.0.1:8100;
  proxy_set_header Host $host;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;
}

location /orchard/ {
  alias /opt/1panel/www/sites/orchard/admin-dist/;
  try_files $uri $uri/ /orchard/index.html;
}
```

- **镜像需装 Node ≥ 20**：`packages/extractor/run_parser.mjs` 由 Python 子进程调用，缺失会抛 `ParserUnavailable`。
- 前端按子路径构建：`base: "/orchard/"`、`basename="/orchard"`、`VITE_API_BASE="/orchard/api"`。
- api 只绑宿主回环，不暴露公网；TLS 由 1Panel 统一签发。
- 域名就绪后绑定域名 + 强制 HTTPS，只改 nginx 与 cookie `Secure` 开关。

## 部署前置检查（踩过的坑）

1. **Redis 必须带密码**：`REDIS_URL=redis://:<密码>@<host>:6379/<db>`；若有 ACL 用户则为 `redis://<用户名>:<密码>@...`。
   密码含 `@ # / ? %` 等字符时必须 URL 编码，否则会被解析成别的主机/路径。
   验证：`redis-cli -h <host> -a '<密码>' ping` 返回 PONG 才算通。
2. **PG 端口**：1Panel 发布的宿主机端口可能不是 5432（本项目实测 15432）。容器在 `1panel-network` 内直接用容器名 + 5432；走宿主机地址时把 `PG_PORT` 改成发布端口。
3. **接口自检**：`curl -s <host>/api/health/ready` 必须 200；503 说明数据库或 Redis 有一项不通。

## 备份

- 每日 `pg_dump -Fc` **只备份 orchard 库**，本地 14 天 + 加密异机/对象存储。
- 实例级备份、升级、维护窗口由 1Panel 与项目所有者负责。
- Redis 不备份；图片在 OSS 走生命周期。

## 内存约束

主机实测总 3.64G、可用 1.8G、现负载 ~2.5G（2026-12-08）。orchard 首期 api + worker ≈ 330–510MB，叠加 xm-pro 后没有冗余；M6 起采集栈上线前必须升 8G 或与 xm-pro 严格错峰。所有容器必须配 `mem_limit`。

镜像与运行内存是两回事：

- **镜像只占磁盘**（约 350MB：python-slim + Node 二进制 + 依赖，已 non-root、`uv cache clean`、`.dockerignore` 排除前端与缓存），不常驻内存；`docker image prune` 清理旧 tag 即可。
- **常驻内存看容器 RSS**：api 约 100–150MB、worker 约 80–150MB（Node 解析子进程仅 worker 内按需拉起，并发 2），已由 `mem_limit: 512m / 384m` 兜底。
- api 与 worker **共用同一个镜像**：代码本来就同包，分开构建只会多占一份磁盘；「单独部署」用 compose 指定服务即可（`up -d --build worker`），不需要拆镜像。

部署产物已落地：整体编排在本目录 `compose.yaml`，后端服务级编排与镜像在 `orchard/apps/api/deploy/compose.yaml`、`orchard/apps/api/Dockerfile`；备份脚本待建。

> AI生成
