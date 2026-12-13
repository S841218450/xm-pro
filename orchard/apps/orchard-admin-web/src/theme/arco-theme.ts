/** Arco 主题 token：只经 ConfigProvider 生效；禁止 SCSS 覆盖 .arco-* 内部类名。 */
export const arcoTheme = {
  /** 方案七 · 墨叶绿（深饱和墨调，替代 Arco 绿 #00B42A） */
  primaryColor: "#176a43",
  primaryHover: "#1e7d50",
  primaryActive: "#145a38",
  /** 语义色：暖色系低温低饱和（陶土红 / 琥珀） */
  successColor: "#1e8e4e",
  warningColor: "#b97a1e",
  dangerColor: "#c0492e",
  linkColor: "#176a43",
  /** 圆角组件档位：与 _variables.scss $radius-base 对齐 */
  borderRadius: 10,
  borderRadiusSM: 8,
  borderRadiusLG: 16,
} as const;
