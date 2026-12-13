import styles from "./ui.module.scss";

export interface KpiItem {
  label: string;
  /** 数值（纯文本/数字，内部加 tabular-nums） */
  value: string | number;
  unit?: string;
  trend?: string;
  trendDir?: "up" | "down";
  /** 弱化副信息（如「2431 → 1492」） */
  sub?: string;
}

/**
 * KPI 文字态指标条：方案七的「去四格 KPI 卡」——无卡片、发丝线分隔、
 * 靠字号与灰度拉层级；主 KPI 不放这里（进 Hero/主卡承担仪式感）。
 */
export function KpiStrip({ items }: { items: readonly KpiItem[] }) {
  return (
    <div className={styles.kpiStrip}>
      {items.map((item) => (
        <div key={item.label} className={styles.kpi}>
          <div className={styles.kpiLabel}>{item.label}</div>
          <div className={styles.kpiRow}>
            <span className={styles.kpiValue}>
              {item.value}
              {item.unit && <span className={styles.kpiUnit}> {item.unit}</span>}
            </span>
            {item.trend && (
              <span className={item.trendDir === "up" ? `${styles.kpiTrend} ${styles.up}` : `${styles.kpiTrend} ${styles.down}`}>
                {item.trendDir === "up" ? "↑" : "↓"} {item.trend}
              </span>
            )}
          </div>
          {item.sub && <div className={styles.kpiSub}>{item.sub}</div>}
        </div>
      ))}
    </div>
  );
}
