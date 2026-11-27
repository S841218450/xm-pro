# PC 管理后台（待初始化）

面向果园管理者、技术员、仓管、销售和财务。

## 技术栈

- React 19 + Vite + TypeScript strict
- Arco Design `@arco-design/web-react` 2.66.x
- lucide-react（应用图标唯一来源，尺寸 16/20）
- ahooks `useRequest`、ECharts、SCSS Modules
- 静态构建，Caddy 直接托管；不引入 Next.js SSR

选择 Vite 的原因：后台是登录后的内部系统，不需要 SEO/SSR；静态部署比 Next standalone 少一个 Node 进程，4G 机器更轻。若后续确实需要 SSR，再单独评估 Next.js。

## 计划路由

```text
/login
/                          # 工作台
/masterdata                # 果园、地块、品种、树、员工、供应商、客户
/production                # 生产计划、农事任务、执行记录、巡园
/material                  # 农资、库存、领用、安全间隔期
/harvest                   # 采收批次、分级、质检
/inventory                 # 鲜果库存、出入库、损耗
/sales                     # 订单、收款、发货、退款
/adoption                  # 认养套餐、认养记录、生长更新
/booking                   # 采摘时段、预约、核销
/trace                     # 溯源批次、二维码
/report                    # 产量、成本、库存、销售
/system                    # 用户、角色、字典、审计
```

## 约束

- Arco 组件需客户端边界；在 Vite 中无 RSC 概念，但仍要引入 `react-19-adapter`。
- 主题用 `ConfigProvider theme` + Arco CSS 变量；不覆盖 `.arco-*` 内部类名。
- 业务图标只用 lucide；不 import `@arco-design/web-react/icon`。
- 请求统一走 `lib/request.ts`；列表分页/表单校验/adapter 分层按 xm-pro 前端规范。

初始化时先建 Vite + React + TS，再按 `docs/架构/果园系统架构.md` 接 ArcoProvider、路由和权限。

> AI生成
