import type { ReactNode } from "react";

import styles from "./business-components.module.scss";

/**
 * 业务卡片基座（BusinessCard）：统一封装果卡/纸卡的圆角、材质、柔影与 hover。
 * 各业务卡片只保留自己的布局（padding / gap / 内部排版），
 * 后续统一调整卡片材质时改这里即可。
 */
export function BusinessCard({
  children,
  variant = "paper",
  hover = true,
  as: Tag = "article",
  className,
}: {
  children: ReactNode;
  /** plain：纯白卡（任务卡 / 计划卡）；paper：暖纸卡（记录 / 批次 / 台账） */
  variant?: "plain" | "paper";
  hover?: boolean;
  as?: "article" | "div" | "section";
  className?: string;
}) {
  const classes = [
    styles.businessCard,
    variant === "paper" ? styles.cardPaper : styles.cardPlain,
  ];
  if (hover) classes.push(styles.cardHover);
  if (className) classes.push(className);
  return <Tag className={classes.join(" ")}>{children}</Tag>;
}
