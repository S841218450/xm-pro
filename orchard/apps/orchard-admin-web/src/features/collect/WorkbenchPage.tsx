/* # guard: allow-FE-004 已拆出 workbenchData/运行抽屉/记录区，剩余为页面组装，暂不再拆 */
import { Button, Select, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { RotateCcw } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { Chart } from "@/components/Chart/Chart";
import { StatusPill, type PillTone } from "@/components/ui";
import { listRuns } from "@/features/insight/collect-plans/services";
import type { RunOut } from "@/features/insight/collect-plans/types";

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
  partial_failed: "warning",
  failed: "danger",
  canceled: "neutral",
};

const RUN_LABEL: Record<string, string> = {
  pending: "排队中",
  running: "运行中",
  succeeded: "成功",
  partial_failed: "部分成功",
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

/** 采集工作台：生产看板版式（hero 首卡 + 左主区 + 右轨），真实接口驱动。 */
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

  const abnormalWorkers = workers.filter(
    (item) => item.status === "故障" || item.status === "限流冷却",
  ).length;
  const topAlert = alerts[0];
  const restAlerts = alerts.slice(1);

  const todayStats = overview?.today ?? {
    runs: 0,
    succeeded: 0,
    partial: 0,
    failed: 0,
    running: 0,
  };
  const segs = [
    { label: "成功", value: todayStats.succeeded, cls: styles.segOk ?? "" },
    { label: "部分成功", value: todayStats.partial, cls: styles.segRun ?? "" },
    { label: "失败", value: todayStats.failed, cls: styles.segFail ?? "" },
    { label: "进行中", value: todayStats.running, cls: styles.segRun ?? "" },
  ].filter((seg) => seg.value > 0);
  const healthWord = !overview
    ? overviewReq.error
      ? "监控不可用"
      : "状态加载中"
    : !overview.enabled
      ? "采集已关闭"
      : topAlert?.level === "P0"
        ? "有告警待处理"
        : abnormalWorkers > 0
          ? "部分源限流"
          : "采集运行正常";

  const readouts = [
    {
      label: "今日任务",
      value: todayStats.runs,
      unit: "条",
      note: `成功 ${todayStats.succeeded} · 部分 ${todayStats.partial} · 失败 ${todayStats.failed}`,
    },
    {
      label: "今日运行中",
      value: todayStats.running,
      unit: "条",
      note: "排队与执行中的任务",
    },
    {
      label: "近 7 日成功率",
      value:
        overview && overview.week.runs > 0
          ? Math.round((overview.week.succeeded / overview.week.runs) * 100)
          : 0,
      unit: "%",
      note: `近 7 日任务 ${overview?.week.runs ?? 0} 条`,
    },
    {
      label: "冷却 / 停用源",
      value: (overview?.cooldowns.length ?? 0) + (overview?.disabled_collectors.length ?? 0),
      unit: "个",
      note: `冷却 ${overview?.cooldowns.length ?? 0} · 登录待处理 ${overview?.login_holds.length ?? 0} · 停用 ${overview?.disabled_collectors.length ?? 0}`,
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

  const today = dayjs();

  return (
    <div className={styles.page}>
      {/* 首卡：日期 / 今日任务状态带 / 读数 / 警示行 */}
      <section className={`${styles.card} ${styles.hero}`}>
        <div className={styles.heroTop}>
          <div>
            <div className={styles.eyebrow}>采集工作台</div>
            <h2 className={styles.heroTitle}>
              {today.format("M 月 D 日")}
              <small>{healthWord}</small>
            </h2>
          </div>
          <div className={styles.heroSide}>
            <span>{workers.length} 个采集器</span>
            <span>近 7 日任务 {overview?.week.runs ?? 0} 条</span>
          </div>
        </div>

        <div
          className={styles.statusBar}
          role="img"
          aria-label={`今日任务构成：成功 ${todayStats.succeeded}，部分成功 ${todayStats.partial}，失败 ${todayStats.failed}，进行中 ${todayStats.running}`}
        >
          {segs.length > 0 ? (
            segs.map((seg) => (
              <div
                key={seg.label}
                className={`${styles.seg} ${seg.cls}`}
                style={{ flex: `${seg.value} 1 0` }}
                title={`${seg.label} ${seg.value}`}
              />
            ))
          ) : (
            <div className={`${styles.seg} ${styles.segIdle}`} />
          )}
        </div>
        <div className={styles.statusLegend} aria-hidden="true">
          <span className={styles.statusKey}>
            <i className={`${styles.statusSwatch} ${styles.segOk}`} />
            成功 {todayStats.succeeded}
          </span>
          <span className={styles.statusKey}>
            <i className={`${styles.statusSwatch} ${styles.segFail}`} />
            失败 {todayStats.failed}
          </span>
          <span className={styles.statusKey}>
            <i className={`${styles.statusSwatch} ${styles.segRun}`} />
            进行中 {todayStats.running}
          </span>
        </div>

        <div className={styles.readouts}>
          {readouts.map((item) => (
            <div key={item.label}>
              <div className={styles.readoutLabel}>{item.label}</div>
              <div className={styles.readoutValue}>
                {item.value}
                <small>{item.unit}</small>
              </div>
              <div className={styles.readoutNote}>{item.note}</div>
            </div>
          ))}
        </div>

        {topAlert ? (
          <p
            className={`${styles.warnLine} ${styles.warnLineClickable}`}
            onClick={() => navigate("/collect/tasks")}
          >
            <span
              className={`${styles.warnDot} ${topAlert.level === "P0" ? styles.warnDotDanger : ""}`}
              aria-hidden="true"
            />
            <span>
              <strong>{topAlert.title}</strong>：{topAlert.detail}点击可前往任务与记录。
            </span>
          </p>
        ) : null}
      </section>

      <div className={styles.bWrap}>
        {/* 左主区 */}
        <div className={styles.bMain}>
          {overviewReq.error && (
            <p className={styles.paramHint}>
              监控总览接口超时：读数、状态带与采集器状态暂不可用；趋势、漏斗与任务成功率仍按最近运行记录展示。
            </p>
          )}

          <div className={styles.bCharts}>
            <section className={styles.card}>
              <div className={styles.cardHead}>
                <h3 className={styles.cardTitle}>采集量与入库量趋势</h3>
                <span className={styles.cardMeta}>最近 {runs.length} 条任务 · 按日聚合</span>
              </div>
              <div className={styles.chartPad}>
                <Chart option={buildCollectTrendOption(trend)} height={236} />
              </div>
            </section>

            <section className={styles.card}>
              <div className={styles.cardHead}>
                <h3 className={styles.cardTitle}>告警动态</h3>
                {alerts.length > 0 ? (
                  <span
                    className={styles.cardLink}
                    onClick={() => navigate("/collect/tasks")}
                  >
                    查看任务 →
                  </span>
                ) : (
                  <span className={styles.cardMeta}>暂无告警</span>
                )}
              </div>
              <div className={styles.alertBody}>
                {topAlert ? (
                  <>
                    <div
                      className={`${styles.alertLead} ${
                        topAlert.level === "P0"
                          ? styles.alertLeadP0
                          : topAlert.level === "P1"
                            ? styles.alertLeadP1
                            : styles.alertLeadP2
                      }`}
                    >
                      <div className={styles.alertLeadTop}>
                        <StatusPill tone={ALERT_TONE[topAlert.level]}>{topAlert.level}</StatusPill>
                        <span className={styles.alertLeadTitle}>{topAlert.title}</span>
                        <span className={styles.alertLeadTime}>{topAlert.time}</span>
                      </div>
                      <div className={styles.alertLeadDesc}>{topAlert.detail}</div>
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
            </section>
          </div>

          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h3 className={styles.cardTitle}>近期任务</h3>
              <span className={styles.cardLink} onClick={() => navigate("/collect/tasks")}>
                查看全部 →
              </span>
            </div>
            <div className={styles.cardBodyFlush}>
              <Table
                rowKey="id"
                size="small"
                loading={runsReq.loading}
                columns={taskColumns}
                data={runs.slice(0, 6)}
                pagination={false}
              />
            </div>
          </section>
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

          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h3 className={styles.cardTitle}>任务成功率</h3>
              <span className={styles.cardMeta}>最近 {runs.length} 条任务</span>
            </div>
            <div className={styles.chartPad}>
              <Chart option={buildHitRateOption(successRate, "任务成功率")} height={150} />
              <p className={styles.rateTip}>低于 80% 的日期需排查失败任务</p>
            </div>
          </section>

          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h3 className={styles.cardTitle}>今日各源入库</h3>
            </div>
            <div className={styles.chartPad}>
              <Chart option={buildSourceBarOption(sourceToday)} height={132} />
            </div>
          </section>

          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h3 className={styles.cardTitle}>采集器状态</h3>
              <span className={styles.cardMeta}>{abnormalWorkers} 异常</span>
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
          </section>
        </div>
      </div>
    </div>
  );
}
