# H5 消费者前台（待初始化）

面向消费者/游客：果园介绍、商城/预售、采摘预约、认养、溯源、订单。

## 技术栈

- React 19 + Vite + TypeScript strict
- `antd-mobile` 5.43.x（移动端组件；React 19 peer 支持）
- lucide-react（应用图标唯一来源，尺寸 16/20）
- 轻量请求层 + ahooks；SCSS Modules
- 静态构建，Caddy 托管

为什么不用 Arco 桌面组件：Arco Design 是桌面端组件库，直接做 H5 的触控/弹层/安全区体验不合适。H5 选 antd-mobile 是移动端组件库，和 PC 的 Arco 不混用；两端都是 React/TS，学习成本可控。

若后续 H5 需要 SEO/SSR（例如商品页被搜索引擎收录），可单独把 H5 切到 Next.js + antd-mobile；首版静态 SPA 足够。

## 计划路由

```text
/                    # 果园首页、品牌介绍
/orchard             # 果园/基地介绍、环境、证书
/shop                # 商城/预售列表
/product/:id         # 商品详情
/cart                # 购物车
/checkout            # 下单/地址/支付
/adoption            # 认养套餐、认养详情、生长记录
/booking             # 采摘预约、时段、人数
/trace/:code         # 溯源码查询
/orders              # 我的订单
/me                  # 会员、地址、优惠券、客服
```

## 约束

- 移动端优先：底部安全区、单手操作、图片懒加载、首屏体积控制。
- 应用图标只用 lucide；antd-mobile 内部图标不算应用图标。
- 支付优先微信 H5/JSAPI；未接支付前支持“预约到店/线下收款”状态。
- 公开溯源页 `/trace/:code` 不要求登录，但要限流、防枚举；码用随机码，不用自增 ID。
- H5 不直接持有 OSS 密钥，图片走后端签名 URL 或公开 CDN。

> AI生成
