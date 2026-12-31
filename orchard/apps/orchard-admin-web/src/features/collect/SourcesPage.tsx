import { Button, Switch } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { ListChecks, Plus, RefreshCw } from "lucide-react";
import { useState } from "react";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { StatusPill, type PillTone } from "@/components/ui";
import { listCollectors } from "@/features/insight/collect-plans/services";
import type { CollectorOut } from "@/features/insight/collect-plans/types";

import { CollectorRunsDrawer } from "./CollectorRunsDrawer";
import { SourceTaskDrawer } from "./SourceTaskDrawer";
import { getMonitorOverview, releaseLoginHold, updateCollectSwitches } from "./services";
import type { MonitorChannel } from "./types";
import styles from "./collect.module.scss";

const RISK_TONE: Record<string, PillTone> = {
  low: "success",
  medium: "warning",
  high: "danger",
};

const RUN_LABEL: Record<string, string> = {
  pending: "排队中",
  running: "运行中",
  succeeded: "成功",
  partial_failed: "部分成功",
  failed: "失败",
  canceled: "已取消",
};

const RUN_TONE: Record<string, PillTone> = {
  pending: "neutral",
  running: "primary",
  succeeded: "success",
  partial_failed: "warning",
  failed: "danger",
  canceled: "neutral",
};

interface SourceRow {
  channel: MonitorChannel;
  spec?: CollectorOut;
}

function cooldownText(seconds: number | undefined): string {
  if (!seconds || seconds <= 0) return "—";
  return seconds < 60 ? `${seconds} 秒` : `${Math.ceil(seconds / 60)} 分钟`;
}

function pacingText(spec: CollectorOut): string {
  const runs = spec.pacing.daily_runs > 0 ? `${spec.pacing.daily_runs} 次/日` : "不限次";
  const items = spec.pacing.daily_items > 0 ? `${spec.pacing.daily_items} 条/日` : "不限量";
  return `${runs} · ${items} · 并发 ${spec.pacing.max_concurrency}`;
}

