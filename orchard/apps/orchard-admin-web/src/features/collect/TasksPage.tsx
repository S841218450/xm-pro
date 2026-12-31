import { Button, Select, Table, Tabs } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { Play, RefreshCw, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation } from "react-router";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { FilterField } from "@/components/FilterField/FilterField";
import { StatusPill, type PillTone } from "@/components/ui";
import { RunTimelineDrawer } from "@/features/insight/collect-plans/RunTimelineDrawer";
import {
  listCollectors,
  listRuns,
  listRunStatuses,
} from "@/features/insight/collect-plans/services";
import type { RunOut, RunStatusItem } from "@/features/insight/collect-plans/types";

import { RecordList } from "./CollectRecords";
import { triggerCollector } from "./services";
import styles from "./collect.module.scss";

const RUN_PAGE_SIZE = 10;
const STATUS_POLL_MS = 5000;

const RUN_STATUS_OPTIONS = [
  { label: "全部状态", value: "" },
  { label: "排队中", value: "pending" },
  { label: "运行中", value: "running" },
  { label: "成功", value: "succeeded" },
  { label: "部分成功", value: "partial_failed" },
  { label: "失败", value: "failed" },
  { label: "已取消", value: "canceled" },
];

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

function durationText(run: RunOut): string {
  if (!run.finished_at) return "-";
  const ms = dayjs(run.finished_at).diff(dayjs(run.created_at));
  return ms > 0 ? `${(ms / 1000).toFixed(1)}s` : "-";
}

function statText(run: RunOut): string {
  const stats = run.stats;
  const num = (value: number | undefined): number => value ?? 0;
  return `${num(stats?.fetched)} / ${num(stats?.new)} / ${num(stats?.persisted)}`;
}

