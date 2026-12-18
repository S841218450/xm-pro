import type { CSSProperties, ReactNode } from "react";

import styles from "./FilterField.module.scss";

/**
 * 筛选字段容器：字段名以「贴纸」半嵌在控件左上边框，active 时贴纸变主色；
 * 有值也不会忘记当前筛选条件，子节点只放一个控件、宽度由容器 style 控制。
 */
export function FilterField({
  label,
  active = false,
  style,
  children,
}: {
  label: string;
  /** 有值时贴纸高亮为品牌绿，标记该筛选已生效 */
  active?: boolean;
  style?: CSSProperties;
  children: ReactNode;
}) {
  return (
    <div className={styles.filterField} style={style}>
      <div className={styles.control}>{children}</div>
      <span className={active ? `${styles.tag} ${styles.tagActive}` : styles.tag}>{label}</span>
    </div>
  );
}
