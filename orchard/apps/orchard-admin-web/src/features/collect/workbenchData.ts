/** 采集工作台聚合：把监控总览与最近运行记录收敛成页面消费的视图数据。 */

import dayjs from "dayjs";

import { formatTime } from "@orchard/shared/time";

import type { RunOut } from "@/features/insight/collect-plans/types";

import type { FunnelData, FunnelWindow, HitRatePoint, SourceToday, TrendPoint } from "./mock";
import type { MonitorOverview } from "./types";

export type AlertLevel = "P0" | "P1" | "P2";
export type WorkerStatus = "正常" | "限流冷却" | "故障" | "停用";

export interface WorkbenchAlert {
  id: string;
  level: AlertLevel;
  title: string;
  detail: string;
  time: string;
}

export interface WorkerHealth {
  id: string;
  name: string;
  todayCount: number;
  successRate: number;
  lastSuccessAt: string;
  status: WorkerStatus;
}

export function runStat(run: RunOut, key: string): number {
  const stats: unknown = run.stats;
  if (!stats || typeof stats !== "object") return 0;
  const value = (stats as Record<string, unknown>)[key];
  return typeof value === "number" ? value : 0;
}

function isToday(value: string): boolean {
  return dayjs(value).isSame(dayjs(), "day");
}

function dayKey(value: string): string {
  return dayjs(value).format("MM-DD");
}

/** 近 N 日采集量趋势：raw = 抓取条数，cleaned = 落库条数（按本地日聚合）。 */
export function aggregateTrend(runs: RunOut[], days = 7): TrendPoint[] {
  const today = dayjs().startOf("day");
  const buckets = new Map<string, TrendPoint>();
  for (let i = days - 1; i >= 0; i -= 1) {
    const date = today.subtract(i, "day").format("MM-DD");
    buckets.set(date, { date, raw: 0, cleaned: 0 });
  }
  for (const run of runs) {
    const bucket = buckets.get(dayKey(run.created_at));
    if (!bucket) continue;
    bucket.raw += runStat(run, "fetched");
    bucket.cleaned += runStat(run, "persisted");
  }
  return [...buckets.values()];
}

/** 近 N 日任务成功率（只保留有任务的自然日，避免空日显示 0% 造成误读）。 */
export function aggregateSuccessRate(runs: RunOut[], days = 7): HitRatePoint[] {
  const today = dayjs().startOf("day");
  const buckets = new Map<string, { total: number; succeeded: number }>();
  for (const run of runs) {
    const created = dayjs(run.created_at);
    if (created.isBefore(today.subtract(days - 1, "day"))) continue;
    const key = dayKey(run.created_at);
    const bucket = buckets.get(key) ?? { total: 0, succeeded: 0 };
    bucket.total += 1;
    if (run.status === "succeeded") bucket.succeeded += 1;
    buckets.set(key, bucket);
  }
  return [...buckets.entries()]
    .map(([date, bucket]) => ({
      date,
      rate: bucket.total > 0 ? Math.round((bucket.succeeded / bucket.total) * 100) : 0,
    }))
    .sort((a, b) => a.date.localeCompare(b.date));
}

/** 今日各源入库：按采集器汇总当天 persisted 条数。 */
export function aggregateSourceToday(
  runs: RunOut[],
  overview: MonitorOverview,
): SourceToday[] {
  const counts = new Map<string, number>();
  for (const run of runs) {
    if (!isToday(run.created_at) || !run.scope_key) continue;
    counts.set(run.scope_key, (counts.get(run.scope_key) ?? 0) + runStat(run, "persisted"));
  }
  const known = new Set(overview.channels.map((channel) => channel.collector_code));
  const rows: SourceToday[] = overview.channels.map((channel) => ({
    name: channel.name,
    count: counts.get(channel.collector_code) ?? 0,
  }));
  for (const [code, count] of counts) {
    if (!known.has(code)) rows.push({ name: code, count });
  }
  return rows.sort((a, b) => b.count - a.count).slice(0, 8);
}

