import type { CSSProperties, ReactNode } from "react";

import styles from "./ui.module.scss";

/**
 * 果卡（PanelCard）：方案七「果实饱满」的卡片板材——素白、无描边、
 * 24px 圆角、双层柔影；头部为「标题 + 操作区」，操作区放按钮/分段控件。
 * 替代 Arco Card 的页面级用法（Card 仍可用于纯内容容器）。
 */
export function PanelCard({
  title,
  icon,
  extra,
  flush = false,
  className,
  style,
  children,
}: {
  title?: ReactNode;
  icon?: ReactNode;
  extra?: ReactNode;
  /** flush：身体区贴边（表格/页签类内容自带内边距时用） */
  flush?: boolean;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
}) {
  return (
    <section className={className ? `${styles.panel} ${className}` : styles.panel} style={style}>
      {(title || extra) && (
        <div className={styles.panelHead}>
          {icon}
          <div className={styles.panelTitle}>{title}</div>
          {extra && <div className={styles.panelExtra}>{extra}</div>}
        </div>
      )}
      <div className={flush ? styles.panelBodyFlush : styles.panelBody}>{children}</div>
    </section>
  );
}
