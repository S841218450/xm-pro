# 部署（待建）

orchard 是共享主机上的**租户之一**：边缘由 1Panel nginx 承担，数据层复用主机现有 PG/Redis，**不自带 Caddy / PostgreSQL / Redis 容器**。完整取舍见[部署口径统一](../docs/决策/2026-12-10-部署口径统一-复用共享数据层与1Panel边缘.md)，容量口径见[系统架构 §6](../docs/架构/系统架构.md)。

## 计划结构（待建）

```text
api         # FastAPI + Node（采集解析桥），容器内 8000，发布到宿主 127.0.0.1:8100
worker      # ARQ + APScheduler，无端口
scheduler   # 视内存决定是否独立（内存紧张时并入 worker）
# 以下是主机的（1Panel 管理），不是 orchard 的：
#   nginx    # 80/443、TLS、静态托管、/orchard/api 反代
#   postgres # 主机实例，orchard 独立库 + 独立用户
#   redis    # 主机实例，orchard 独立 db index
```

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
2. **PG 端口**：1Panel 发布的宿主机端口可能不是 5432（本项目实测 15432），`DATABASE_URL` 要用发布端口。
3. **接口自检**：`curl -s <host>/api/health/ready` 必须 200；503 说明数据库或 Redis 有一项不通。

## 备份

- 每日 `pg_dump -Fc` **只备份 orchard 库**，本地 14 天 + 加密异机/对象存储。
- 实例级备份、升级、维护窗口由 1Panel 与项目所有者负责。
- Redis 不备份；图片在 OSS 走生命周期。

## 内存约束

主机实测总 3.64G、可用 1.8G、现负载 ~2.5G（2026-12-08）。orchard 首期 api + worker ≈ 330–510MB，叠加 xm-pro 后没有冗余；M6 起采集栈上线前必须升 8G 或与 xm-pro 严格错峰。所有容器必须配 `mem_limit`。

当前只有本说明，compose / 站点片段 / 备份脚本待 M1 接口与前端产物确定后创建。

> AI生成
