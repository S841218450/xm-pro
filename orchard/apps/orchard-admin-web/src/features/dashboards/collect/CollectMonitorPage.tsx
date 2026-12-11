import { Button, Card, Empty, Pagination, Switch, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { Play, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import styles from "./CollectMonitorPage.module.scss";
import {
  getMonitorOverview,
  listMonitorRuns,
  listRunStatuses,
  triggerCollector,
  updateSwitches,
} from "./services";
import type { CollectSwitches, MonitorChannel, MonitorRun, RunStatusItem } from "./types";

const PAGE_SIZE = 10;

const STATUS_META: Record<string, { label: string; chip: string }> = {
  pending: { label: "排队中", chip: block.chipGray ?? "" },
  running: { label: "运行中", chip: block.chipBlue ?? "" },
  succeeded: { label: "成功", chip: block.chipGreen ?? "" },
  failed: { label: "失败", chip: block.chipRed ?? "" },
  canceled: { label: "已取消", chip: block.chipGray ?? "" },
};

/** 轮询阶梯（毫秒）：3s → 5s → 8s → 13s → 20s，上限 30s。 */
const POLL_STEPS: readonly number[] = [3000, 5000, 8000, 13000, 20000];
const POLL_MAX_DELAY = 30000;
/** 抖动系数在模块加载时定一次：多标签页不同步打接口（不在 render 里调随机）。 */
const POLL_JITTER = 0.85 + Math.random() * 0.3;

function cooldownText(seconds: number): string {
  if (seconds >= 3600) return `${Math.ceil(seconds / 3600)} 小时`;
  return `${Math.max(1, Math.ceil(seconds / 60))} 分钟`;
}

function statsText(run: MonitorRun): string {
  const stats = run.stats;
  if (!stats) return "-";
  return `抓取 ${stats.fetched ?? 0} · 新增 ${stats.new ?? 0} · 落库 ${stats.persisted ?? 0}`;
}

/** 数据展示 · 采集监控：开关、手动触发与 job_run 运行记录（真实数据）。 */
export function CollectMonitorPage() {
  const { message, modal } = useArcoFeedback();
  const [page, setPage] = useState(1);

  const {
    data: overview,
    loading: overviewLoading,
    refresh: refreshOverview,
  } = useRequest(getMonitorOverview, {
    onError: (error) =>
      message.error?.(error instanceof Error ? error.message : "加载采集监控失败"),
  });
  const {
    data: runs,
    loading: runsLoading,
    refresh: refreshRuns,
  } = useRequest(() => listMonitorRuns({ page, page_size: PAGE_SIZE }), {
    refreshDeps: [page],
  });

  const { loading: saving, runAsync: saveSwitches } = useRequest(updateSwitches, {
    manual: true,
  });
  const { loading: triggering, runAsync: runTrigger } = useRequest(triggerCollector, {
    manual: true,
  });

  const runRows = useMemo(() => runs?.list ?? [], [runs]);
  const activeIds = useMemo(
    () =>
      runRows
        .filter((row) => row.status === "pending" || row.status === "running")
        .map((row) => row.id),
    [runRows],
  );
  const activeKey = activeIds.join(",");
  // 档位跟着「活动集合」走：集合一变自动回到第一档（纯派生，不用 effect 重置）
  const [poll, setPoll] = useState<{ key: string; step: number }>({ key: activeKey, step: 0 });
  const pollStep = poll.key === activeKey ? poll.step : 0;
  const pollDelay = POLL_STEPS[Math.min(pollStep, POLL_STEPS.length - 1)] ?? POLL_MAX_DELAY;
  const pollAbort = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    pollAbort.current = controller;
    return () => {
      controller.abort();
      pollAbort.current = null;
    };
  }, []);
  const { data: liveStatuses } = useRequest(
    () => listRunStatuses(activeIds, pollAbort.current?.signal),
    {
      refreshDeps: [activeKey],
      pollingInterval: activeIds.length > 0 ? Math.round(pollDelay * POLL_JITTER) : undefined,
      pollingWhenHidden: false,
      onSuccess: () =>
        setPoll((prev) => ({
          key: activeKey,
          step: (prev.key === activeKey ? prev.step : 0) + 1,
        })),
      onError: () =>
        setPoll((prev) => ({
          key: activeKey,
          step: Math.min((prev.key === activeKey ? prev.step : 0) + 2, POLL_STEPS.length - 1),
        })),
    }
  );
  const statusById = useMemo<Map<string, RunStatusItem>>(
    () => new Map((liveStatuses ?? []).map((item) => [item.id, item])),
    [liveStatuses],
  );
  // 全部进入终态时刷新整表与总览，补齐统计/冷却
  const prevActive = useRef<string[]>([]);
  useEffect(() => {
    if (prevActive.current.length > 0 && activeIds.length === 0) {
      refreshRuns();
      refreshOverview();
    }
    prevActive.current = activeIds;
  }, [activeIds, refreshRuns, refreshOverview]);

  const mergedRuns = useMemo(
    () =>
      runRows.map((row) => {
        const live = statusById.get(row.id);
        return live
          ? { ...row, status: live.status, attempts: live.attempts, finished_at: live.finished_at }
          : row;
      }),
    [runRows, statusById],
  );
  const channelNames = useMemo(
    () => new Map((overview?.channels ?? []).map((ch) => [ch.collector_code, ch.name])),
    [overview]
  );
  const cooldownByCode = useMemo(
    () => new Map((overview?.cooldowns ?? []).map((item) => [item.collector_code, item.seconds_left])),
    [overview]
  );
  const disabledCodes = overview?.disabled_collectors ?? [];
  const weekRate =
    overview && overview.week.runs > 0
      ? Math.round((overview.week.succeeded / overview.week.runs) * 100)
      : null;

  async function persistSwitches(next: CollectSwitches) {
    try {
      await saveSwitches(next);
      message.success?.("采集开关已保存");
      refreshOverview();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存采集开关失败");
    }
  }

  function toggleGlobal(next: boolean) {
    void persistSwitches({ enabled: next, disabled_collectors: disabledCodes });
  }

  function toggleChannel(channel: MonitorChannel, next: boolean) {
    const rest = disabledCodes.filter((code) => code !== channel.collector_code);
    void persistSwitches({
      enabled: overview?.enabled ?? true,
      disabled_collectors: next ? rest : [...rest, channel.collector_code],
    });
  }

  function confirmTrigger(channel: MonitorChannel) {
    modal.confirm?.({
      title: "手动触发采集",
      content: `立即执行一轮「${channel.name}」？手动触发不绕平台冷却。`,
      okText: "触发",
      onOk: async () => {
        try {
          const result = await runTrigger(channel.collector_code);
          const count = result.run_ids.length;
          message.success?.(
            count > 0 ? `已入队 ${count} 条任务` : "没有可触发的子任务（检查采集计划）"
          );
          refreshRuns();
          refreshOverview();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "触发失败");
        }
      },
    });
  }

  const columns: TableProps<MonitorRun>["columns"] = [
    {
      title: "时间",
      dataIndex: "created_at",
      width: 130,
      render: (value: string) => dayjs(value).format("MM-DD HH:mm"),
    },
    {
      title: "采集器",
      dataIndex: "scope_key",
      width: 160,
      render: (value: string | null) => (value ? channelNames.get(value) ?? value : "-"),
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (_: unknown, record: MonitorRun) => {
        const meta = STATUS_META[record.status] ?? {
          label: record.status,
          chip: block.chipGray ?? "",
        };
        return <span className={`${block.chip} ${meta.chip}`}>{meta.label}</span>;
      },
    },
    {
      title: "耗时",
      dataIndex: "finished_at",
      width: 80,
      render: (_: unknown, record: MonitorRun) =>
        record.finished_at
          ? `${(dayjs(record.finished_at).diff(dayjs(record.created_at)) / 1000).toFixed(1)}s`
          : "-",
    },
    { title: "统计", dataIndex: "stats", render: (_: unknown, record: MonitorRun) => statsText(record) },
    {
      title: "错误摘要",
      dataIndex: "error",
      render: (value: string | null) =>
        value ? (
          <span className={styles.errorText} title={value}>
            {value}
          </span>
        ) : (
          "-"
        ),
    },
  ];

  return (
    <div className={styles.page}>
      <div className={styles.statusRow}>
        <Card className={styles.statusCard} loading={overviewLoading && !overview}>
          <div className={styles.statusLabel}>今日任务</div>
          <div className={`${block.kpiValue} ${styles.statusVal}`}>
            {overview?.today.runs ?? 0}
            <small> 轮</small>
          </div>
          <div className={styles.statusSub}>
            成功 {overview?.today.succeeded ?? 0} · 失败 {overview?.today.failed ?? 0}
            {overview?.today.running ? ` · 进行中 ${overview.today.running}` : ""}
          </div>
        </Card>
        <Card className={styles.statusCard} loading={overviewLoading && !overview}>
          <div className={styles.statusLabel}>近 7 日成功率</div>
          <div className={`${block.kpiValue} ${styles.statusVal}`}>
            {weekRate === null ? "—" : weekRate}
            {weekRate === null ? null : <small>%</small>}
          </div>
          <div className={styles.statusSub}>
            共 {overview?.week.runs ?? 0} 轮 · 成功 {overview?.week.succeeded ?? 0}
          </div>
        </Card>
        <Card className={styles.statusCard} loading={overviewLoading && !overview}>
          <div className={styles.statusLabel}>熔断 / 冷却</div>
          <div className={styles.statusValRow}>
            {overview && overview.cooldowns.length > 0 ? (
              <>
                <span className={`${block.chip} ${block.chipAmber}`}>冷却中</span>
                <small className={styles.statusSub}>
                  {overview.cooldowns
                    .map(
                      (item) =>
                        `${channelNames.get(item.collector_code) ?? item.collector_code} ${cooldownText(item.seconds_left)}`
                    )
                    .join("；")}
                </small>
              </>
            ) : (
              <>
                <span className={`${block.chip} ${block.chipGreen}`}>正常</span>
                <small className={styles.statusSub}>没有平台处于冷却</small>
              </>
            )}
          </div>
        </Card>
      </div>

      <Card
        title="采集通道"
        extra={
          <div className={styles.globalSwitch}>
            <span className={styles.statusLabel}>采集总开关</span>
            <Switch
              size="small"
              checked={overview?.enabled ?? true}
              loading={saving}
              onChange={(next) => toggleGlobal(Boolean(next))}
            />
          </div>
        }
      >
        {!overview?.enabled && (
          <div className={styles.offHint}>采集已关闭：调度不再入队，排队任务会被取消；可继续人工录入。</div>
        )}
        <div className={styles.channelList}>
          {(overview?.channels ?? []).map((channel) => {
            const cooling = cooldownByCode.get(channel.collector_code) ?? 0;
            const switchOn = !disabledCodes.includes(channel.collector_code) && channel.available;
            return (
              <div className={styles.channelRow} key={channel.collector_code}>
                <div className={styles.channelMain}>
                  <b>
                    {channel.name}
                    {cooling > 0 ? (
                      <span className={`${block.chip} ${block.chipAmber} ${styles.channelChip}`}>
                        冷却 {cooldownText(cooling)}
                      </span>
                    ) : null}
                    {!channel.available ? (
                      <span className={`${block.chip} ${block.chipGray} ${styles.channelChip}`}>
                        未启用
                      </span>
                    ) : null}
                  </b>
                  <small>
                    {channel.last_run_at
                      ? `最近 ${dayjs(channel.last_run_at).format("MM-DD HH:mm")} · ${STATUS_META[channel.last_status ?? ""]?.label ?? channel.last_status}`
                      : "还没有执行记录"}
                  </small>
                </div>
                <Button
                  size="small"
                  type="primary"
                  icon={<Play size={13} />}
                  loading={triggering}
                  disabled={!channel.enabled || !channel.available}
                  onClick={() => confirmTrigger(channel)}
                >
                  手动触发
                </Button>
                <Switch
                  size="small"
                  checked={switchOn}
                  disabled={!channel.available || saving}
                  onChange={(next) => toggleChannel(channel, Boolean(next))}
                />
              </div>
            );
          })}
          {overview && overview.channels.length === 0 && <Empty description="没有已注册的采集器" />}
        </div>
      </Card>

      <Card
        title="采集运行记录（job_run）"
        extra={
          <Button size="small" icon={<RefreshCw size={13} />} onClick={() => refreshRuns()}>
            刷新
          </Button>
        }
      >
        <Table
          rowKey="id"
          size="small"
          columns={columns}
          data={mergedRuns}
          loading={runsLoading && !runs}
          pagination={false}
        />
        {(runs?.total ?? 0) > PAGE_SIZE && (
          <div className={styles.pager}>
            <Pagination
              size="small"
              current={page}
              pageSize={PAGE_SIZE}
              total={runs?.total ?? 0}
              onChange={(next) => setPage(next)}
            />
          </div>
        )}
      </Card>
    </div>
  );
}