/** 采集器管理：卡片展示参数与健康状态；新建任务走统一抽屉，点击卡片看执行明细。 */
export function SourcesPage() {
  const { message } = useArcoFeedback();
  const [enabled, setEnabled] = useState(true);
  const [disabled, setDisabled] = useState<string[]>([]);
  const [activeCollector, setActiveCollector] = useState<{
    code: string;
    name: string;
  } | null>(null);
  const [taskOpen, setTaskOpen] = useState(false);

  const collectorsReq = useRequest(listCollectors);
  const overviewReq = useRequest(getMonitorOverview, {
    onSuccess: (result) => {
      setEnabled(result.enabled);
      setDisabled(result.disabled_collectors);
    },
  });
  const { runAsync: saveSwitches, loading: saving } = useRequest(updateCollectSwitches, {
    manual: true,
  });
  const { runAsync: releaseHoldReq, loading: releasing } = useRequest(releaseLoginHold, {
    manual: true,
  });

  const collectors = collectorsReq.data ?? [];
  const overview = overviewReq.data;
  const specByCode = new Map(collectors.map((spec) => [spec.code, spec]));
  const channelByCode = new Map(
    (overview?.channels ?? []).map((item) => [item.collector_code, item]),
  );
  const cooldownByCode = new Map(
    (overview?.cooldowns ?? []).map((item) => [item.collector_code, item.seconds_left]),
  );
  const holdByCode = new Map(
    (overview?.login_holds ?? []).map((item) => [item.collector_code, item.failure_kind]),
  );
  // 采集器清单先渲染；总览到达后补齐开关/冷却/最近运行，避免总览超时拖住整页
  const rows: SourceRow[] = collectors.map((spec) => ({
    spec,
    channel: channelByCode.get(spec.code) ?? {
      collector_code: spec.code,
      name: spec.name,
      risk_level: spec.risk_level,
      enabled: spec.enabled,
      available: spec.enabled,
      last_status: null,
      last_run_at: null,
    },
  }));
  for (const channel of overview?.channels ?? []) {
    if (!specByCode.has(channel.collector_code)) {
      rows.push({ channel });
    }
  }
  const runningCount = overview
    ? rows.filter(
        (row) =>
          row.channel.available && enabled && !disabled.includes(row.channel.collector_code),
      ).length
    : rows.filter((row) => row.spec?.enabled).length;
  const runningLabel = overview ? "采集中" : "可用";

  async function releaseHold(code: string) {
    if (releasing) return;
    try {
      await releaseHoldReq(code);
      message.success?.("已解除登录待处理");
      void overviewReq.refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "解除失败");
    }
  }

  async function toggleCollector(code: string, next: boolean) {
    if (saving || !overview) return;
    const previous = disabled;
    const nextDisabled = next
      ? previous.filter((item) => item !== code)
      : [...previous.filter((item) => item !== code), code];
    setDisabled(nextDisabled);
    try {
      await saveSwitches({ enabled, disabled_collectors: nextDisabled });
      message.success?.("采集器开关已保存");
      void overviewReq.refresh();
    } catch (error) {
      setDisabled(previous);
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  return (
    <div className={styles.page}>
      <section className={`${styles.card} ${styles.hero}`}>
        <div className={styles.pageHeadRow}>
          <div>
            <div className={styles.eyebrow}>采集器管理</div>
            <h2 className={styles.heroTitle}>
              采集器清单
              <small>
                共 {rows.length} 个 · {runningLabel} {runningCount} 个
              </small>
            </h2>
          </div>
          <div className={styles.pageHeadActions}>
            <Button
              size="small"
              icon={<RefreshCw size={13} />}
              onClick={() => {
                void collectorsReq.refresh();
                void overviewReq.refresh();
              }}
            >
              刷新
            </Button>
            <Button
              size="small"
              type="primary"
              icon={<Plus size={13} />}
              disabled={collectorsReq.loading || collectors.length === 0}
              onClick={() => setTaskOpen(true)}
            >
              新建采集任务
            </Button>
          </div>
        </div>
        <p className={styles.pageHeadNote}>
          点击采集器卡片查看最近执行明细；启停只影响调度与手动触发。
          采集方向、关键词、字段与页数在「新建采集任务」或「采集计划」中配置。
          {!enabled && " 当前采集总开关已关闭，采集器开关与手动触发均不会生效。"}
        </p>
        {overviewReq.error && (
          <p className={styles.warnLine}>
            <span className={styles.warnDot} aria-hidden="true" />
            <span>
              <strong>监控总览接口响应超时或失败</strong>
              卡片已按采集器清单展示；启停、冷却与最近运行状态需总览恢复后再操作。
            </span>
          </p>
        )}
      </section>

      {rows.length === 0 ? (
        <div className={styles.sourceEmpty}>
          {collectorsReq.loading ? "加载中…" : "暂无采集器"}
        </div>
      ) : (
        <div className={styles.sourceGrid}>
          {rows.map((row) => {
            const { channel, spec } = row;
            const on = enabled && !disabled.includes(channel.collector_code);
            const statusText = !channel.available
              ? "代码停用"
              : !overview
                ? overviewReq.error
                  ? "监控不可用"
                  : "状态加载中"
                : !enabled
                  ? "总开关关闭"
                  : on
                    ? "采集中"
                    : "已停用";
            const statusTone: PillTone = !channel.available
              ? "neutral"
              : !overview
                ? overviewReq.error
                  ? "neutral"
                  : "warning"
                : !enabled
                  ? "warning"
                  : on
                    ? "success"
                    : "neutral";
            const lastRunTime = channel.last_run_at
              ? formatTime(channel.last_run_at, "MM-DD HH:mm")
              : "—";
            return (
              <div
                key={channel.collector_code}
                className={styles.sourceCard}
                onClick={() =>
                  setActiveCollector({
                    code: channel.collector_code,
                    name: channel.name,
                  })
                }
              >
                <div className={styles.sourceCardHead}>
                  <div>
                    <div className={styles.sourceCardTitle}>{channel.name}</div>
                    <div className={styles.sourceCardCode}>
                      {channel.collector_code}
                      {spec ? ` · ${spec.collector_type}` : " · 代码停用"}
                    </div>
                  </div>
                  <StatusPill tone={RISK_TONE[channel.risk_level] ?? "neutral"}>
                    {channel.risk_level}
                  </StatusPill>
                </div>

                <div className={styles.sourceCardStats}>
                  <span>
                    状态{" "}
                    <StatusPill tone={statusTone} dot>
                      {statusText}
                    </StatusPill>
                  </span>
                  <span>
                    最近{" "}
                    {channel.last_status ? (
                      <StatusPill tone={RUN_TONE[channel.last_status] ?? "neutral"}>
                        {RUN_LABEL[channel.last_status] ?? channel.last_status}
                      </StatusPill>
                    ) : (
                      <b>—</b>
                    )}{" "}
                    {lastRunTime}
                  </span>
                  <span>
                    冷却 <b>{cooldownText(cooldownByCode.get(channel.collector_code))}</b>
                  </span>
                  {holdByCode.has(channel.collector_code) && (
                    <span>
                      登录态{" "}
                      <StatusPill tone="warning" dot>
                        待人工处理
                      </StatusPill>
                    </span>
                  )}
                </div>

                <div className={styles.sourceCardMeta}>
                  <span>{spec ? pacingText(spec) : "采集参数不可用"}</span>
                  <span>可采字段 {spec?.available_fields.length ?? 0} 个</span>
                </div>
                {spec?.notes && <div className={styles.sourceCardMeta}>{spec.notes}</div>}

                <div
                  className={styles.sourceCardActions}
                  onClick={(event) => event.stopPropagation()}
                >
                  <span>
                    启用{" "}
                    <Switch
                      size="small"
                      checked={!disabled.includes(channel.collector_code)}
                      disabled={!channel.available || saving || !overview}
                      onChange={(next) =>
                        void toggleCollector(channel.collector_code, next)
                      }
                    />
                  </span>
                  <span className={styles.sourceCardActionRight}>
                    {holdByCode.has(channel.collector_code) && (
                      <Button
                        size="mini"
                        type="primary"
                        loading={releasing}
                        onClick={() => void releaseHold(channel.collector_code)}
                      >
                        已重新登录，解除
                      </Button>
                    )}
                    <Button
                      size="mini"
                      icon={<ListChecks size={12} />}
                      onClick={() =>
                        setActiveCollector({
                          code: channel.collector_code,
                          name: channel.name,
                        })
                      }
                    >
                      执行明细
                    </Button>
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {activeCollector && (
        <CollectorRunsDrawer
          collectorCode={activeCollector.code}
          collectorName={activeCollector.name}
          onClose={() => setActiveCollector(null)}
        />
      )}
      {taskOpen && (
        <SourceTaskDrawer
          collectors={collectors}
          onClose={() => setTaskOpen(false)}
          onDone={() => {
            void collectorsReq.refresh();
            void overviewReq.refresh();
          }}
        />
      )}
    </div>
  );
}
