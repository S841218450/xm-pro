<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# 对话规则

- 所有对话都必须用中文，对话过程中可以添加一些表情，输出结构严格分层，每个层级之间用空行隔开
- 对话开始称呼我为“西米”，对话结束以“任务完成”结尾

# git提交规则

- 提交时机：当更新某一模块功能、修复某一 bug、优化某一性能时，验证通过后立即提交，不攒批量提交
- 提交内容：
  - 所有提交信息都必须用中文，必须写清本次提交的具体内容
  - 必须包含提交时间，格式为 `YYYY-MM-DD HH:mm`
  - 统一格式：`type(scope): 中文描述（YYYY-MM-DD HH:mm）`
  - 示例：`feat(web): 新增解析结果导出功能（2026-10-17 14:30）`
  - type ∈ feat / fix / perf / refactor / docs / chore；scope ∈ web / server / extractor / extension / infra

# 规范入口

- 根规范：[AGENTS.md](../../AGENTS.md)
- 完整开发规范：[docs/core/](../../docs/core/)（shared / frontend / backend）
- 上方 nextjs-agent-rules 块由 `next dev` 自动维护，请勿手动修改或删除
