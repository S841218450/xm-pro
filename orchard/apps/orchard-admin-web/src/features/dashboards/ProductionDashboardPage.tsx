import { AlertTriangle } from "lucide-react";

import { plotProgress, plotYields } from "@/features/workbench/mock";
import styles from "./ProductionDashboardPage.module.scss";
import block from "../workbench/page-blocks.module.scss";

/** 数据展示 · 生产看板：产量/任务完成率/地块维度汇总（设计稿 03）。mock 数据。 */
export function ProductionDashboardPage() {
  const kpis = [
    { label: "本季累计产量", value: "86.4", unit: "吨", trend: "5.2% 同比去年", tone: "down" as const, color: "" },
    { label: "采收进度", value: "62", unit: "%", trend: "预计 12-20 完成采收", tone: "flat" as const, color: "" },
    { label: "任务完成率（30 天）", value: "93", unit: "%", trend: "2.1% 环比", tone: "down" as const, color: "" },
    { label: "一等果率", value: "78.3", unit: "%", trend: "1.8% 环比", tone: "down" as const, color: "color:var(--green)" },
  ];

  return (
    <div className={styles.page}>
      <div className={styles.kpiRow}>
        {kpis.map((kpi) => (
          <div className={`${block.card} ${block.kpi}`} key={kpi.label}>
            <div className={block.kpiLabel}>{kpi.label}</div>
            <div className={block.kpiValue}>
              {kpi.value}
              <small>{kpi.unit}</small>
            </div>
            <div
              className={`${block.kpiTrend} ${
                kpi.tone === "down" ? block.numDown : block.trendFlat
              }`}
            >
              {kpi.trend}
            </div>
          </div>
        ))}
      </div>

      <div className={styles.grid}>
        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>地块产量对比（吨）</h3>
            <div className={styles.barLegend}>
              <span><i style={{ background: "#00B42A" }} />已采收</span>
              <span><i style={{ background: "#C9EED2" }} />预估剩余</span>
            </div>
          </div>
          <div className={styles.barChart}>
            {plotYields.map((p) => {
              const max = Math.max(...plotYields.map((x) => x.harvested + x.estimated));
              return (
                <div className={styles.barCol} key={p.plot}>
                  <div className={styles.barStack}>
                    <div
                      className={styles.barHarvested}
                      style={{ height: `${(p.harvested / max) * 170}px` }}
                    />
                    <div
                      className={styles.barEstimated}
                      style={{ height: `${(p.estimated / max) * 170}px` }}
                    />
                  </div>
                  <span className={styles.barLabel}>{p.plot}</span>
                </div>
              );
            })}
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>地块采收进度</h3>
            <button type="button" className={block.moreLink}>按产量排序 ↓</button>
          </div>
          <div className={styles.progressList}>
            {plotProgress.map((p) => (
              <div className={styles.progressRow} key={p.plot}>
                <span className={styles.progressName}>{p.plot}</span>
                <div className={styles.progressTrack}>
                  <div
                    className={`${styles.progressFill} ${p.warn ? styles.progressWarn : ""}`}
                    style={{ width: `${p.percent}%` }}
                  />
                </div>
                <span className={styles.progressVal}>{p.percent}%</span>
              </div>
            ))}
            <div className={styles.progressWarnTip}>
              <AlertTriangle size={15} />
              西区两地块进度落后于排产计划，建议本周增派 1 个采收班组
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