/* ---------- 任务页签 ---------- */
function TaskList() {
  const { message, modal } = useArcoFeedback();
  const location = useLocation();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [triggerCode, setTriggerCode] = useState<string>();
  const [detailId, setDetailId] = useState<string | null>(null);

  const { data, loading, refresh } = useRequest(
    () =>
      listRuns({
        page,
        page_size: RUN_PAGE_SIZE,
        status: status || undefined,
      }),
    { refreshDeps: [page, status] },
  );
  const { data: collectors } = useRequest(listCollectors);
  const { runAsync: trigger, loading: triggering } = useRequest(triggerCollector, {
    manual: true,
  });

  const rows = useMemo(() => data?.list ?? [], [data]);
  const names = useMemo(
    () => new Map((collectors ?? []).map((item) => [item.code, item.name])),
    [collectors],
  );
  const activeIds = useMemo(
    () =>
      rows
        .filter((row) => row.status === "pending" || row.status === "running")
        .map((row) => row.id),
    [rows],
  );
  const activeKey = activeIds.join(",");
  const routeActive = location.pathname === "/collect/tasks";

  const { data: liveStatuses } = useRequest(() => listRunStatuses(activeIds), {
    ready: activeIds.length > 0,
    refreshDeps: [activeKey, routeActive],
    pollingInterval: routeActive && activeIds.length > 0 ? STATUS_POLL_MS : undefined,
    pollingWhenHidden: false,
  });
  const statusById = useMemo(
    () => new Map<string, RunStatusItem>((liveStatuses ?? []).map((item) => [item.id, item])),
    [liveStatuses],
  );
  const mergedRows = useMemo(
    () =>
      rows.map((row) => {
        const live = statusById.get(row.id);
        return live
          ? {
              ...row,
              status: live.status,
              attempts: live.attempts,
              finished_at: live.finished_at,
            }
          : row;
      }),
    [rows, statusById],
  );

  // 全部进入终态后刷新一次整表，补上 stats
  const prevActive = useRef<string[]>([]);
  useEffect(() => {
    if (prevActive.current.length > 0 && activeIds.length === 0) {
      refresh();
    }
    prevActive.current = activeIds;
  }, [activeIds, refresh]);

  async function runTrigger(code: string, name: string) {
    try {
      const result = await trigger(code);
      if (result.run_ids.length === 0) {
        message.warning?.(`${name} 处于冷却中，本轮未入队`);
      } else {
        message.success?.(`已入队 ${result.run_ids.length} 条采集任务`);
      }
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "触发失败");
    }
  }

  function confirmTrigger() {
    if (!triggerCode) {
      message.warning?.("请选择要触发的采集器");
      return;
    }
    const name = names.get(triggerCode) ?? triggerCode;
    modal.confirm?.({
      title: "手动触发采集",
      content: `立即对「${name}」执行一轮采集？自动调度窗口不受影响。`,
      okText: "触发",
      onOk: () => runTrigger(triggerCode, name),
    });
  }

  function confirmRerun(run: RunOut) {
    if (!run.scope_key) {
      message.warning?.("该任务没有采集器标识，无法重跑");
      return;
    }
    const name = names.get(run.scope_key) ?? run.scope_key;
    modal.confirm?.({
      title: "重跑任务",
      content: `立即对「${name}」重新执行一轮采集？平台冷却中会被跳过。`,
      okText: "重跑",
      onOk: () => runTrigger(run.scope_key ?? "", name),
    });
  }

  const columns: TableProps<RunOut>["columns"] = [
    {
      title: "任务号",
      dataIndex: "id",
      width: 136,
      render: (value: string) => <span className={styles.mono}>{value}</span>,
    },
    {
      title: "采集器",
      dataIndex: "scope_key",
      width: 180,
      render: (value: string | null) => (value ? (names.get(value) ?? value) : "-"),
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 96,
      render: (value: string) => (
        <StatusPill tone={RUN_TONE[value] ?? "neutral"} dot>
          {RUN_LABEL[value] ?? value}
        </StatusPill>
      ),
    },
    {
      title: "抓取 / 新增 / 落库",
      dataIndex: "stats",
      width: 150,
      render: (_: unknown, run: RunOut) => (
        <span style={{ fontVariantNumeric: "tabular-nums" }}>{statText(run)}</span>
      ),
    },
    {
      title: "耗时",
      dataIndex: "duration",
      width: 76,
      render: (_: unknown, run: RunOut) => durationText(run),
    },
    {
      title: "入队时间",
      dataIndex: "created_at",
      width: 110,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
    {
      title: "操作",
      dataIndex: "op",
      width: 130,
      render: (_: unknown, run: RunOut) => (
        <span style={{ display: "inline-flex", gap: 8 }}>
          <Button size="mini" onClick={() => setDetailId(run.id)}>
            详情
          </Button>
          <Button
            size="mini"
            icon={<RotateCcw size={12} />}
            loading={triggering}
            disabled={!run.scope_key}
            onClick={() => confirmRerun(run)}
          >
            重跑
          </Button>
        </span>
      ),
    },
  ];

  return (
    <div>
      <div className={styles.triggerBar}>
        <FilterField
          label="数据源"
          active={Boolean(triggerCode)}
          style={{ width: 230 }}
        >
          <Select
            size="small"
            placeholder="选择采集器"
            value={triggerCode}
            onChange={setTriggerCode}
            options={(collectors ?? []).map((item) => ({
              label: item.name,
              value: item.code,
            }))}
          />
        </FilterField>
        <Button
          type="primary"
          size="small"
          shape="round"
          icon={<Play size={13} />}
          loading={triggering}
          onClick={confirmTrigger}
        >
          手动触发
        </Button>
        <span style={{ display: "inline-flex", gap: 12, marginLeft: "auto" }}>
          <FilterField label="状态" active={Boolean(status)} style={{ width: 130 }}>
            <Select
              size="small"
              value={status}
              options={RUN_STATUS_OPTIONS}
              onChange={(value) => {
                setStatus(value);
                setPage(1);
              }}
            />
          </FilterField>
          <Button size="small" icon={<RefreshCw size={13} />} onClick={() => refresh()}>
            刷新
          </Button>
        </span>
      </div>
      <Table
        rowKey="id"
        size="small"
        loading={loading}
        columns={columns}
        data={mergedRows}
        pagination={{
          current: page,
          pageSize: RUN_PAGE_SIZE,
          total: data?.total ?? 0,
          showTotal: true,
          onChange: (next) => setPage(next),
        }}
      />

      <RunTimelineDrawer
        key={detailId ?? "run-none"}
        runId={detailId}
        onClose={() => setDetailId(null)}
      />
    </div>
  );
}


/** 采集任务与记录：运行过程（真实执行记录）+ 结果（政策资讯/价格行情）。 */
export function TasksPage() {
  return (
    <div className={styles.page}>
      <section className={styles.card}>
        <div className={styles.cardBodyFlush}>
          <Tabs defaultActiveTab="tasks">
            <Tabs.TabPane title="任务" key="tasks">
              <TaskList />
            </Tabs.TabPane>
            <Tabs.TabPane title="记录" key="records">
              <RecordList />
            </Tabs.TabPane>
          </Tabs>
        </div>
      </section>
    </div>
  );
}
