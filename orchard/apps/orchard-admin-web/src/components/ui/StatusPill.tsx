import type { ReactNode } from "react";

import styles from "./ui.module.scss";

export type PillTone = "success" | "warning" | "danger" | "primary" | "info" | "neutral";

const TONE_CLASS: Record<PillTone, string> = {
  success: styles.pillSuccess ?? "",
  warning: styles.pillWarning ?? "",
  danger: styles.pillDanger ?? "",
  primary: styles.pillPrimary ?? "",
  info: styles.pillInfo ?? "",
  neutral: styles.pillNeutral ?? "",
};

/**
 * 状态胶囊（StatusPill）：统一替代各页面手写 chip（page-blocks 的 chipXxx）。
 * info/neutral 同为中性灰——单强调色纪律下不再用蓝色做信息标记。
 */
export function StatusPill({
  tone = "neutral",
  dot = false,
  children,
}: {
  tone?: PillTone;
  /** 前置状态圆点 */
  dot?: boolean;
  children: ReactNode;
}) {
  return (
    <span className={`${styles.pill} ${TONE_CLASS[tone]}`}>
      {dot && <i className={styles.pillDot} />}
      {children}
    </span>
  );
}
