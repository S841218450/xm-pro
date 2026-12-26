/* # guard: allow-FE-004 已拆出 workbenchData/运行抽屉/记录区，剩余为页面组装，暂不再拆 */
import { Button, Select, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { AlertTriangle, Bell, RotateCcw, ShieldAlert } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { Chart } from "@/components/Chart/Chart";
import { StatusPill, type PillTone } from "@/components/ui";
import { listRuns } from "@/features/insight/collect-plans/services";
import type { RunOut } from "@/features/insight/collect-plans/types";
import block from "@/features/workbench/page-blocks.module.scss";

import { buildCollectTrendOption, buildHitRateOption, buildSourceBarOption } from "./chartOptions";
import { FunnelCard } from "./components/FunnelCard";
import { getMonitorOverview, getWorkbenchAlerts, getWorkbenchFunnel, triggerCollector } from "./services";
import type { FunnelWindow } from "./mock";
import styles from "./collect.module.scss";
import {
  aggregateSourceToday,
  aggregateSuccessRate,
  aggregateTrend,
  buildWorkerHealths,
  runStat,
  toFunnelData,
  toWorkbenchAlerts,
  type WorkerStatus,
} from "./workbenchData";

const WINDOW_DAYS: Record<FunnelWindow, number> = { "24h": 1, "7d": 7, "30d": 30 };

const WORKER_TONE: Record<WorkerStatus, PillTone> = {
  正常: "success",
  限流冷却: "warning",
  故障: "danger",
  停用: "neutral",
};

const WORKER_DOT: Record<WorkerStatus, string> = {
  正常: styles.dotOk ?? "",
  限流冷却: styles.dotWarn ?? "",
  故障: styles.dotErr ?? "",
  停用: styles.dotOff ?? "",
};

const RUN_TONE: Record<string, PillTone> = {
  pending: "neutral",
  running: "primary",
  succeeded: "success",
  failed: "danger",
  canceled: "neutral",
};

const RUN_LABEL: Record<string, string> = {
  pending: "排队中",
  running: "运行中",
  succeeded: "成功",
  failed: "失败",
  canceled: "已取消",
};

const ALERT_TONE: Record<"P0" | "P1" | "P2", PillTone> = {
  P0: "danger",
  P1: "warning",
  P2: "neutral",
};

function durationText(run: RunOut): string {
  if (!run.finished_at) return "-";
  const ms = dayjs(run.finished_at).diff(dayjs(run.created_at));
  return ms > 0 ? `${(ms / 1000).toFixed(1)}s` : "-";
}

/** 采集工作台（版 B 驾驶舱）：监控总览 + 最近运行记录聚合，真实接口驱动。 */
export function WorkbenchPage() {
  const navigate = useNavigate();
  const { message, modal } = useArcoFeedback();
  const [win, setWin] = useState<FunnelWindow>("7d");

  const overviewReq = useRequest(getMonitorOverview);
  const runsReq = useRequest(() => listRuns({ page: 1, page_size: 100 }));
  const funnelReq = useRequest(() => getWorkbenchFunnel(WINDOW_DAYS[win]), {
    refreshDeps: [win],
  });
  const alertsReq = useRequest(getWorkbenchAlerts);

  const { runAsync: rerun, loading: rerunning } = useRequest(triggerCollector, {
    manual: true,
  });

  const overview = overviewReq.data;
  const runs = useMemo(() => runsReq.data?.list ?? [], [runsReq.data]);

  const names = useMemo(
    () => new Map((overview?.channels ?? []).map((item) => [item.collector_code, item.name])),
    [overview],
  );
  const alerts = useMemo(
    () => toWorkbenchAlerts(alertsReq.data?.items ?? [], overview),
    [alertsReq.data, overview],
  );
  const trend = useMemo(() => aggregateTrend(runs), [runs]);
  const successRate = useMemo(() => aggregateSuccessRate(runs), [runs]);
  const sourceToday = useMemo(
    () => (overview ? aggregateSourceToday(runs, overview) : []),
    [runs, overview],
  );
  const funnel = useMemo(() => toFunnelData(funnelReq.data, win), [funnelReq.data, win]);
  const workers = useMemo(
    () => (overview ? buildWorkerHealths(runs, overview) : []),
    [runs, overview],
  );

  const alertCount = alerts.reduce(
    (acc, item) => ({ ...acc, [item.level]: (acc[item.level] ?? 0) + 1 }),
    {} as Record<string, number>,
  );
  const abnormalWorkers = workers.filter(
    (item) => item.status === "故障" || item.status === "限流冷却",
  ).length;
  const topAlert = alerts[0];
  const restAlerts = alerts.slice(1);

  const kpiItems = [
    {
      label: "今日任务",
      value: overview?.today.runs ?? 0,
      unit: "条",
      sub: `成功 ${overview?.today.succeeded ?? 0} · 失败 ${overview?.today.failed ?? 0}`,
    },
    {
      label: "今日运行中",
      value: overview?.today.running ?? 0,
      unit: "条",
      sub: "排队与执行中的任务",
    },
    {
      label: "近 7 日成功率",
      value:
        overview && overview.week.runs > 0
          ? Math.round((overview.week.succeeded / overview.week.runs) * 100)
          : 0,
      unit: "%",
      sub: `近 7 日任务 ${overview?.week.runs ?? 0} 条`,
    },
    {
      label: "冷却 / 停用源",
      value: (overview?.cooldowns.length ?? 0) + (overview?.disabled_collectors.length ?? 0),
      unit: "个",
      sub: `冷却 ${overview?.cooldowns.length ?? 0} · 停用 ${overview?.disabled_collectors.length ?? 0}`,
    },
  ];

  function handleRerun(run: RunOut) {
    if (!run.scope_key) {
      message.warning?.("该任务没有采集器标识，无法重跑");
      return;
    }
    const source = names.get(run.scope_key) ?? run.scope_key;
    modal.confirm?.({
      title: "重跑采集",
      content: `立即对「${source}」重新执行一轮采集？平台冷却中会被跳过。`,
      okText: "重跑",
      onOk: async () => {
        try {
          const result = await rerun(run.scope_key ?? "");
          if (result.run_ids.length === 0) {
            message.warning?.(`${source} 处于冷却中，本轮未入队`);
          } else {
            message.success?.(`已入队 ${result.run_ids.length} 条采集任务`);
          }
          void runsReq.refresh();
          void overviewReq.refresh();
          void funnelReq.refresh();
          void alertsReq.refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "重跑失败");
        }
      },
    });
  }

  const taskColumns: TableProps<RunOut>["columns"] = [
    {
      title: "任务号",
      dataIndex: "id",
      width: 126,
      render: (value: string) => <span className={styles.mono}>{value}</span>,
    },
    {
      title: "采集器",
      dataIndex: "scope_key",
      width: 150,
      render: (value: string | null) => (value ? (names.get(value) ?? value) : "-"),
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (value: string) => (
        <StatusPill tone={RUN_TONE[value] ?? "neutral"}>
          {RUN_LABEL[value] ?? value}
        </StatusPill>
      ),
    },
    {
      title: "抓取/新增/落库",
      dataIndex: "stats",
      width: 138,
      render: (_: unknown, run: RunOut) =>
        `${runStat(run, "fetched")} / ${runStat(run, "new")} / ${runStat(run, "persisted")}`,
    },
    {
      title: "耗时",
      dataIndex: "duration",
      width: 70,
      render: (_: unknown, run: RunOut) => durationText(run),
    },
    {
      title: "入队",
      dataIndex: "created_at",
      width: 96,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
    {
      title: "",
      dataIndex: "op",
      width: 70,
      render: (_: unknown, run: RunOut) => (
        <Button
          size="mini"
          icon={<RotateCcw size={12} />}
          loading={rerunning}
          disabled={!run.scope_key}
          onClick={() => handleRerun(run)}
        >
          重跑
        </Button>
      ),
    },
  ];

  return (
    <div className={styles.bWrap}>
      {/* 左主区 */}
      <div className={styles.bMain}>
        {overviewReq.error && (
          <p className={styles.paramHint}>
            监控总览接口超时：KPI、告警与采集器状态暂不可用；趋势、漏斗与任务成功率仍按最近运行记录展示。
          </p>
        )}
        <div className={styles.bKpis}>
          {kpiItems.map((k) => (
            <div key={k.label} className={`${block.card} ${block.kpi}`}>
              <div className={block.kpiLabel}>{k.label}</div>
              <div className={block.kpiValue}>
                {k.value}
                {k.unit && <small>{k.unit}</small>}
              </div>
              <div className={block.kpiTrend}>
                <span className={styles.kpiSub}>{k.sub}</span>
              </div>
            </div>
          ))}
        </div>

        <div className={styles.bCharts}>
          <div className={block.card}>
            <div className={block.cardHeader}>
              <h3>采集量与入库量趋势</h3>
              <span className={styles.cardSub}>
                最近 {runs.length} 条任务 · 按日聚合
              </span>
            </div>
            <div className={styles.chartPad}>
              <Chart option={buildCollectTrendOption(trend)} height={236} />
            </div>
          </div>

          <div className={block.card}>
            <div className={block.cardHeader}>
              <h3>
                <span className={styles.headIcon}>
                  <Bell size={14} />
                </span>
                告警动态
              </h3>
              <span className={styles.cardSub}>
                {alerts.length > 0
                  ? `P0×${alertCount.P0 ?? 0} · P1×${alertCount.P1 ?? 0} · P2×${alertCount.P2 ?? 0}`
                  : "暂无告警"}
              </span>
            </div>
            <div className={styles.alertBody}>
              <div className={styles.glowField} />
              {topAlert ? (
                <>
                  <div
                    className={`${styles.glassAlert} ${
                      topAlert.level === "P0"
                        ? styles.glassP0
                        : topAlert.level === "P1"
                          ? styles.glassP1
                          : ""
                    }`}
                  >
                    <div className={styles.glassTop}>
                      <StatusPill tone={ALERT_TONE[topAlert.level]}>{topAlert.level}</StatusPill>
                      <span className={styles.glassTitle}>{topAlert.title}</span>
                      <span className={styles.glassTime}>{topAlert.time}</span>
                    </div>
                    <div className={styles.glassDesc}>{topAlert.detail}</div>
                    <div className={styles.glassOps}>
                      <Button
                        size="mini"
                        type="primary"
                        status={topAlert.level === "P0" ? "danger" : "default"}
                        onClick={() => navigate("/collect/tasks")}
                      >
                        查看任务
                      </Button>
                    </div>
                  </div>
                  <div className={styles.tlList}>
                    {restAlerts.map((item) => (
                      <div key={item.id} className={styles.tlRow}>
                        <span className={styles.tlTime}>{item.time}</span>
                        <span className={styles.tlText}>
                          <StatusPill tone={ALERT_TONE[item.level]}>{item.level}</StatusPill>{" "}
                          {item.title} <small>· {item.detail}</small>
                        </span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <StatusPill tone="success" dot>
                  暂无告警，采集运行正常
                </StatusPill>
              )}
            </div>
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>
              <span className={styles.headIcon}>
                <AlertTriangle size={14} />
              </span>
              近期任务
            </h3>
            <span className={styles.cardLink} onClick={() => navigate("/collect/tasks")}>
              查看全部 →
            </span>
          </div>
          <div className={styles.chartPad}>
            <Table
              rowKey="id"
              size="small"
              loading={runsReq.loading}
              columns={taskColumns}
              data={runs.slice(0, 6)}
              pagination={false}
            />
          </div>
        </div>
      </div>

      {/* 右轨：漏斗 / 成功率 / 产量 / 采集器状态 */}
      <div className={styles.bRail}>
        <FunnelCard
          title="清洗漏斗"
          data={funnel}
          detailHint="汇总漏斗不提供逐条明细；单条任务的原始行请在「采集任务与记录」详情中查看。"
          extra={
            <Select
              size="mini"
              value={win}
              style={{ width: 84 }}
              onChange={(value) => setWin(value as FunnelWindow)}
              options={[
                { label: "24 小时", value: "24h" },
                { label: "7 日", value: "7d" },
                { label: "30 日", value: "30d" },
              ]}
            />
          }
        />

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>
              <span className={styles.headIcon}>
                <ShieldAlert size={14} />
              </span>
              任务成功率
            </h3>
            <span className={styles.cardSub}>最近 {runs.length} 条任务</span>
          </div>
          <div className={styles.chartPad}>
            <Chart option={buildHitRateOption(successRate, "任务成功率")} height={150} />
            <p className={styles.rateTip}>低于 80% 的日期需排查失败任务</p>
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>今日各源入库</h3>
          </div>
          <div className={styles.chartPad}>
            <Chart option={buildSourceBarOption(sourceToday)} height={132} />
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>采集器状态</h3>
            <span className={styles.cardSub}>{abnormalWorkers} 异常</span>
          </div>
          <div className={styles.srcList}>
            {workers.map((worker) => (
              <div
                key={worker.id}
                className={styles.srcRow}
                onClick={() => navigate("/collect/tasks")}
              >
                <span className={`${styles.srcDot} ${WORKER_DOT[worker.status]}`} />
                <span className={styles.srcName}>{worker.name}</span>
                <span className={styles.srcMeta}>
                  <StatusPill tone={WORKER_TONE[worker.status]}>{worker.status}</StatusPill>
                  <span className={styles.num}>
                    今日 {worker.todayCount} · {worker.successRate}%
                  </span>
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
