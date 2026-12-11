import { Button, Empty, Select, Spin } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { CalendarDays, PenLine } from "lucide-react";
import { useMemo, useState } from "react";

import { Chart } from "@/components/Chart/Chart";

import { buildLivePriceOption, buildSparkOption } from "./chartOptions";
import { PriceManualDrawer } from "./PriceManualDrawer";
import styles from "./PriceTrendPage.module.scss";
import block from "../workbench/page-blocks.module.scss";
import { getPriceSeries, listPriceVarieties } from "./services";

const DAY_OPTIONS = [
  { label: "近 30 天", value: 30 },
  { label: "近 90 天", value: 90 },
  { label: "近 1 年", value: 365 },
];

/** 市场洞察 · 价格趋势：产地行情接真实时序（农资/糖价未接入，明确标注）。 */
export function PriceTrendPage() {
  const [days, setDays] = useState(90);
  const [picked, setPicked] = useState<string>();
  const [manualOpen, setManualOpen] = useState(false);

  const { data: varieties, loading: loadingVarieties, refresh: refreshVarieties } = useRequest(() =>
    listPriceVarieties({ days })
  );
  // 不写 useEffect 兜底：派生值 = 用户选的 || 列表第一个（默认选中最新有数据的品种）
  const variety = picked ?? varieties?.[0]?.variety;

  const { data: series, loading, refresh: refreshSeries } = useRequest(
    () => getPriceSeries({ variety, days }),
    { refreshDeps: [variety, days], ready: Boolean(variety) }
  );

  const points = useMemo(
    () =>
      (series?.points ?? []).map((p) => ({
        date: dayjs(p.sample_at).format("MM-DD"),
        value: Number(p.price),
      })),
    [series]
  );
  const values = points.map((p) => p.value);
  const summary = series?.summary;
  const unit = series?.unit ?? "";

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <div className={styles.seg}>
          <button type="button" className={styles.segOn}>
            产地行情
          </button>
          <button type="button" className={styles.segOff} disabled title="尚未接入采集器">
            农资价格
          </button>
          <button type="button" className={styles.segOff} disabled title="尚未接入采集器">
            糖价
          </button>
        </div>
        <div className={styles.filters}>
          <Select
            size="small"
            style={{ width: 130 }}
            value={days}
            options={DAY_OPTIONS}
            onChange={(value) => setDays(Number(value))}
            prefix={<CalendarDays size={13} />}
          />
          <Select
            size="small"
            style={{ width: 160 }}
            placeholder={loadingVarieties ? "加载品种…" : "选择品种"}
            value={variety}
            options={(varieties ?? []).map((item) => ({
              label: `${item.variety}（${item.samples} 条）`,
              value: item.variety,
            }))}
            onChange={(value) => setPicked(String(value))}
            allowClear
          />
        </div>
        <Button
          size="small"
          icon={<PenLine size={13} />}
          style={{ marginLeft: "auto" }}
          onClick={() => setManualOpen(true)}
        >
          手工录入
        </Button>
      </div>

      <div className={styles.grid}>
        <div className={`${block.card} ${styles.chartBox}`}>
          <div className={styles.chartHead}>
            <h3>
              {variety ? `${variety} 产地价${unit ? `（${unit}）` : ""}` : "产地行情"}
            </h3>
            <span className={styles.statSub}>
              数据来源：惠农网产地行情（卖家挂牌价）
            </span>
          </div>
          {loading ? (
            <Spin style={{ padding: "120px 0", width: "100%" }} />
          ) : points.length === 0 ? (
            <Empty
              style={{ padding: "60px 0" }}
              description="还没有价格数据：去「采集计划」建一个惠农网计划并触发一轮"
            />
          ) : (
            <Chart
              option={buildLivePriceOption(points, `${variety} 产地价`)}
              height={330}
            />
          )}
        </div>

        <div className={styles.statSide}>
          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>区间涨跌幅</div>
            <div
              className={`${styles.statVal} ${
                (summary?.change_pct ?? 0) >= 0 ? block.numUp : block.numDown
              }`}
            >
              {summary?.change_pct === null || summary?.change_pct === undefined
                ? "—"
                : summary.change_pct.toFixed(1)}
              <small> %</small>
            </div>
            <div className={styles.statSub}>
              低点 {summary?.min_price ?? "—"} · 高点 {summary?.max_price ?? "—"} {unit}
            </div>
            {values.length > 0 && (
              <Chart
                option={buildSparkOption(
                  values,
                  (summary?.change_pct ?? 0) >= 0 ? "#F53F3F" : "#00B42A"
                )}
                height={34}
              />
            )}
          </div>

          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>样本数</div>
            <div className={styles.statVal}>
              {summary?.count ?? 0}
              <small> 条</small>
            </div>
            <div className={styles.statSub}>
              最近采样
              {series?.points.length ? dayjs(series.points[series.points.length - 1]?.sample_at).format("MM-DD") : "—"}
              · 最新价 {summary?.latest_price ?? "—"} {unit}
            </div>
          </div>

          <div className={`${block.card} ${styles.statCell}`}>
            <div className={styles.statLabel}>农资 / 糖价</div>
            <div className={styles.statVal} style={{ fontSize: 15 }}>
              尚未接入
            </div>
            <div className={styles.statSub}>
              需要新增农资电商采集器（浏览器兜底），当前仅产地行情有真实数据
            </div>
          </div>
        </div>
      </div>

      <PriceManualDrawer
        visible={manualOpen}
        onClose={() => setManualOpen(false)}
        onSaved={() => {
          refreshVarieties();
          refreshSeries();
        }}
      />
    </div>
  );
}
