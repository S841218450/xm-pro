import type { CSSProperties, ReactNode } from "react";

import styles from "./ui.module.scss";

/**
 * 果卡（PanelCard）：素白、无描边、24px 圆角、双层柔影，替代 Arco Card 的页面级用法；
 * flush 让身体区贴边；flat 切看板口径板材（16px 圆角 + 轻浮影，对齐生产看板）。
 */
export function PanelCard({
  title,
  icon,
  extra,
  flush = false,
  flat = false,
  className,
  style,
  children,
}: {
  title?: ReactNode;
  icon?: ReactNode;
  extra?: ReactNode;
  /** flush：身体区贴边（表格/页签类内容自带内边距时用） */
  flush?: boolean;
  /** flat：看板口径板材（16px 圆角 + 轻浮影），默认仍为果卡 24px 圆角 */
  flat?: boolean;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
}) {
  const skin = [styles.panel, flat ? styles.panelFlat : "", className]
    .filter(Boolean)
    .join(" ");
  return (
    <section className={skin} style={style}>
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
