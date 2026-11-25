---
name: orchard-styling
description: Orchard_AIGC 样式体系使用习惯，含 Design Token 变量、SCSS 文件组织、全局工具类与 antd 主题覆盖方式。编写 SCSS、调整页面布局配色或新建组件样式时使用。
---

# Orchard 样式习惯

框架无关的通用版见全局 skill `frontend-styling-system`，本文为其在本项目的实例化（含具体 token 值与工具类清单）。

## 样式文件组织（三层）

| 层级 | 位置 | 用途 |
| --- | --- | --- |
| 全局基础 | `src/style/core/` | `base.scss` 尺寸/间距/Flex 工具类、`text.scss` 文本工具类、`component.scss` 通用组件样式（如 `.empty-message`）、`antDesign.scss` NProgress/滚动条/选中文本 |
| 页面骨架 | `src/style/basePage/` | layout、login、error、loading 等全局页面框架样式 |
| 页面/组件级 | 与 tsx 同目录同名 | `creation.scss`、`aside.scss`，仅服务当前页面/组件 |

规则：

- 新建组件/页面时在同目录创建同名 `.scss` 并在 tsx 中 `import "./xxx.scss"`
- 全局 token 定义在 `src/app/globals.css` 的 `:root`，不要在别处重复定义变量
- `globals.css` 顶部统一引入字体（Google Fonts 分片加载）与 reset，新字体在此追加 import 并注释用途

## Design Token（CSS 变量）

颜色、圆角、阴影、过渡一律取变量，禁止行内硬编码色值。

**色彩体系**（白底 + 黑主色 + 暖调装饰）：

- 基底白：`--color-pure-0`（主背景/弹窗）、`--color-pure-100`（hover/次要区块）、`--color-pure-200`（边框/分割线）
- 黑灰文字：`--color-gray-950`（标题/主按钮）、`--color-gray-800`、`--color-gray-600`（正文）、`--color-gray-400`（占位/禁用）
- 主色语义映射：`--color-primary`、`--color-primary-hover`、`--color-primary-soft`
- 背景语义：`--color-bg`、`--color-bg-hover`、`--color-bg-sunken`（凹陷区/输入区）、`--color-bg-elevated`（卡片）
- 文字语义：`--color-text`、`--color-text-secondary/tertiary/quaternary`
- 暖调装饰（仅小面积点缀，不做交互色）：`--color-warm-500`（琥珀装饰线/图标）、`--color-warm-200/100`
- AI 专属青色：`--color-ai-cyan` 系列仅用于 AI 功能标识
- 语义色：`--color-success/warning/error`

**其他 token**：

- 圆角：`--radius-sm(6)/md(10)/lg(14)/xl(20)/full`
- 阴影：`--shadow-xs ~ xl`（双层柔和阴影，禁止生硬大阴影）
- 动效：`--duration-fast(0.15s)/normal(0.25s)/slow(0.4s)` + `--ease-out-expo`
- 字体：`--font-sans`（Inter 正文）、`--font-display-cn`（Noto Serif SC 中文衬线标题）、`--font-display-lat`（Cormorant 英文点缀/衬线编号）

## antd 主题覆盖方式

- 主题集中配置在 `src/app/providers.tsx`：`token`（全局 token）+ `components`（Button/Input/Table 等组件级 token）+ `cssVar: { prefix: "ant" }` 零运行时变量模式
- 主色是黑色 `#111111`，语义色与 CSS 变量保持数值一致；新增组件主题时改 providers，不要散落在业务 SCSS
- 局部覆盖 antd 组件样式时，在组件 SCSS 内用 `.ant-xxx` 嵌套选择器微调（参考 `creation.scss` 的 `.creation-tabs` 写法），能改 token 的优先改 token

## 全局工具类（优先使用，减少重复样式）

尺寸（`base.scss`/`text.scss` 生成）：

- 百分比：`W5~W100`、`H5~H100`、`VW1~100`、`VH1~100`
- 固定像素：`w-50~500`、`h-*`、`min-w-*`、`max-h-*`（50 的倍数）
- 间距：`m/mt/mr/mb/ml/mx/my/p/pt/pr/pb/pl/px/py` + `0~50` 数字（如 `mt16`、`px20`）
- Flex：`flex`、`flex-1`、`flex-column`、`flex-center`、`flex-align-center`、`flex-justify-between`、`flex-gap-*`、`flex-column-gap-*`
- Grid：`grid-auto-fit-gap-*`（auto-fit 卡片网格）
- 文本：`fs-5~50`、`lh-*`、`fw-100~900`、`fw-bold`、`tx-lt/rt/ct/end`

用法：布局微调（间距、对齐、尺寸）直接用工具类；成体系的视觉样式（卡片、列表项）写语义化 class 进 SCSS。

## SCSS 书写习惯

- 语义化 class + SCSS 嵌套，嵌套不超过 4 层；根节点一个顶层 class（如 `.creation-page`）
- 过渡统一写法：`transition: all var(--duration-normal) var(--ease-out-expo)`
- `@keyframes` 定义在文件底部并配注释说明用途（如 `message-fade-in`、`spin`）
- 滚动容器显式 `overflow-y: auto`，并自带 5~6px 细滚动条样式（thumb `#d4d4d8` 圆角 3px、track 透明）
- `!important` 仅用于覆盖 antd 内联样式，自定义样式间不滥用
- 复杂构图（堆叠扇形、负 margin 联动）用 SCSS/局部 CSS 变量公式化表达并写清计算注释（参考 `baseUpload.scss` 的 `--overlap` 公式）

## 布局习惯

- 全屏应用式布局：`body` overflow hidden，页面根节点 `height: 100%; width: 100%`，用 Flex 主导分区（如 `creation-page = Aside + content-container`）
- 内容区固定 `min-width` 防压缩，列表项 `flex-shrink: 0` 保持自然高度由容器滚动
- 页面框架样式在 `src/style/basePage/layout.scss`（`.root-layout` + `.main-content`），新页面不要重复定义外框

## 视觉设计语言（保持一致性）

- 编辑排印风：Tab 选中态用暖琥珀下划线替代胶囊色块、衬线斜体编号（`--font-display-lat` + `--color-warm-500`）做目录/步骤点缀
- 卡片 hover 统一上浮 1~2px + 阴影加深 + 边框加深，入场用 fade-in 上移动画
- 状态强调用左侧 2~3px 竖条 + 呼吸动画（如生成中卡片）
