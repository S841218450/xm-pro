import { CalendarDays, MapPin } from "lucide-react";

import { Chart } from "@/components/Chart/Chart";
import { priceSeries } from "@/features/workbench/mock";

import { buildPriceTrendOption, buildSparkOption } from "./chartOptions";
import styles from "./PriceTrendPage.module.scss";
import block from "../workbench/page-blocks.module.scss";

const PRICE_TABS = ["产地行情", "农资价格", "糖价"] as const;

/** 市场洞察 · 价格趋势：三类时序切换 + ECharts 折线 + 涨跌统计侧栏（设计稿 02）。mock 数据。 */
export function PriceTrendPage() {
  const locals = priceSeries.map((d) => d.local);
  const first = locals[0] ?? 0;
  const last = locals[locals.length - 1] ?? 0;
  const change = first > 0 ? (((last - first) / first) * 100).toFixed(1) : "0.0";

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <div className={styles.seg}>
          {PRICE_TABS.map((tab, i) => (
            <button type="button" key={tab} className={i === 0 ? styles.segOn : styles.segOff}>
              {tab}
            </button>
          ))}
        </div>
        <div className={styles.filters}>
          <button type="button" className={styles.filterItem}>
            <CalendarDays size={13} /> 近 30 天
          </button>
          <button type="button" className={styles.filterItem}>
            <MapPin size={13} /> 山东 · 烟台
          </button>
          <button type="button" className={styles.filterItem}>红富士 80#</button>
        </div>
        <button type="button" className={styles.exportBtn}>导出</button>
      </div>

      <div className={styles.grid}>
        <div className={`${block.card} ${styles.chartBox}`}>
          <div className={styles.chartHead}>
            <h3>红富士 80# 产地价（元/斤）</h3>
          </div>
          <Chart option={buildPriceTrendOption(priceSeries)} height={330} />
        </div>

        <div className={styles.statSide}>
          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>30 日涨跌幅</div>
            <div className={`${styles.statVal} ${block.numUp}`}>{change}<small> %</small></div>
            <div className={styles.statSub}>低点 4.48 · 高点 4.82 元/斤</div>
            <Chart option={buildSparkOption(locals, "#F53F3F")} height={34} />
          </div>
          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>糖价（白糖 现货）</div>
            <div className={styles.statVal}>5,680<small> 元/吨</small></div>
            <div className={styles.statSub}>周环比 <span className={block.numDown}>0.9%</span> · 波动平稳</div>
            <Chart
              option={buildSparkOption([5680, 5682, 5679, 5678, 5676, 5674, 5675, 5680], "#86909C")}
              height={34}
            />
          </div>
          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>关注农资 · 复合肥 45%</div>
            <div className={styles.statVal} style={{ color: "#B47700" }}>2,850<small> 元/吨</small></div>
            <div className={styles.statSub}>
              备肥窗口提示：<b style={{ color: "#B47700" }}>12 月中旬前入库更优</b>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
