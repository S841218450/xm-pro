import { Leaf } from "lucide-react";
import type { ReactNode } from "react";

import styles from "./business-components.module.scss";

/** 地块木牌：拟物吊牌形态，业务页统一用它标注地块（最小管理单位）。 */
export function PlotTag({ children }: { children: ReactNode }) {
  return (
    <span className={styles.plotTag}>
      <i className={styles.plotTagHole} aria-hidden />
      {children}
    </span>
  );
}

/** 品种叶标：作物维度的轻量标签。 */
export function VarietyTag({ children }: { children: ReactNode }) {
  return (
    <span className={styles.varietyTag}>
      <Leaf size={11} aria-hidden />
      {children}
    </span>
  );
}