/** 汇总漏斗：基于最近运行记录的四项统计聚合（单次漏斗走运行详情）。 */
export function aggregateFunnel(runs: RunOut[], window: FunnelWindow): FunnelData {
  const since =
    window === "24h"
      ? dayjs().subtract(24, "hour")
      : dayjs().subtract(window === "7d" ? 7 : 30, "day");
  let fetched = 0;
  let filtered = 0;
  let duplicated = 0;
  let persisted = 0;
  let count = 0;
  for (const run of runs) {
    if (dayjs(run.created_at).isBefore(since)) continue;
    count += 1;
    fetched += runStat(run, "fetched");
    filtered += runStat(run, "filtered");
    duplicated += runStat(run, "duplicate");
    persisted += runStat(run, "persisted");
  }
  const afterFilter = Math.max(fetched - filtered - duplicated, 0);
  const stored = Math.min(persisted, afterFilter);
  const label = window === "24h" ? "近 24 小时" : window === "7d" ? "近 7 日" : "近 30 日";
  return {
    scope: `${label} · 最近 ${count} 条任务`,
    layers: [
      {
        key: "l1",
        label: "L1 初始数据",
        count: fetched,
        drop: { parse: 0, filtered, duplicated },
      },
      {
        key: "l2",
        label: "L2 过滤去重后",
        count: afterFilter,
        drop: { parse: 0, filtered: Math.max(afterFilter - stored, 0), duplicated: 0 },
      },
      {
        key: "l3",
        label: "L3 最终入库",
        count: stored,
        drop: { parse: 0, filtered: 0, duplicated: 0 },
      },
    ],
  };
}

/** 告警：总开关关闭、连续失败、单次失败与冷却各生成一条（不依赖独立告警表）。 */
export function buildAlerts(runs: RunOut[], overview: MonitorOverview): WorkbenchAlert[] {
  const names = new Map(
    overview.channels.map((channel) => [channel.collector_code, channel.name]),
  );
  const alerts: WorkbenchAlert[] = [];
  const now = formatTime(Date.now(), "MM-DD HH:mm");

  if (!overview.enabled) {
    alerts.push({
      id: "global-disabled",
      level: "P0",
      title: "采集总开关已关闭",
      detail: "调度不再入队，采集器不会自动运行；确认是否处于人工录入回退模式。",
      time: now,
    });
  }

  const since = dayjs().subtract(7, "day");
  const failures = runs
    .filter((run) => run.status === "failed" && dayjs(run.created_at).isAfter(since))
    .sort((a, b) => dayjs(b.created_at).valueOf() - dayjs(a.created_at).valueOf());
  const failCount = new Map<string, number>();
  for (const run of failures) {
    const code = run.scope_key ?? "unknown";
    failCount.set(code, (failCount.get(code) ?? 0) + 1);
  }
  for (const run of failures.slice(0, 4)) {
    const code = run.scope_key ?? "unknown";
    alerts.push({
      id: `fail-${run.id}`,
      level: (failCount.get(code) ?? 0) >= 3 ? "P0" : "P1",
      title: `${names.get(code) ?? code} 执行失败`,
      detail: run.error || `已尝试 ${run.attempts} 次仍未完成`,
      time: formatTime(run.created_at, "MM-DD HH:mm"),
    });
  }

  for (const cooldown of overview.cooldowns) {
    alerts.push({
      id: `cooldown-${cooldown.collector_code}`,
      level: "P2",
      title: `${names.get(cooldown.collector_code) ?? cooldown.collector_code} 触发冷却`,
      detail: `平台冷却中，剩余约 ${Math.max(1, Math.ceil(cooldown.seconds_left / 60))} 分钟`,
      time: now,
    });
  }

  return alerts
    .sort((a, b) => a.level.localeCompare(b.level) || b.time.localeCompare(a.time))
    .slice(0, 6);
}

/** 采集器健康：开关/冷却/最近状态 + 最近运行记录里的今日产量与成功率。 */
export function buildWorkerHealths(
  runs: RunOut[],
  overview: MonitorOverview,
): WorkerHealth[] {
  const cooling = new Set(overview.cooldowns.map((item) => item.collector_code));
  return overview.channels.map((channel) => {
    const codeRuns = runs.filter((run) => run.scope_key === channel.collector_code);
    const succeeded = codeRuns.filter((run) => run.status === "succeeded");
    const lastSuccess = succeeded.sort(
      (a, b) =>
        dayjs(b.finished_at ?? b.created_at).valueOf() -
        dayjs(a.finished_at ?? a.created_at).valueOf(),
    )[0];
    const status: WorkerStatus =
      !channel.available || !channel.enabled
        ? "停用"
        : cooling.has(channel.collector_code)
          ? "限流冷却"
          : channel.last_status === "failed"
            ? "故障"
            : "正常";
    return {
      id: channel.collector_code,
      name: channel.name,
      todayCount: codeRuns
        .filter((run) => isToday(run.created_at))
        .reduce((sum, run) => sum + runStat(run, "persisted"), 0),
      successRate:
        codeRuns.length > 0 ? Math.round((succeeded.length / codeRuns.length) * 100) : 0,
      lastSuccessAt: lastSuccess
        ? formatTime(lastSuccess.finished_at ?? lastSuccess.created_at, "MM-DD HH:mm")
        : "—",
      status,
    };
  });
}
