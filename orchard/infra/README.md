# 部署（待建）

计划使用 Docker Compose：

```text
caddy       # 80/443，admin/h5 静态文件 + /api 反代
api         # FastAPI，8000
worker      # ARQ，订单超时/通知/报表/图片处理
scheduler   # APScheduler，预约提醒/库存预警
postgres    # PostgreSQL 17
redis       # Redis 7，缓存/会话/队列
```

- `admin.example.com` → `admin` 静态产物
- `h5.example.com` → `h5` 静态产物
- `api.example.com` → `api:8000`
- 图片存 OSS/R2，服务器只保留缩略图缓存；不把 50G 磁盘当图片仓库。
- PostgreSQL 每日 `pg_dump -Fc`，本地 14 天 + 异机加密备份。
- Caddy 自动 TLS；域名需提前解析。

当前只有目录，compose/Caddyfile 待后端接口和前端产物确定后创建。

> AI生成
