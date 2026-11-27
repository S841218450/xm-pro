---
name: frontend-styling-system
description: 前端样式与设计体系通用经验，含 Design Token 分层语义、样式文件组织、工具类与语义类决策、组件库主题集中覆盖、动效规范与全屏应用布局模式。编写样式、搭建设计系统或调整页面布局配色时使用。
---

# 前端样式与设计体系通用经验

与具体组件库无关（antd/Element Plus/Naive UI 同理），核心是"token 化 + 三层组织 + 集中主题"。

## Design Token：CSS 变量 + 语义分层

Token 统一用 CSS 变量定义在 `:root`（`globals.css` 或 `tokens.scss`），按四组语义组织，禁止任何行内/样式硬编码色值：

1. **基底色**：背景三级（主背景 / hover 面 / 边框分割线）
2. **功能灰阶**：文字四级（标题 / 次级 / 占位 / 禁用）
3. **点缀装饰色**：仅小面积装饰（线条/图标/角标），禁止用作交互主色；AI/特殊功能可设专属色
4. **语义映射层**：`--color-primary(-hover/-soft)`、`--color-bg(-hover/-sunken/-elevated)`、`--color-text(-secondary/.../quaternary)`、`--color-border(-light/-focus)` —— 业务样式只引用语义层，不直接引用基底值

配套非色彩 token：圆角 5 档（sm~full）、阴影 5 档（双层柔和叠加）、动效时长 3 档 + 统一缓动曲线（如 `--ease-out-expo`）、字体 3 套（正文 sans / 中文衬线标题 / 拉丁衬线点缀）。

## 样式文件三层组织

| 层 | 位置 | 内容 |
| --- | --- | --- |
| 全局核心 | `styles/core/` | token、工具类（尺寸/间距/flex/文本）、组件库环境样式（滚动条/进度条/选中文本）、通用组件样式（空状态等） |
| 页面骨架 | `styles/basePage/` 或布局样式 | 全局框架布局（根布局/登录/错误页），新页面不重复定义外框 |
| 页面/组件级 | 与 tsx/vue 同目录同名 | 仅服务当前组件，语义化 class + 嵌套 |

新建组件/页面 = 同目录创建同名样式文件并在组件内引入。

## 工具类 vs 语义类决策

- **布局微调**（间距、对齐、固定尺寸、字号）→ 优先用预生成工具类，减少重复样式
- **成体系视觉**（卡片、列表项、复合控件）→ 语义化 class 写进组件样式
- 工具类由 SCSS 循环生成并集中维护：百分比尺寸、固定像素尺寸（台阶式）、`m/p` 全方位 0~50px、flex 主轴/交叉轴组合、`fs/lh/fw/tx` 文本系列
- 嵌套不超过 4 层；根节点一个顶层 class；覆盖组件库用 `.ant-xxx`/`.el-xxx` 嵌套微调，`!important` 仅用于压组件库内联样式

## 主题集中覆盖（组件库）

- 主题只在一处配置（如 providers 中 ConfigProvider theme / Element Plus SCSS 变量 / Naive UI theme），组件级 token 与 CSS 变量保持数值一致
- 优先改组件库 token（色板/圆角/控件高度/字体），其次局部选择器覆盖；禁止业务样式里散落改主题色
- SSR 项目首屏样式用官方注册器（如 AntdRegistry / useHead）包在最外层，避免闪烁

## 动效规范

- transition 一律写 `var(--duration-*) var(--ease-out-expo)` 组合，不裸写秒数
- `@keyframes` 集中在样式文件底部，命名带用途（`message-fade-in`、`spin`）
- 入场动画统一"上移淡入"；hover 统一"上浮 1~2px + 阴影加深 + 边框加深"
- 复杂动效（页面转场、滚动叙事）交给动画库（GSAP），CSS 只做微交互

## 全屏应用式布局模式

- `html/body` 100% + overflow hidden，根节点 `height/width: 100%`，flex 主导分区（如 侧边栏 + 主内容区）
- 内容区设 `min-width` 防压缩；滚动区显式 `overflow-y: auto`；列表项 `flex-shrink: 0` 保持自然高度
- 滚动条统一细样式（5~6px、圆角 thumb、透明 track）

## 可复用视觉模式（保持产品一致性）

- 状态强调：卡片左侧 2~3px 竖条 + 呼吸/脉冲动画
- 参数/标签 chip：图标 + 文本 + 浅底细边圆角，关键项用主色 soft 底
- 图片堆叠扇形、懒挂载淡入、衬线编号点缀（编辑排印风）等已验证构图可跨项目复用
