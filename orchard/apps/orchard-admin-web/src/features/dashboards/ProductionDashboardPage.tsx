import dayjs from "dayjs";

import { plotProgress, plotYields } from "@/features/workbench/mock";
import styles from "./ProductionDashboardPage.module.scss";

/** 全年物候段：按月份覆盖 1–12 月，当前月份落在哪段一目了然。 */
const PHASES = [
  { label: "休眠", start: 1, end: 2, tone: "dormant" },
  { label: "萌芽", start: 3, end: 3, tone: "sprout" },
  { label: "开花", start: 4, end: 4, tone: "bloom" },
  { label: "坐果", start: 5, end: 5, tone: "set" },
  { label: "膨大", start: 6, end: 7, tone: "swell" },
  { label: "着色", start: 8, end: 9, tone: "color" },
  { label: "采收", start: 10, end: 12, tone: "pick" },
] as const;

type PhaseTone = (typeof PHASES)[number]["tone"];

const PHASE_CLASS: Record<PhaseTone, string> = {
  dormant: styles.bandDormant ?? "",
  sprout: styles.bandSprout ?? "",
  bloom: styles.bandBloom ?? "",
  set: styles.bandSet ?? "",
  swell: styles.bandSwell ?? "",
  color: styles.bandColor ?? "",
  pick: styles.bandPick ?? "",
};

const MONTHS = Array.from({ length: 12 }, (_, index) => `${index + 1} 月`);
const STACK_HEIGHT = 160;

/** 数据展示 · 生产看板：物候历内容版式（决策 2026-12-16，样张 B2/B3）。mock 数据。 */
export function ProductionDashboardPage() {
  const today = dayjs();
  const month = today.month() + 1;
  const currentPhase = PHASES.find((phase) => month >= phase.start && month <= phase.end);
  const markerPercent = (((month - 1) + (today.date() - 1) / today.daysInMonth()) / 12) * 100;

  const kpis = [
    { label: "本季累计产量", value: "86.4", unit: "吨", note: "5.2% 同比去年", positive: true },
    { label: "采收进度", value: "62", unit: "%", note: "预计 12-20 完成采收", positive: false },
    { label: "任务完成率（30 天）", value: "93", unit: "%", note: "2.1% 环比", positive: true },
    { label: "一等果率", value: "78.3", unit: "%", note: "1.8% 环比", positive: true },
  ];

  const laggingPlots = plotProgress.filter((plot) => plot.warn).map((plot) => plot.plot);
  const maxYield = Math.max(1, ...plotYields.map((plot) => plot.harvested + plot.estimated));
  const stackScale = (STACK_HEIGHT - 4) / maxYield;

  return (
    <div className={styles.page}>
      <section className={`${styles.card} ${styles.hero}`}>
        <div className={styles.heroTop}>
          <div>
            <div className={styles.eyebrow}>生产看板</div>
            <h2 className={styles.heroTitle}>
              {today.format("M 月 D 日")}
              {currentPhase ? <small>{currentPhase.label}期</small> : null}
            </h2>
          </div>
          <div className={styles.heroSide}>
            <span>{plotYields.length} 个地块</span>
            <span>{today.format("YYYY")} 采收季</span>
          </div>
        </div>

        <div
          className={styles.ruler}
          role="img"
          aria-label={currentPhase ? `全年物候尺，当前处于${currentPhase.label}期` : "全年物候尺"}
        >
          <div className={styles.today} style={{ left: `${markerPercent}%` }}>
            <span>今日</span>
          </div>
          <div className={styles.bands}>
            {PHASES.map((phase) => (
              <div
                key={`${phase.label}-${phase.start}`}
                className={`${styles.band} ${PHASE_CLASS[phase.tone]}`}
                style={{ flex: `${phase.end - phase.start + 1} 1 0` }}
              >
                {phase.label}
              </div>
            ))}
          </div>
          <div className={styles.months} aria-hidden="true">
            {MONTHS.map((label) => (
              <span key={label}>{label}</span>
            ))}
          </div>
        </div>

        <div className={styles.readouts}>
          {kpis.map((kpi) => (
            <div key={kpi.label}>
              <div className={styles.readoutLabel}>{kpi.label}</div>
              <div className={styles.readoutValue}>
                {kpi.value}
                <small>{kpi.unit}</small>
              </div>
              <div className={`${styles.readoutNote} ${kpi.positive ? styles.readoutNoteUp : ""}`}>
                {kpi.note}
              </div>
            </div>
          ))}
        </div>

        {laggingPlots.length > 0 ? (
          <p className={styles.warnLine}>
            <span className={styles.warnDot} aria-hidden="true" />
            <span>
              <strong>{laggingPlots.join("、")}</strong>
              采收进度落后于排产计划，建议本周增派 1 个采收班组。
            </span>
          </p>
        ) : null}
      </section>

      <div className={styles.grid}>
        <section className={styles.card}>
          <div className={styles.cardHead}>
            <h3 className={styles.cardTitle}>地块产量对比（吨）</h3>
            <div className={styles.legend}>
              <span className={styles.legendItem}>
                <i className={`${styles.legendSwatch} ${styles.legendHarvested}`} />
                已采收
              </span>
              <span className={styles.legendItem}>
                <i className={`${styles.legendSwatch} ${styles.legendEstimated}`} />
                预估剩余
              </span>
            </div>
          </div>
          <div className={styles.chart}>
            {plotYields.map((plot) => {
              const total = plot.harvested + plot.estimated;
              return (
                <div
                  className={styles.barCol}
                  key={plot.plot}
                  title={`${plot.plot}：已采收 ${plot.harvested} 吨，预估剩余 ${plot.estimated} 吨`}
                >
                  <span className={styles.barTotal}>
                    {total.toFixed(1)}
                    <small>吨</small>
                  </span>
                  <div className={styles.barStack}>
                    <div
                      className={styles.barEstimated}
                      style={{ height: `${plot.estimated * stackScale}px` }}
                    />
                    <div
                      className={styles.barHarvested}
                      style={{ height: `${plot.harvested * stackScale}px` }}
                    />
                  </div>
                  <span className={styles.barLabel}>{plot.plot}</span>
                </div>
              );
            })}
          </div>
        </section>

        <section className={styles.card}>
          <div className={styles.cardHead}>
            <h3 className={styles.cardTitle}>地块采收进度</h3>
            <span className={styles.cardMeta}>{plotProgress.length} 个地块</span>
          </div>
          <div className={styles.progressList}>
            {plotProgress.map((plot) => (
              <div className={styles.progressRow} key={plot.plot}>
                <span className={styles.progressName}>{plot.plot}</span>
                <div className={styles.progressTrack}>
                  <div
                    className={`${styles.progressFill} ${plot.warn ? styles.progressFillWarn : ""}`}
                    style={{ width: `${plot.percent}%` }}
                  />
                </div>
                <span className={styles.progressVal}>{plot.percent}%</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
