import type { CSSProperties, ReactNode } from "react";

import styles from "./FilterField.module.scss";

/**
 * 筛选字段容器：字段名以"贴纸"形式半嵌在控件左上边框上。
 * 控件输入/选择后再有值也不会忘记当前筛选条件是什么；active 时贴纸变主色，
 * 便于一眼识别哪些筛选已生效。子节点只放一个控件（Input / Select / InputNumber
 * / 多选 Select 均可），宽度由容器 style 控制，控件自动撑满。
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
