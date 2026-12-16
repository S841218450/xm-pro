import type { ReactNode } from "react";

import styles from "./ui.module.scss";

export type MetricTone = "green" | "amber" | "red" | "neutral";

const TONE_CLASS: Record<MetricTone, string> = {
  green: styles.metricGreen ?? "",
  amber: styles.metricAmber ?? "",
  red: styles.metricRed ?? "",
  neutral: styles.metricNeutral ?? "",
};

/** 指标卡网格：按 4 列摆放 MetricCard，窄屏退化 2 列。 */
export function MetricGrid({ children }: { children: ReactNode }) {
  return <div className={styles.metricGrid}>{children}</div>;
}

/**
 * 指标卡（MetricCard）：果卡板材 + 图标块 + 大数字，
 * 替代纯文字指标条/表格统计，用于页面顶部的关键统计。
 */
export function MetricCard({
  icon,
  label,
  value,
  unit,
  sub,
  tone = "green",
}: {
  icon: ReactNode;
  label: string;
  value: ReactNode;
  unit?: string;
  sub?: ReactNode;
  tone?: MetricTone;
}) {
  return (
    <div className={styles.metricCard}>
      <span className={`${styles.metricIcon} ${TONE_CLASS[tone]}`}>{icon}</span>
      <div className={styles.metricMain}>
        <div className={styles.metricLabel}>{label}</div>
        <div className={styles.metricValue}>
          {value}
          {unit && <small>{unit}</small>}
        </div>
        {sub && <div className={styles.metricSub}>{sub}</div>}
      </div>
    </div>
  );
}
