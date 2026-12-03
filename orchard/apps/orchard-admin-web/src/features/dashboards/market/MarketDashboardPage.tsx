import { Chart } from "@/components/Chart/Chart";
import { buildSparkOption } from "@/features/insight/chartOptions";
import block from "@/features/workbench/page-blocks.module.scss";

import { gainers, losers, marketAlerts } from "./mock";
import styles from "./MarketDashboardPage.module.scss";

const ALERT_CHIP: Record<string, string> = {
  机会: block.chipGreen ?? "",
  风险: block.chipAmber ?? "",
};

/** 数据展示 · 行情看板：今日涨跌榜 + 关注品类 sparkline + 价格异动提醒。mock 数据。 */
export function MarketDashboardPage() {
  return (
    <div className={styles.page}>
      <div className={styles.moversGrid}>
        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>今日涨幅榜</h3>
            <span className={`${block.chip} ${block.chipGray}`}>产地/批发行情</span>
          </div>
          <div className={styles.moverList}>
            {gainers.map((m, i) => (
              <div className={styles.moverRow} key={m.id}>
                <span className={styles.moverRank}>{i + 1}</span>
                <div className={styles.moverMain}>
                  <b>{m.name}</b>
                  <small>{m.spec}</small>
                </div>
                <Chart option={buildSparkOption(m.spark, "#F53F3F")} height={26} className={styles.moverSpark} />
                <div className={styles.moverPrice}>
                  <b>{m.price}</b>
                  <span className={`${block.chip} ${block.chipRed}`}>+{m.changePct}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>今日跌幅榜</h3>
            <span className={`${block.chip} ${block.chipGray}`}>产地/批发行情</span>
          </div>
          <div className={styles.moverList}>
            {losers.map((m, i) => (
              <div className={styles.moverRow} key={m.id}>
                <span className={`${styles.moverRank} ${styles.moverRankDown}`}>{i + 1}</span>
                <div className={styles.moverMain}>
                  <b>{m.name}</b>
                  <small>{m.spec}</small>
                </div>
                <Chart option={buildSparkOption(m.spark, "#86909C")} height={26} className={styles.moverSpark} />
                <div className={styles.moverPrice}>
                  <b>{m.price}</b>
                  <span className={`${block.chip} ${block.chipGreen}`}>{m.changePct}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className={`${block.card} ${styles.alertCard}`}>
        <div className={block.cardHeader}>
          <h3>价格异动提醒</h3>
          <span className={`${block.chip} ${block.chipGray}`}>AI 汇总 · 每日更新</span>
        </div>
        <div className={styles.alertList}>
          {marketAlerts.map((a) => (
            <div className={styles.alertRow} key={a.id}>
              <span className={`${block.chip} ${ALERT_CHIP[a.level]}`}>{a.level}</span>
              <div className={styles.alertMain}>
                <b>{a.title}</b>
                <small>{a.detail}</small>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
