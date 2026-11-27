# 共享包（待建）

放 PC 后台与 H5 共用的内容：

- `api/schema.d.ts`：由 FastAPI OpenAPI 生成的类型
- `api/client.ts`：薄请求封装（信封解包、错误映射）
- `constants/`：订单状态、角色、单位等枚举
- `utils/`：金额/重量格式化、日期处理

不放业务页面、不放后端逻辑、不放密钥。生成命令建议：`openapi-typescript http://localhost:8000/openapi.json -o src/api/schema.d.ts`。

> AI生成
